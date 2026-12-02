"""Grade lecture citations and compare embedded pictures with the selected source."""

import argparse
import base64
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from me3.file_collection import open_collection
from me3.file_visual import checked_box, render


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def overlap(a, b):
    area = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    union = sum((c[2] - c[0]) * (c[3] - c[1]) for c in (a, b)) - area
    return area / union


def assess_answer(case, result, docs):
    claims = result.get("claims", [])
    verified = [c for c in claims if c["path"] in docs and
                docs[c["path"]]["sha256"] == c.get("sha256") and
                1 <= c["page"] <= docs[c["path"]]["pages"]]
    roles = []
    for ref in case["references"]:
        boxes = [checked_box(c["bbox"]) for c in verified
                 if (c["path"], c["page"]) == (ref["member"], ref["page"])]
        best = max((overlap(box, ref["bbox"]) for box in boxes), default=0)
        roles.append({"path": ref["member"], "page": ref["page"],
                      "cited": bool(boxes), "best_iou": round(best, 3),
                      "region_match": best >= 0.30})
    return {"case": case["id"], "status": result.get("status"),
            "claims": len(claims), "verified_claims": len(verified), "roles": roles}


class StudyHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading = ""
        self.claim = ""
        self.field = ""
        self.caption = ""
        self.figures = []
        self.pictures = []

    def handle_starttag(self, tag, attrs):
        if tag in {"h2", "p", "figcaption"}:
            self.field = {"h2": "heading", "p": "claim", "figcaption": "caption"}[tag]
            setattr(self, self.field, "")
        if tag == "figure":
            self.pictures = []
            self.caption = ""
        if tag == "img":
            self.pictures.append(dict(attrs).get("src", ""))

    def handle_data(self, data):
        if self.field:
            setattr(self, self.field, getattr(self, self.field) + data)

    def handle_endtag(self, tag):
        if tag in {"h2", "p", "figcaption"}:
            self.field = ""
        if tag == "figure":
            self.figures.append((self.heading, self.claim, self.caption, self.pictures))


def assess_site(site, source, docs):
    parser = StudyHTML()
    parser.feed(site.read_text())
    figures = []
    for heading, claim, caption, pictures in parser.figures:
        entry = {"heading": heading, "claim": claim, "caption": caption}
        figures.append(entry)
        match = re.fullmatch(r"(.+?) · p\. (\d+) · region (\[.*\])", caption)
        entry["verified_source_images"] = False
        if not match or match[1] not in docs:
            continue
        name, page, box = match[1], int(match[2]), checked_box(json.loads(match[3]))
        if not 1 <= page <= docs[name]["pages"]:
            continue
        data = (source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != docs[name]["sha256"]:
            continue
        expected = {"data:image/png;base64," + base64.b64encode(
            render(name, data, page, box)).decode(), "data:image/jpeg;base64," +
            base64.b64encode(render(name, data, page)).decode()}
        entry["verified_source_images"] = len(pictures) == 2 and set(pictures) == expected
    return {"file": site.name, "sha256": hashlib.sha256(site.read_bytes()).hexdigest(),
            "figures": figures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--site", type=Path)
    parser.add_argument("--cache", type=Path,
                        help="Also replay the frozen searches on this installed index")
    parser.add_argument("--source", type=Path, default=ROOT / ".local/lecture-source")
    args = parser.parse_args()
    docs = {d["path"]: d for d in json.loads((HERE / "sources.json").read_text())["documents"]}
    cases = json.loads((HERE / "cases.json").read_text())["cases"]
    output = {}
    for case in cases:
        if "references" not in case:
            continue
        path = args.answers / ("qa-" + case["id"] + ".json")
        if path.exists():
            output[case["id"]] = assess_answer(case, json.loads(path.read_text()), docs)
        else:
            output[case["id"]] = {"status": "missing"}
        if args.cache:
            with open_collection(args.source, args.cache) as collection:
                hits = collection.search(case["prompt"])
            output[case["id"]]["retrieval_replay"] = [
                {"member": hit["path"], "page": hit.get("page")} for hit in hits
            ]
    if args.site:
        output["website"] = assess_site(args.site, args.source, docs)
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
