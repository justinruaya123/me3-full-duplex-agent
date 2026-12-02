"""The operator-selected lecture tree shared by Beemo's Files and prompts."""

import re
import sqlite3
from pathlib import Path

from me3.file_collection import MAX_HITS, open_collection, query_branches
from me3.lecture_view import branch

THEORY_2026 = "versions/2026/theory"
COURSE_CODE = re.compile(r"\b([a-z]{2,6})[ _-]?(\d{2,3})\b", re.I)
YEAR = re.compile(r"\b20[0-9]{2}\b")
SLIDES = re.compile(r"\b(?:slides?|decks?|lectures?)\b", re.I)
REFERENCES = re.compile(r"\b(?:references?|textbooks?|books?)\b", re.I)
MATERIAL_ONLY = re.compile(
    r"(?:(?:from|in|using|according to)\s+)?(?:(?:the|its)\s+)?"
    r"(?:reference(?:\s+books?)?|textbooks?|books?|(?:lecture\s+)?(?:slides?|decks?))[?.!]*",
    re.I,
)
FOLDER_QUESTION = re.compile(
    r"(?:what(?: is|'s)? (?:in |inside )?(?:the |my |our )?(?:working folder|project context)"
    r"|(?:what|which) (?:lecture |project )?(?:files|folders|lectures|topics|materials)"
    r" (?:(?:can|do) you (?:see|access|have(?: access to)?)|are (?:available|in (?:the |our )?(?:working folder|project context)))"
    r"|(?:show|list) (?:me )?(?:the |my |our )?(?:lecture |project )?(?:files|folders|lectures|topics|project context)"
    r"(?: (?:here|in (?:the |our )?(?:working folder|project context)))?)[?.!]*",
    re.I,
)


def collection_for(env):
    source, cache = env.get("ME3_LECTURE_SOURCE"), env.get("ME3_LECTURE_CACHE")
    if not source or not cache:
        raise ValueError("Set ME3_LECTURE_SOURCE and ME3_LECTURE_CACHE for the project lecture collection")
    return open_collection(Path(source), Path(cache))


def default_branch(collection):
    if branch(collection, THEORY_2026, limit=1)["items"]:
        return THEORY_2026
    return ""


def evidence_branch(collection, question, *, project_files=False):
    year = YEAR.search(question)
    if year:
        return f"versions/{year[0]}"
    if project_files and not re.search(r"\b(?:examples?|lectures?|slides?|theory)\b", question, re.I):
        return None
    return default_branch(collection) or None


def _course_key(match):
    return match[1].lower() + match[2]


def _courses(collection):
    courses = {}
    for item in branch(collection, "courses", limit=32)["items"]:
        code = COURSE_CODE.fullmatch(item["name"])
        if item["kind"] == "folder" and code:
            courses[_course_key(code)] = (
                f"{code[1].upper()} {code[2]}", "courses/" + item["name"],
            )
    return courses


def managed_evidence_requests(collection, question):
    """Keep separate searches for named course materials and lecture versions."""
    mentions = list(COURSE_CODE.finditer(question))
    courses = _courses(collection) if mentions else {}
    if any(_course_key(m) not in courses and (m[1].isupper() or m[1].lower() in
           {"cs", "ee", "ai", "math", "phys", "chem", "ece", "eng"}) for m in mentions):
        raise ValueError("scope_unavailable: requested course is not indexed")
    selected = list(dict.fromkeys(
        _course_key(match) for match in mentions if _course_key(match) in courses
    ))
    if not selected and len(set(YEAR.findall(question))) <= 1:
        return [(question, evidence_branch(collection, question, project_files=True))]

    def scopes(text):
        years = YEAR.findall(text)
        codes = list(dict.fromkeys(
            _course_key(match) for match in COURSE_CODE.finditer(text)
            if _course_key(match) in courses
        ))
        kinds = [kind for kind, pattern in (("slides", SLIDES), ("reference", REFERENCES))
                 if pattern.search(text)]
        if not codes and not years and kinds and len(selected) == 1:
            codes = selected
        targets = []
        for code in codes:
            folder = courses[code][1]
            targets.extend(f"{folder}/{kind}" for kind in kinds)
            if not kinds:
                targets.append(folder)
        for year in years:
            if not codes or re.search(rf"(?:versions/{year}\b|\b{year}\s+theory\b)", text, re.I):
                targets.append(f"versions/{year}")
        return targets

    requests = {}
    current = []
    for clause in query_branches(question):
        parts = [clause]
        for joiner in re.finditer(r"\s+(?:with|to|versus|vs\.?)\s+", clause, re.I):
            pair = [clause[:joiner.start()], clause[joiner.end():]]
            if all(scopes(part) for part in pair):
                parts = pair
                break
        for part in parts:
            current = scopes(part) or current
            for folder in current:
                search = question if MATERIAL_ONLY.fullmatch(part.strip()) else part
                requests.setdefault(folder, []).append(search)
    if len(requests) > MAX_HITS:
        raise ValueError(f"Name at most {MAX_HITS} project contexts per question")
    if not requests:
        return [(question, evidence_branch(collection, question, project_files=True))]
    if len(requests) == 1:
        return [(question, next(iter(requests)))]
    return [
        (question if question in parts else " ".join(dict.fromkeys(parts)), folder)
        for folder, parts in requests.items()
    ]


def project_catalog(env):
    try:
        with collection_for(env) as collection:
            folder = default_branch(collection)
            tree = branch(collection, folder, limit=16)
            managed = bool(env.get("ME4_FILES_DIR"))
            root = branch(collection, "", limit=16) if managed else tree
            courses = dict(_courses(collection).values()) if managed else {}
    except (OSError, ValueError, sqlite3.Error):
        return None
    return {
        "collection": tree["root"],
        "default_folder": folder or ".",
        "folders": [item["name"] for item in tree["items"] if item["kind"] == "folder"],
        "root_entries": [item["name"] for item in root["items"]],
        "courses": courses,
    }


def browse_target(text):
    text = text.strip()
    if text in {"/browse", "/files"}:
        return ""
    if FOLDER_QUESTION.fullmatch(text):
        return THEORY_2026 if re.search(r"\b(?:lectures?|topics)\b", text, re.I) else ""
    if text.startswith("/browse "):
        return text.removeprefix("/browse ").strip()
    return None


def browse_reply(env, target):
    with collection_for(env) as collection:
        default = default_branch(collection)
        if target == ".":
            folder = ""
        elif target and target.startswith("versions/"):
            folder = target
        elif env.get("ME4_FILES_DIR"):
            code = COURSE_CODE.fullmatch(target)
            course = _courses(collection).get(_course_key(code)) if code else None
            folder = course[1] if course else target
        else:
            folder = "/".join(part for part in (default, target) if part)
        tree = branch(collection, folder, limit=32)
        if target and target != "." and not tree["items"] and default and env.get("ME4_FILES_DIR"):
            folder = default + "/" + target
            tree = branch(collection, folder, limit=32)
    items = tree["items"]
    heading = "Project context · " + (folder or tree["root"])
    if not items:
        return "I found no indexed entries in that lecture folder.", heading
    labels = [item["name"] + ("/" if item["kind"] == "folder" else "") for item in items]
    markdown = heading + "\n\n" + "\n".join("- " + label for label in labels)
    if tree["next"]:
        markdown += "\n- Browse a subfolder to narrow the list."
    speech = f"I found {'at least ' if tree['next'] else ''}{len(items)} entries in that lecture folder. The list is on screen."
    if folder == THEORY_2026 and all(item["kind"] == "folder" for item in items) and len(items) <= 6:
        topics = [re.sub(r"[^\w -]", " ", item["name"]).strip() for item in items]
        speech = "The 2026 theory lecture folders are " + ", ".join(filter(None, topics)) + "."
    return speech, markdown.encode()[:8192].decode(errors="ignore")
