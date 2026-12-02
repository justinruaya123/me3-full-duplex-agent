"""Grounded draft admission. Source membership and semantic support are distinct."""
from collections import Counter
from decimal import Decimal, localcontext
import json
import re

START = re.compile(r'^\s*\{\s*"decision"\s*:\s*')
RECORDS = re.compile(r'\s*,\s*"records"\s*:\s*\[\s*')
QUALIFICATION = re.compile(
    r"\b(?:no|not|never|cannot|without|only|if|when|unless|except|however|but|"
    r"provided|assuming|below|above|less|greater|under|over|at least|at most|"
    r"approximately|about|between|from|maximum|minimum bound)\b|[<>=≤≥≈~±]", re.I,
)
OCR_PREFIX = "The OCR reads: "
# Derived speech is exactly "Calculated: X unit plus|minus Y unit equals Z unit."
# Each signed decimal operand is a literal in an unqualified native source.
DECIMAL = r"[+−-]?[0-9]{1,12}(?:\.[0-9]{1,6})?"
UNIT = r"(?:mV|V|kPa|Pa|ms|µs|s|kg|g|mm|cm|m)"
CALCULATION = re.compile(
    rf"Calculated: ({DECIMAL}) ({UNIT}) (plus|minus) ({DECIMAL}) \2 equals "
    rf"({DECIMAL}) \2\.?"
)
OPERAND = re.compile(
    rf"(?<![\w.+−-])({DECIMAL}) ({UNIT})(?=[.,;!?)\n]|$)"
)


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


def _spoken_text(source):
    rows = [re.sub(r"\s*\|\s*", ", ", line.strip(" |")) for line in source.splitlines()
            if line.strip() and not ("|" in line and re.fullmatch(r"[\s|:-]+", line))]
    text = " ".join(rows).replace("<", " less than ").replace(">", " greater than ")
    return " ".join(text.split())


def _native_text(source):
    return source.get("provenance", "native") == "native" and source["text"].strip() not in {
        "[Image]", "[Image-only page]",
    }


def _supported_excerpt(line, sources):
    label = line.startswith(OCR_PREFIX)
    clean = " ".join(line.removeprefix(OCR_PREFIX).split()).replace("−", "-").removesuffix(".")
    if not clean:
        return False
    for cited in sources:
        if label and cited.get("provenance") != "ocr":
            return False
        if not label and not _native_text(cited):
            return False
        source = _spoken_text(cited["text"]).replace("−", "-")
        if clean == source.removesuffix("."):
            continue
        # A shorter excerpt starts and ends on whole sentences. Preserve
        # qualifications and tables as complete spans. Each cited source must
        # support the sentence independently; separate claims can be records.
        if QUALIFICATION.search(source) or "|" in cited["text"]:
            return False
        if not re.search(r"(?:^|(?<=[.!?]) )" + re.escape(clean)
                         + r"(?:[.]?(?=$)|[.](?= ))", source):
            return False
    return True


def _calculated(line, sources):
    expr = CALCULATION.fullmatch(line)
    if not expr or len(sources) > 2:
        return False
    left, unit, op, right, result = expr.groups()
    numbers = [n.replace("−", "-") for n in (left, right, result)]
    a, b, c = map(Decimal, numbers)
    with localcontext(prec=24):
        if (a + b if op == "plus" else a - b) != c:
            return False
    occurrences = Counter()
    for i, source in enumerate(sources):
        if not _native_text(source) or QUALIFICATION.search(source["text"]):
            return False
        text = re.sub(r"([+−-])\s+(?=[0-9])", r"\1", source["text"])
        for match in OPERAND.finditer(text):
            if match[2] == unit:
                occurrences[(i, match[1].replace("−", "-"))] += 1
    # Two distinct source occurrences; each cited span must supply an operand.
    for i in range(len(sources)):
        j = len(sources) - i - 1
        left_key, right_key = (i, numbers[0]), (j, numbers[1])
        if occurrences[left_key] and occurrences[right_key] > int(left_key == right_key):
            return True
    return False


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
    admissible = _calculated if record["claim_type"] == "derived" else _supported_excerpt
    for line in (speech["text"], speech.get("text_without_visual")):
        if line is not None and not admissible(line, sources):
            raise ValueError("Unsupported source statement or calculation")


def extractive(items):
    records = []
    for i, item in enumerate(items):
        text = _spoken_text(item["text"])
        if item.get("provenance") == "ocr":
            text = OCR_PREFIX + text
        if not text or len(text) > 3800:
            raise ValueError("Extractive evidence does not fit a speech segment")
        speech = {"text":text, "evidence_ids":[item["source"]],
                  "after_visual_id":None, "text_without_visual":None}
        records.append({"segment_id":f"excerpt-{i+1}", "claim_type":"source_claim", "speech":speech,
                        "support":[{"evidence_id":item["source"], "span_id":item["span_id"]}]})
    return {"decision":{"action":"answer", "reason":"sufficient", "missing_roles":[], "anchor_id":None},
            "records":records, "visuals":[]}
