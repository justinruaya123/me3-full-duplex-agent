"""Grounded draft admission. Source membership and semantic support are distinct."""
import json
import re

START = re.compile(r'^\s*\{\s*"decision"\s*:\s*')
RECORDS = re.compile(r'\s*,\s*"records"\s*:\s*\[\s*')
NUMBER = re.compile(r'(?<!\w)[+−-]?\d+(?:[.,]\d+)*(?:\s*(?:°[CF]|[kM]?Hz|mV|µs|ms|%))?', re.I)
IDENTIFIER = re.compile(r'\b[A-Za-z][A-Za-z0-9]*[-_][A-Za-z0-9]*\d[A-Za-z0-9]*\b')
NEGATION = re.compile(r"\b(?:not|never|cannot|without|only|unless)\b", re.I)


def first_record(wire):
    start = START.match(wire)
    if not start:
        return None
    decoder = json.JSONDecoder()
    try:
        decision, offset = decoder.raw_decode(wire, start.end())
        if decision != {"action":"answer", "reason":"sufficient", "missing_roles":[], "anchor_id":None}:
            return None
        records = RECORDS.match(wire, offset)
        if records:
            record, _ = decoder.raw_decode(wire, records.end())
            return record if isinstance(record, dict) else None
    except ValueError:
        pass
    return None


def words(text):
    text = re.sub(r"(?m)^[ |:\-]+$", "", text).replace("<", " less than ").replace(">", " greater than ")
    return re.findall(r"[\w]+|[−+<>≤≥%°µ]", text.casefold().replace("−", " minus ").replace("-", " minus "))


def validate_claim(record, items):
    lookup = {(e["source"], e["span_id"]): e for e in items}
    try:
        sources = [lookup[(s["evidence_id"], s["span_id"])] for s in record["support"]]
    except (TypeError, KeyError) as exc:
        raise ValueError("Unknown grounded support") from exc
    speech = record["speech"]
    if not sources or record["claim_type"] not in {"source_claim", "derived"}:
        raise ValueError("Answer requires a supported claim")
    if set(speech["evidence_ids"]) != {s["source"] for s in sources}:
        raise ValueError("Grounded speech references differ from support")
    evidence = " ".join(s["text"] for s in sources)
    for line in (speech["text"], speech.get("text_without_visual")):
        if not line:
            continue
        def numbers(text):
            return {n.replace("−","-").replace(" ","") for n in NUMBER.findall(text)}
        if not numbers(line) <= numbers(evidence) or not set(IDENTIFIER.findall(line)) <= set(IDENTIFIER.findall(evidence)):
            raise ValueError("Unsupported numerical value or identifier")
        # Use a conservative policy for claims about quantities and conditions.
        # Citation membership alone cannot detect inversions with the same numbers.
        clean = line.removeprefix("The OCR reads: ")
        if NEGATION.search(evidence) and not NEGATION.search(clean):
            raise ValueError("Grounded claim omitted a source qualification")
        proposed = words(clean)
        supported = [words(s["text"]) for s in sources]
        if NUMBER.search(clean) or NEGATION.search(evidence) or IDENTIFIER.search(clean):
            phrase = " " + " ".join(proposed) + " "
            if not any(phrase in " " + " ".join(row) + " " for row in supported):
                raise ValueError("Unsupported numerical or conditional clause")
        else:
            vocabulary = {word for row in supported for word in row}
            if set(proposed) - vocabulary - {"the","a","an","is","are","it","in","of","this","that","and","so"}:
                raise ValueError("Unsupported claim vocabulary")


def extractive(items):
    records = []
    for i, item in enumerate(items):
        rows = [re.sub(r"\s*\|\s*", ", ", line.strip(" |")) for line in item["text"].splitlines()
                if line.strip() and not re.fullmatch(r"[\s|:-]+", line)]
        text = " ".join(" ".join(line.split()) for line in rows)
        text = text.replace("<", " less than ").replace(">", " greater than ")
        if item.get("provenance") == "ocr":
            text = "The OCR reads: " + text
        if not text or len(text) > 3800:
            raise ValueError("Extractive evidence does not fit a speech segment")
        speech = {"text":text, "evidence_ids":[item["source"]],
                  "after_visual_id":None, "text_without_visual":None}
        records.append({"segment_id":f"excerpt-{i+1}", "claim_type":"source_claim", "speech":speech,
                        "support":[{"evidence_id":item["source"], "span_id":item["span_id"]}]})
    return {"decision":{"action":"answer", "reason":"sufficient", "missing_roles":[], "anchor_id":None},
            "records":records, "visuals":[]}
