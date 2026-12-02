"""Local document operations executed by the bounded retrieval process."""
import hashlib
import json
from pathlib import Path
import re
from uuid import uuid4

from integrations.me4.project_context import evidence_branch, managed_evidence_requests
from me3.file_collection import open_collection
from me3.file_sources import SUFFIXES
from me3.file_visual import attachment
from me3.lecture_match import has_evidence
from me3.lecture_view import branch
from me3.local_file_embeddings import local_embedder

DOCUMENT = re.compile(r"\b(?:files?|documents?|slides?|textbooks?|chapters?|lectures?|diagrams?|figures?|sources?)\b", re.I)
VISUAL = re.compile(r"\b(?:figures?|diagrams?|plots?|arrows?|colou?rs?|drawings?|pictured)\b", re.I)
PAGE = re.compile(r"\bpage\s+(\d{1,5})\b", re.I)
EXTENSION = "(?:" + "|".join(sorted(re.escape(s[1:]) for s in SUFFIXES | {".xlsx"})) + ")"
FILE = re.compile(rf'["`]([^"`]+\.{EXTENSION})["`]|(?<![\w./])([\w./-]+\.{EXTENSION})\b', re.I)
COURSE = re.compile(r"\b(?:CS|EE|AI|MATH)\s*[-_]?\s*\d{2,3}\b", re.I)


def legacy_intent(text):
    return {"resolved_query": text.removeprefix("/files ").strip(),
            "must_ground": bool(DOCUMENT.search(text) or FILE.search(text) or text.startswith("/files ")),
            "scope_hints": [], "required_roles": [], "anchors": [],
            "visual": bool(VISUAL.search(text)), "reason": None}


def empty(reason):
    return {"items": [], "images": [], "reason": reason, "scopes": [], "missing_roles": []}


def contains(folder, path):
    return folder in (".", "", None) or path == folder or (path or ".").startswith(folder + "/")


def resolve_scopes(collection, text, hints, managed):
    plans = managed_evidence_requests(collection, text) if managed else [(text, evidence_branch(collection, text))]
    if len(plans) > 1:
        # A shared subject may follow both role names, e.g. "compare the slides
        # and the book on X". Keep independently specified subjects intact.
        material = re.compile(r"\b(compare|the|in|from|and|with|versus|to|of|slides?|lectures?|reference|book|textbook|cs|\d+)\b", re.I)
        plans = [(text if not re.search(r"\w", material.sub("", q)) else q, folder)
                 for q, folder in plans]
    eligible = []
    for hint in hints:
        if hint == ".":
            eligible.append(None)
            continue
        if branch(collection, hint, limit=1)["items"]:
            eligible.append(hint)
            continue
        if hint.startswith("courses/") and hint.count("/") == 1:
            code = re.sub(r"[^a-z0-9]", "", hint.split("/")[1].lower())
            matches = ["courses/" + x["name"] for x in branch(collection, "courses", limit=64)["items"]
                       if re.sub(r"[^a-z0-9]", "", x["name"].lower()) == code]
            if len(matches) == 1:
                eligible.extend(matches)
                continue
        return []
    if not eligible:
        return plans
    if not COURSE.search(text) and not re.search(r"\b20\d{2}\b", text):
        return [(text, folder) for folder in eligible]
    # Intersect the requested scope with the catalog plan. Inherited scope
    # supplies the directory for an otherwise unscoped follow-up.
    return list(dict.fromkeys((query, folder if contains(hint, folder or ".") else hint)
                              for hint in eligible for query, folder in plans
                              if contains(folder, hint) or contains(hint, folder or ".")))


def collect(intent, env, *, model_factory=local_embedder):
    from me3.rag_control import checkpoint
    from integrations.me4.rag_retrieval import retrieve

    if not env.get("ME3_LECTURE_SOURCE") or not env.get("ME3_LECTURE_CACHE"):
        return empty("index_not_ready")
    text = intent["resolved_query"]
    original = intent.get("original", text)
    with open_collection(Path(env["ME3_LECTURE_SOURCE"]), Path(env["ME3_LECTURE_CACHE"])) as c:
        managed = bool(env.get("ME4_FILES_DIR"))
        hints = list(intent["scope_hints"])
        if not hints and managed:
            hints = ["courses/" + re.sub(r"[\s_-]", "", m[0].lower()) for m in COURSE.finditer(original)]
            hints.extend("versions/" + year for year in re.findall(r"\b20\d{2}\b", original))
        names = list(dict.fromkeys(m[1] or m[2] for m in FILE.finditer(original)))
        try:
            plans = [(original, None)] if names and not hints else resolve_scopes(c, original, hints, managed)
        except ValueError as exc:
            if str(exc).startswith("scope_unavailable:"):
                return empty("scope_unavailable")
            raise
        if original != text:
            plans = [(text, folder) for _, folder in plans]
        if not plans or any(folder and not branch(c, folder, limit=1)["items"] for _, folder in plans):
            return empty("scope_unavailable")
        roles = intent["required_roles"]
        anchors = []
        selected = []
        if names:
            available = [path for (path,) in c.db.execute("SELECT path FROM members WHERE issue=''")
                         if any(contains(folder, path) for _, folder in plans)]
            for name in names:
                matches = [path for path in available if (
                    path.casefold() == name.casefold() if "/" in name else
                    Path(path).name.casefold() == name.casefold())]
                if len(matches) != 1:
                    return empty("ambiguous_anchor" if matches else "scope_unavailable")
                selected.extend(matches)
        if len(selected) > 4:
            return empty("budget_exhausted")
        page = PAGE.search(original)
        for anchor in intent["anchors"]:
            if anchor["generation"] != c.generation:
                return empty("source_changed")
            filename = anchor["source_id"]
            if (selected and filename not in selected) or not any(contains(folder, filename) for _, folder in plans):
                continue
            if roles and anchor["role"] not in roles:
                continue
            if page or (anchor["page"] and not anchor["section"].startswith(c.generation + ".")):
                refs = c.page_refs(filename, int(page[1]) if page else anchor["page"])
            else:
                refs = [anchor["section"]] if anchor["section"].startswith(c.generation + ".") else []
            for ref in refs:
                hit = c.read(ref)
                if hit["path"] != filename or hit["sha256"] != anchor["source_digest"]:
                    return empty("source_changed")
                anchors.append(ref)
        if intent.get("read_more") and anchors:
            # Advance from the actual served edge. anchor_window rejects
            # cross-member, cross-page, cross-provenance and heading boundaries.
            boundary = c.span_location(anchors[0])
            expanded = None
            for edge, offset in ((boundary[-1][0], 1), (boundary[0][0], -1)):
                if edge + offset < 1:
                    continue
                try:
                    neighbor = c.anchor_window(c._ref(edge + offset))
                    if edge in [row[0] for row in c.span_location(neighbor)]:
                        expanded = neighbor
                        break
                except ValueError:
                    continue
            if expanded is None:
                return empty("budget_exhausted")
            anchors[0] = expanded
        if page and not anchors:
            names = [path for (path,) in c.db.execute("SELECT path FROM members WHERE issue=''")
                     if any(contains(folder, path) for _, folder in plans)
                     and (not selected or path in selected)]
            if len(names) != 1:
                return empty("ambiguous_anchor")
            anchors = c.page_refs(names[0], int(page[1]))
            if not anchors:
                return empty("no_match")
        if not anchors and not intent["must_ground"] and not DOCUMENT.search(text) and not has_evidence(c, text):
            return empty("no_match")
        model = model_factory(Path(env["ME4_FILES_MODEL_DIR"])) if managed else None
        packet = retrieve(c, plans, embedder=model, required_roles=roles,
                          filenames=selected,
                          visual_required=intent["visual"], anchors=anchors, check=checkpoint, trace=bool(intent.get("trace")))
        images = []
        rendered = {}
        for item in packet.items:
            page_key = (item["file"], item.get("page"))
            if page_key in rendered:
                item.update(rendered[page_key])
            elif intent["visual"] and item.get("page") and len(images) < 2:
                data = c.pixels(c.read(item["ref"]))
                if len(data) > 2_000_000:
                    return empty("budget_exhausted")
                images.append(attachment(data))
                rendered[page_key] = dict(image_number=len(images), image_sha256=hashlib.sha256(data).hexdigest())
                item.update(rendered[page_key])
        c.current()
        return {"items": packet.items, "images": images, "generation": packet.generation, "stage_ns":packet.stage_ns, "named_files":selected,
                "scopes": list(dict.fromkeys(folder or "." for _, folder in plans)),
                "missing_roles": list(packet.missing_roles),
                "reason": getattr(packet, "reason", None) or ("missing_role" if packet.missing_roles else
                          "no_match" if not packet.items else None)}


def recheck(env, items, scopes, inspected_image=None):
    from me3.rag_control import checkpoint
    from integrations.me4.rag_retrieval import verify_evidence

    with open_collection(Path(env["ME3_LECTURE_SOURCE"]), Path(env["ME3_LECTURE_CACHE"])) as c:
        verify_evidence(c, items, directories=scopes, check=checkpoint)
        if inspected_image is not None:
            ref, expected_digest = inspected_image
            selected = next((i for i in items if i["ref"] == ref), None)
            if (selected is None or not selected.get("page") or
                    selected.get("image_sha256") != expected_digest):
                raise ValueError("Inspected image grant changed")
            actual = c.pixels(c.read(ref))
            if hashlib.sha256(actual).hexdigest() != expected_digest:
                raise ValueError("Inspected page image changed before release")
    return True


def make_packet(key, intent, data):
    from integrations.me4.rag_contracts import validate_packet

    items = [{"evidence_id": e["source"], "source_id": e["file"], "source_digest": e["sha256"],
              "scope": e["scope"], "page": e.get("page"), "section": e["ref"], "role": e["role"],
              "span_ids": [e["span_id"]]} for e in data["items"]]
    fingerprint = hashlib.sha256(json.dumps([intent["resolved_query"], data["scopes"]],
                                            ensure_ascii=False).encode()).hexdigest()
    packet = {"version": 1, "packet_id": uuid4().hex, "turn_key": key, "generation": data["generation"],
              "query_scope_fingerprint": fingerprint, "eligible_scopes": data["scopes"], "items": items,
              "required_roles": intent["required_roles"], "missing_roles": data["missing_roles"],
              "source_verified": True}
    validate_packet(packet, key)
    return packet
