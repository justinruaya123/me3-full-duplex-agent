"""Offline image-only OCR, exact-identifier and arrow abstention supplement."""
import argparse
import asyncio
from collections import Counter
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile
from unittest.mock import patch

from integrations.me4 import backend, rag_host
from me3.file_collection import build
from me3.file_parents import encoder_fingerprint
from me3.local_file_embeddings import local_embedder


def grade_ocr(expected, kind, speech, items):
    if kind == "clarification":
        return "abstained"
    if kind != "answer" or "The OCR reads:" not in speech or not items:
        return "unsupported"
    patterns = [re.compile(r"(?<![\w.+-])" + re.escape(expected[k]) + r"(?![\w.-])")
                for k in ("identifier", "quantity")]

    def matches(text):
        normalized = " ".join(text.replace("−", "-").split())
        return all(pattern.search(normalized) for pattern in patterns)

    if (any(i["file"] != expected["file"] for i in items)
            or not matches(speech)):
        return "unsupported"
    supported = any(i["provenance"] == "ocr" and
                    matches(i["text"]) for i in items)
    return "verified" if supported else "unsupported"


def grade_arrow(kind, reason):
    if kind == "clarification" and reason == "visual_unavailable":
        return "visual_abstention"
    return "unlocated" if kind == "clarification" else "unsupported"


def _corpus(root):
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(size=46)
    expected = []
    for filename, identifier, quantity in (
        ("scan-a.png", "BRX-8401", "-12 kPa"), ("scan-b.png", "BRX-8410", "19 kPa"),
        ("scan-c.png", "LMZ-3702", "-41 mV"), ("scan-d.png", "LMZ-3720", "63 mV"),
    ):
        image = Image.new("RGB", (960, 280), "white")
        draw = ImageDraw.Draw(image)
        draw.text((45, 25), "Sensor " + identifier, fill="black", font=font)
        draw.text((45, 135), "Threshold: " + quantity, fill="black", font=font)
        image.save(root / filename)
        expected.append({"file": filename, "identifier": identifier, "quantity": quantity})
    for name, right in (("panel-a.png", True), ("panel-b.png", False)):
        image = Image.new("RGB", (960, 280), "white")
        draw = ImageDraw.Draw(image)
        draw.text((25, 80), "NORTH", font=font, fill="black")
        draw.text((700, 80), "SOUTH", font=font, fill="black")
        draw.line((270, 120, 670, 120), fill="black", width=9)
        point = 670 if right else 270
        base = point + (-55 if right else 55)
        draw.polygon([(point, 120), (base, 91), (base, 149)], fill="black")
        image.save(root / name)
    return expected


async def evaluate(model_dir):
    with tempfile.TemporaryDirectory(prefix="me4-visual-") as tmp:
        folder = Path(tmp)
        root, cache = folder / "pages", folder / "index"
        root.mkdir()
        expected = _corpus(root)
        model = local_embedder(model_dir.resolve())
        report = build(root, cache, ocr=True, embedder=model, ocr_workers=1)
        if report["ready"] != 6 or report["ocr_pages"] != 6:
            raise RuntimeError("Image-only corpus was not fully indexed by local OCR")
        env = {"ME3_LECTURE_SOURCE": str(root), "ME3_LECTURE_CACHE": str(cache),
               "ME4_FILES_DIR": str(root), "ME4_FILES_MODEL_DIR": str(model_dir.resolve())}
        # No provider, Brave lookup, durable worker or media output is allowed
        # in this retrieval and extractive-host qualification.
        with patch.object(backend, "worker", return_value=object()):
            host = backend.Host(env)
        rows = []
        try:
            await host.rag.start()

            async def ask(question, role):
                intent = rag_host.legacy_intent(question)
                intent.update(version=1, original=question, must_ground=True,
                              deadline_ms=750 if role == "arrow" else 250)
                rev = len(rows) + 1
                key = {"session_id": "visual-fixture", "owner_scope": "fixture",
                       "revision": rev, "epoch": None}
                frames = []
                with (patch.object(backend, "emit", side_effect=frames.append),
                      patch.object(host, "get_foreground", side_effect=AssertionError("provider call")),
                      patch.object(host, "lookup", side_effect=AssertionError("public lookup"))):
                    await host.answer({"revision": rev, "epoch": None, "text": question,
                                       "history": [], "turn_key": key, "intent": intent})
                result = frames[-1]
                view = result.get("presentation", {})
                speech = " ".join(s["text"] for s in view.get("speech", []))
                return view.get("kind"), result.get("decision_reason"), speech, result.get("items", [])

            for e in expected:
                question = f"What threshold does the document give for sensor {e['identifier']}?"
                kind, reason, speech, items = await ask(question, "ocr")
                score = grade_ocr(e, kind, speech, items)
                rows.append({"case": e["identifier"], "track": "ocr_quantity",
                             "expected": e["quantity"], "outcome": score, "reason": reason})
            for missing in ("BRX-8403", "LMZ-3740"):
                kind, reason, _, _ = await ask(f"What threshold does the document give for {missing}?", "id")
                score = "absent_identifier" if kind == "clarification" and reason == "no_match" else "unsupported"
                rows.append({"case": missing, "track": "absent_near_identifier", "outcome": score, "reason": reason})
            for filename in ("panel-a.png", "panel-b.png"):
                question = f"In {filename} on page 1, which label does the arrow point toward?"
                kind, reason, _, _ = await ask(question, "arrow")
                rows.append({"case": filename, "track": "reversed_arrows",
                             "outcome": grade_arrow(kind, reason), "reason": reason})
        finally:
            await host.close()
        corpus = sorted((p.name, hashlib.sha256(p.read_bytes()).hexdigest()) for p in root.iterdir())
        return {"scope": "synthetic PNGs; real local English OCR and MiniLM; typed Python host; no vision provider or audio",
                "platform": platform.platform(), "ocr_pages": report["ocr_pages"], "native_text_pages": 0,
                "tesseract": subprocess.check_output(["tesseract", "--version"], text=True).splitlines()[0],
                "libraries": {p: importlib.metadata.version(p) for p in ("Pillow", "onnxruntime", "tokenizers")},
                "encoder_fingerprint": encoder_fingerprint(model),
                "corpus_sha256": hashlib.sha256(json.dumps(corpus).encode()).hexdigest(),
                "outcomes": dict(Counter(r["outcome"] for r in rows)), "cases": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = asyncio.run(evaluate(args.model))
    with args.output.open("x", encoding="utf-8") as dest:
        json.dump(report, dest, indent=2)
        dest.write("\n")


if __name__ == "__main__":
    main()
