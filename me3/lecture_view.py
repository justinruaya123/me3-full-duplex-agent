"""Read one branch or verified page from the operator-selected lecture index."""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from zipfile import BadZipFile

from me3.file_collection import open_collection

REQUEST_BYTES = 65_536


def branch(collection, parent, after="", limit=48):
    if parent and (len(parent) > 4096 or "\\" in parent or
                   any(not part or part.startswith(".") for part in parent.split("/"))):
        raise ValueError("Invalid collection branch")
    prefix = parent + "/" if parent else ""
    rows = collection.db.execute("""
        WITH children AS (
          SELECT substr(path, length(:prefix)+1) AS tail FROM members
          WHERE issue='' AND substr(path,1,length(:prefix))=:prefix
        ), names AS (
          SELECT CASE WHEN instr(tail,'/') THEN substr(tail,1,instr(tail,'/')-1)
                 ELSE tail END AS name, instr(tail,'/')>0 AS folder FROM children
        ) SELECT name,max(folder) FROM names WHERE name>:after
          GROUP BY name ORDER BY name LIMIT :count
    """, {"prefix":prefix, "after":after, "count":limit+1}).fetchall()
    items = [{"name":name, "kind":"folder" if folder else "file"} for name, folder in rows[:limit]]
    return {"root":collection.source.name, "generation":collection.generation,
            "items":items, "next":items[-1]["name"] if len(rows)>limit else None}


def preview(collection, path):
    ids, total = collection.sample(path)
    if not ids:
        raise ValueError("File is unavailable")
    hit = collection.read(ids[0])
    return {"file": hit["path"], "page": hit.get("page"),
            "text": hit["text"], "passages": total}


def serve(source, cache):
    """Read framed metadata requests and reopen the published index for each."""
    while line := sys.stdin.buffer.readline(REQUEST_BYTES + 1):
        if len(line) > REQUEST_BYTES or not line.endswith(b"\n"):
            raise ValueError("Invalid Files request frame")
        try:
            request = json.loads(line)
            if (not isinstance(request, list) or len(request) != 3
                    or not all(isinstance(value, str) for value in request)):
                raise ValueError("Invalid Files request")
            operation, path, cursor = request
            with open_collection(source, cache) as collection:
                if operation == "branch":
                    result = branch(collection, path, cursor)
                elif operation == "preview":
                    result = preview(collection, path)
                else:
                    raise ValueError("Unsupported Files request")
        except (OSError, ValueError, RuntimeError, sqlite3.Error, BadZipFile):
            result = None
        print(json.dumps(result), flush=True)


def main():
    if sys.argv[1:] == ["--serve"]:
        serve(os.environ["ME3_LECTURE_SOURCE"], os.environ["ME3_LECTURE_CACHE"])
        return
    parser = argparse.ArgumentParser()
    parser.add_argument("op", choices=("branch","image","preview"))
    parser.add_argument("path")
    parser.add_argument("cursor")
    parser.add_argument("digest", nargs="?")
    args = parser.parse_args()
    with open_collection(os.environ["ME3_LECTURE_SOURCE"], os.environ["ME3_LECTURE_CACHE"]) as collection:
        if args.op == "branch":
            print(json.dumps(branch(collection, args.path, args.cursor)))
        elif args.op == "preview":
            print(json.dumps(preview(collection, args.path)))
        else:
            refs = collection.page_refs(args.path, int(args.cursor))
            image = collection.pixels(collection.read(refs[0]))
            if hashlib.sha256(image).hexdigest() != args.digest:
                raise ValueError("Page contents changed")
            sys.stdout.buffer.write(image)


if __name__ == "__main__":
    main()
