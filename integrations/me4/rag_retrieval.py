"""Pack scoped, source-reopened evidence. Only the controller grants delivery."""

from dataclasses import dataclass, field, replace
import hashlib
import itertools
from pathlib import PurePosixPath
import re
import time

from me3.file_collection import MAX_HITS, _spoken_letters, _terms, query_branches
from me3.rag_control import checkpoint
from me3.file_parents import CANDIDATE_DEPTH, DENSE_CACHE, candidate_children

TOKEN_BUDGET = 2400
BYTE_BUDGET = 9600
_INSTRUCTIONS = set("""explain compare describe show give use using used versus according
    files file document documents lecture lectures slides slide textbook textbooks
    reference references source sources book books notes figure diagram example examples
    folder folders tell say says said discuss section page does from what mentions
    compare comparison summarise summarize named called following say give material materials
    show comparing describes using one other first second about lesson course limits""".split())


@dataclass
class PackedEvidence:
    items: list
    missing_roles: list
    tokens: int
    generation: str
    reason: str | None = None
    stage_ns: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Candidate:
    parent: tuple
    ref: str
    scope: str
    role: str
    lexical_rank: int | None = None
    dense_rank: int | None = None
    path: str = ""


def _scope(path, directory):
    return directory in (None, ".") or path.startswith(directory.rstrip("/") + "/")


def _role(path):
    parts = set(re.findall(r"\w+", path.casefold()))
    if parts & {"books", "reference", "references", "textbook", "textbooks"}:
        return "reference"
    if parts & {"slides", "lectures", "theory"}:
        return "slides"
    return "document"


def _topics(query, directory):
    excluded = _INSTRUCTIONS | set(_terms(directory or ""))
    return (set(_terms(query)) | set(_terms(_spoken_letters(query)))) - excluded


def _relevant(query, directory, body, filename):
    # A nearest vector is available even for a wholly unrelated question.
    # Demand a topic-bearing literal in its located text/title before packing.
    # Course selectors constrain the search. Their spelling is not topical support.
    query = re.sub(r"\b(?:cs|ee|ai|math)\s*[-_]?\s*\d{2,3}\b", "", query, flags=re.I)
    searchable = (body + " " + filename).casefold()
    identifiers = re.findall(r"\b[A-Za-z]+[-_]\d+\b", query)
    quotations = re.findall(r'"([^"]+)"', query)
    if any(i.casefold() not in searchable for i in (*identifiers, *quotations)):
        return False
    topics = _topics(query, directory)
    text = set(_terms(searchable))
    return bool(topics & text)


def _candidates(c, request, encoder, timings, filename, requested_files):
    query, directory, *expected = request
    if filename:
        # The document was selected by name. Its title is not supporting text
        # for a question about the contents (or for a claim in another file).
        names = {s for f in requested_files for s in (f, PurePosixPath(f).name)}
        for name in sorted(names, key=len, reverse=True):
            query = re.sub(re.escape(name), "", query, flags=re.I)
        if not _topics(query, directory):
            return []
    if directory == ".":
        directory = None
    if encoder is None:
        ranked = [(None, row[0], i, None) for i, row in enumerate(c._ranked_rows(
            query, query, filename, False, CANDIDATE_DEPTH, directory=directory,
        ), 1)]
    else:
        ranked = candidate_children(c, query, filename, embedder=encoder, directory=directory,
                                    vector_cache=DENSE_CACHE, single_query=True, stage_ns=timings)
    candidates = []
    for parent, child, lex, dense in ranked:
        checkpoint()
        row = c.span_location(c._ref(child))[0]
        path, page, body = row[2], row[3], row[6]
        extra = row[7]
        if not _scope(path, directory) or (filename is not None and path != filename):
            continue
        if not _relevant(query, directory, body + " " + extra, "" if filename else path):
            continue
        # A directory can have an instructor-defined role; the caller assigned
        # it to this specific scoped search. Globally, infer from the source.
        role = expected[0] if expected and directory else _role(path)
        identity = (row[1], page if page else (parent or child))
        candidates.append(Candidate(identity, c._ref(child), directory or ".", role, lex, dense, path))
    return candidates


def read_anchors(collection, refs, directories, check=None):
    """Check scoped metadata before opening any original source."""
    if len(refs) > MAX_HITS:
        raise ValueError("Too many anchors")
    collection.current()
    for ref in refs:
        if check:
            check()
        row = collection.span_location(ref)[0]
        if not any(_scope(row[2], directory) for directory in directories):
            raise ValueError("Anchor outside permitted scope")
    return collection.read_many(refs)


def _span_id(hit):
    key = (hit["id"], hit["sha256"], hit["canonical_sha256"], hit["provenance"],
           str(hit["start_byte"]), str(hit["end_byte"]))
    return hashlib.sha256("\0".join(key).encode()).hexdigest()


def _cost(body):
    return max((len(body.encode()) + 1) // 2, len(re.findall(r"\w+|[^\w\s]", body)))


def _preview(rows):
    text = rows[0][6]
    end = rows[0][5]
    for row in rows[1:]:
        text += row[6][end - row[4]:]
        end = row[5]
    return text


_CONTINUED = re.compile(
    r"(?im)^\s*table\s+([\w.-]+)\s*[(\[:.-]*\s*(?:cont(?:inued|[.’']?d)?)\b"
)


def _table_header(collection, rows):
    """Find the named preceding table, retaining its column names and units."""
    page = rows[0][3]
    body = _preview(rows)
    separator = re.compile(r"(?m)^\s*[|:]?[- :|]+\|[- :|]+[|:]?\s*$")
    lines = body.strip().splitlines()
    # A contiguous run of table cells at the start of a window can be the
    # middle of a long Markdown table. Walk only through consecutive rows
    # in this same source/page, stopping at another structural boundary.
    if (lines and "|" in lines[0] and not separator.search(body)
            and rows[0][4] > 0):
        join = "LEFT JOIN locations l ON p.rowid=l.passage" if collection.page_index else ""
        page_column = "l.page" if collection.page_index else "NULL"
        prior = collection.db.execute(
            f"SELECT p.rowid,p.body FROM passages p {join} WHERE p.member=? AND "
            f"{page_column} IS ? AND p.rowid<? ORDER BY p.rowid DESC LIMIT 64",
            (rows[0][1], page, rows[0][0]),
        )
        for child, text in prior:
            if separator.search(text):
                return collection._ref(child)
            if any("|" not in line for line in text.strip().splitlines()):
                break
        return False
    if not page:
        return None
    # Continuation captions can precede the selected row by more than one
    # child. Only a matching table identifier on the previous physical page
    # authorizes a link.
    first = collection.db.execute(
        "SELECT p.body FROM passages p JOIN locations l ON p.rowid=l.passage "
        "WHERE l.member=? AND l.page=? ORDER BY l.passage LIMIT 1",
        (rows[0][1], page),
    ).fetchone()
    caption = _CONTINUED.search(body) or (_CONTINUED.search(first[0]) if first else None)
    if not caption:
        return None
    if page == 1:
        return False
    label = re.compile(r"(?im)^\s*table\s+" + re.escape(caption[1]) + r"\b")
    previous = collection.db.execute(
        "SELECT p.rowid,p.body FROM passages p JOIN locations l ON p.rowid=l.passage "
        "WHERE l.member=? AND l.page=? ORDER BY l.passage",
        (rows[0][1], page - 1),
    )
    found = set()
    for child, text in previous:
        if label.search(text):
            ref = collection.anchor_window(collection._ref(child))
            prior_text = _preview(collection.span_location(ref))
            if re.search(r"(?m)^[^\n|]*[A-Za-z][^\n]*[|\t][^\n]*[A-Za-z]", prior_text):
                found.add(ref)
    return next(iter(found)) if len(found) == 1 else False


def _item(hit, candidate, number):
    body = hit["text"]
    tokens = _cost(body)
    return {
        "source": f"S{number}", "ref": hit["id"], "matched_ref": candidate.ref,
        "file": hit["path"], "page": hit.get("page"), "member": hit["member"],
        "section": str(hit.get("page") or f"lines {hit['line_start']}-{hit['line_end']}"),
        "scope": candidate.scope, "role": candidate.role, "text": body,
        "lines": [hit["line_start"], hit["line_end"]], "sha256": hit["sha256"],
        "generation": hit["id"].split(".", 1)[0], "span_id": _span_id(hit),
        "start_byte": hit["start_byte"], "end_byte": hit["end_byte"],
        "canonical_sha256": hit["canonical_sha256"], "provenance": hit["provenance"],
        "tokens": tokens, "token_count_method": "utf8_and_word_estimate",
        "omitted_before": hit["omitted_before"], "omitted_after": hit["omitted_after"],
        "lexical_rank": candidate.lexical_rank, "dense_rank": candidate.dense_rank,
    }


def retrieve(collection, requests, *, embedder=None, required_roles=(),
             visual_required=False, anchors=(), check=None, token_budget=TOKEN_BUDGET,
             trace=False, filename=None, filenames=()):
    if not 1 <= len(requests) <= MAX_HITS or not 1 <= token_budget <= TOKEN_BUDGET:
        raise ValueError("Invalid retrieval plan or token budget")
    if (filename is not None and filenames) or isinstance(filenames, str):
        raise ValueError("Select named documents once")
    requested_files = tuple(dict.fromkeys([filename] if filename is not None else filenames))
    if len(requested_files) > MAX_HITS:
        raise ValueError("Select up to four named documents")
    collection.current()
    metrics = dict.fromkeys(("query_embedding", "candidate_search", "anchored_read",
                             "source_verification"), 0) if trace else {}
    started = time.monotonic_ns() if trace else None
    directories = [r[1] for r in requests]
    if anchors:
        ranked = []
        for ref in anchors:
            if len(ranked) >= MAX_HITS:
                raise ValueError("Too many anchors")
            row = collection.span_location(ref)[0]
            scoped = next((r for r in requests if _scope(row[2], r[1])), None)
            if scoped is None or (requested_files and row[2] not in requested_files):
                raise ValueError("Anchor outside permitted scope")
            ranked.append(Candidate((row[1], row[3] or row[0]), ref,
                                    scoped[1] or ".", _role(row[2]), path=row[2]))
    else:
        queries = []
        for request in requests:
            query_branches(request[0])  # Validate query byte limit.
            if len(requests) == 1 and not requested_files:
                queries.extend((part, *request[1:]) for part in query_branches(request[0]))
            else:
                queries.append(request)
        lists = []
        branches = [(request, f) for request in queries for f in (requested_files or (None,))
                    if f is None or _scope(f, request[1])]
        if len(branches) > MAX_HITS:
            raise ValueError("Named documents and scopes exceed the subquery budget")
        for request, f in branches:
            if check:
                check()
            lists.append(_candidates(collection, request, embedder, metrics if trace else None,
                                     f, requested_files))
        ranked = [item for row in itertools.zip_longest(*lists) for item in row if item][:64]
    if trace:
        now = time.monotonic_ns()
        metrics["candidate_search"] = now - started - metrics["query_embedding"]
        started = now
    if "diagram" in required_roles:
        # The role only locates a potential visual. The host still requires
        # the actual verified pixels and the configured vision-capable reader.
        for i, c in enumerate(ranked):
            row = collection.span_location(c.ref)[0]
            if row[3] and (row[2].lower().endswith((".jpg", ".jpeg", ".png")) or
                           re.search(r"\b(?:fig(?:ure)?\.?|diagram|plot)\b",
                                     row[6], re.I)):
                ranked[i] = replace(c, role="diagram")
    ordered = []
    visual = next((c for c in ranked if collection.span_location(c.ref)[0][3]), None)
    if visual_required and visual:
        ordered.append(visual)
    for path in requested_files:
        match = next((c for c in ranked if c.path == path), None)
        if match is not None:
            ordered.append(match)
    for role in required_roles:
        match = next((c for c in ranked if c.role == role), None)
        if match is not None:
            ordered.append(match)
    selected, seen, excerpts, selected_refs = [], set(), set(), set()
    tokens = size = 0
    reason = None
    for candidate in itertools.chain(ordered, ranked):
        checkpoint()
        if len(selected) == MAX_HITS:
            break
        if candidate.parent in seen:
            continue
        seen.add(candidate.parent)
        ref = collection.anchor_window(candidate.ref)
        rows = collection.span_location(ref)
        header = _table_header(collection, rows)
        if header is False:
            reason = "missing_header"
            continue
        refs = [ref]
        if header and header not in selected_refs:
            refs.append(header)
        refs = [r for r in refs if r not in selected_refs]
        texts = [_preview(collection.span_location(r)) for r in refs]
        cost = sum(map(_cost, texts))
        amount = sum(len(t.encode()) for t in texts)
        if (tokens + cost > token_budget or size + amount > BYTE_BUDGET
                or len(refs) + len(selected) > MAX_HITS):
            reason = "budget_exhausted"
            continue
        identity = (candidate.path if requested_files else "", candidate.role, texts[0] if texts else "")
        if not texts or identity in excerpts:
            continue
        excerpts.add(identity)
        selected.extend((r, candidate) for r in refs)
        selected_refs.update(refs)
        size += amount
        tokens += cost
    if trace:
        now = time.monotonic_ns()
        metrics["anchored_read"] = now - started
        started = now
    verified = read_anchors(collection, [r for r, _ in selected], directories, check)
    if trace:
        metrics["source_verification"] = time.monotonic_ns() - started
    items = [_item(hit, candidate, i) for i, (hit, (_, candidate)) in
             enumerate(zip(verified, selected, strict=True), 1)]
    collection.current()
    missing = [r for r in required_roles if not any(i["role"] == r for i in items)]
    if len(requested_files) > 1 and set(requested_files) - {i["file"] for i in items}:
        reason = reason or "missing_role"
    elif not missing and items:
        reason = None
    return PackedEvidence(items, missing, tokens, collection.generation, reason, metrics)


def verify_evidence(collection, items, *, directories=None, check=None, stage_ns=None):
    started = time.monotonic_ns() if stage_ns is not None else None
    if directories is None:
        directories = [i["scope"] for i in items]
    hits = read_anchors(collection, [i["ref"] for i in items], directories, check)
    for published, hit in zip(items, hits, strict=True):
        candidate = Candidate((), published["matched_ref"], published["scope"], published["role"])
        current = _item(hit, candidate, 1)
        keys = ("span_id", "text", "file", "page", "member", "lines", "generation",
                "start_byte", "end_byte", "canonical_sha256", "sha256", "provenance")
        if (not _scope(hit["path"], published["scope"]) or
                any(current[k] != published[k] for k in keys)):
            raise ValueError("Source or canonical evidence changed before release")
    if started is not None:
        elapsed = time.monotonic_ns() - started
        stage_ns["source_verification"] = stage_ns.get("source_verification", 0) + elapsed
