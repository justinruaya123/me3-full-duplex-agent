"""Local routing hint. Only a boolean leaves the index before tool selection."""

import argparse
import re
from pathlib import Path

from me3.file_collection import _terms, open_collection


REQUEST_WORDS = set(
    "make me create build a an one some simple different short please give "
    "website site summary study sheet page handout tell explain work need "
    "want about show like information also use compare point mean other "
    "could should would let help question answer".split()
)


def has_evidence(collection, prompt):
    # Drop conversational framing before asking whether the subject occurs locally.
    subject = re.sub(r"\b(?:get(?:ting)? started|(?:start|begin)(?:ning)? "
                     r"(?:learning|working))(?:\s+(?:with|on|about))?\b",
                     " ", prompt, flags=re.IGNORECASE)
    words = [word for word in _terms(subject) if len(word) > 1
             and word not in REQUEST_WORDS]
    if not words:
        return False
    # A common word on one page is weak evidence for an unrelated spoken question.
    # A named topic/file or several terms on the same page is a stronger signal.
    terms = [w for w in words if w not in {"there", "here", "today", "really", "please",
             "again", "doing", "going", "hear", "hello", "thanks", "good", "happens"}][:24]
    if not terms:
        return False
    total = collection.passage_count()
    hits = {}
    for term in terms:
        rows = collection.db.execute(
            "SELECT rowid,path FROM passages WHERE passages MATCH ? LIMIT 257",
            (f'"{term}"',),
        ).fetchall()
        for rowid, path in rows:
            if term in _terms(path):
                return True
            hits[rowid] = hits.get(rowid, 0) + 1
        if len(terms) == 1 and rows and len(rows) <= max(2, total // 4):
            return True
    return max(hits.values(), default=0) >= max(2, (len(terms) + 1) // 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("prompt")
    args = parser.parse_args()
    with open_collection(args.source, args.cache) as collection:
        print("yes" if has_evidence(collection, args.prompt) else "no")


if __name__ == "__main__":
    main()
