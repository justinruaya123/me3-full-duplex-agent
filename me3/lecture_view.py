"""Read one branch or verified page from the operator-selected lecture index."""

import argparse
import hashlib
import json
import os
import sys

from me3.file_collection import open_collection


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


def main():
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
            ids, total = collection.sample(args.path)
            if not ids:
                raise ValueError("File is unavailable")
            hit = collection.read(ids[0])
            print(json.dumps({"file":hit["path"], "page":hit.get("page"),
                              "text":hit["text"], "passages":total}))
        else:
            refs = collection.page_refs(args.path, int(args.cursor))
            image = collection.pixels(collection.read(refs[0]))
            if hashlib.sha256(image).hexdigest() != args.digest:
                raise ValueError("Page contents changed")
            sys.stdout.buffer.write(image)


if __name__ == "__main__":
    main()
