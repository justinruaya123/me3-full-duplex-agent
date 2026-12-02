"""Offline paired evidence replay. Only synthetic documents enter the index."""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "manifest.json").read_text())


def fixture(root):
    """Gold and transcripts are kept outside the indexed source directory."""
    rows = []
    families = MANIFEST["development_families"] + MANIFEST["holdout_families"]
    for i, name in enumerate(families):
        label = name + f"-{731 + i}"
        slide = f"courses/cs138/slides/{name}.md"
        book = f"courses/cs138/reference/{name}.md"
        old = f"versions/2025/theory/{name}.md"
        unit = f"−{31 + i} mV"
        guard = f"below {17 + i} kHz"
        condition = f"{label} must not use the offset above {29 + i} °C."
        archive = f"{118 + i} µs"
        for path, body in [
            (slide, f"{label} calibration table\nMode | offset (mV)\nIdle | {unit}\n{condition}"),
            (book, f"{name} calibration and stability\nThe {label} reference limit applies only {guard}."),
            (old, f"{name} 2025 pulse calibration\nThe {label} pulse lasts {archive}."),
        ]:
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(body + "\n", encoding="utf8")
        if name in MANIFEST["development_families"]:
            continue
        turns = [
            ("direct", f"From the CS 138 slides give the {label} idle offset.", {slide: unit}),
            ("followup", "What about the textbook?", {book: guard}),
            ("comparison", f"Compare the CS 138 slides and reference book limits for {label}.",
             {slide: unit, book: guard}),
            ("table", f"What condition does the CS 138 table for {label} give?", {slide: condition}),
            ("version", f"Use the 2025 version for the {label} pulse duration.", {old: archive}),
            ("no_answer", f"What does the CS 999 textbook say about {label}?", {}),
            ("interrupted", "Explain that last step.", {}),
            ("ambiguous_diagram", "Which way does the other arrow point?", {}),
        ]
        for n, (kind, question, gold) in enumerate(turns):
            rows.append((f"{name}-{n}", kind, question, gold))
    return rows


def metadata(checkout, model):
    import psutil
    return {"commit": subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"],
                                             text=True).strip(),
            "platform": platform.platform(), "machine": platform.machine(),
            "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
            "cpu_count": os.cpu_count(), "ram_bytes": psutil.virtual_memory().total,
            "packages": {n: importlib.metadata.version(n) for n in ("numpy", "tokenizers", "onnxruntime")},
            "assets": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                       (model / "model.onnx", model / "tokenizer.json")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=HERE.parents[1])
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--soak-seconds", type=float, default=0)
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    sys.path.insert(0, str(checkout))
    from integrations.me4.backend import evidence
    from me3.file_collection import build
    from me3.local_file_embeddings import local_embedder

    report = metadata(checkout, args.model)
    report["mode"] = "offline evidence replay, raw transcripts, no provider or playback"
    report["manifest_sha256"] = hashlib.sha256((HERE / "manifest.json").read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as d:
        source = Path(d) / "files"
        cache = Path(d) / "index"
        turns = fixture(source)
        model = local_embedder(args.model.resolve())
        started = time.monotonic()
        status = build(source, cache, embedder=model, ocr=False)
        report.update(build_seconds=time.monotonic()-started, index=status,
                      corpus_sha256=hashlib.sha256(b"".join(
                          p.relative_to(source).as_posix().encode()+b"\0"+p.read_bytes()
                          for p in sorted(source.rglob("*.md")))).hexdigest())
        env = {"ME4_FILES_DIR": str(source), "ME3_LECTURE_SOURCE": str(source),
               "ME3_LECTURE_CACHE": str(cache), "ME4_FILES_MODEL_DIR": str(args.model.resolve())}
        evidence("CS 138 Juniper calibration", env, explicit=True)
        rows = []
        began = time.monotonic()
        cpu = time.process_time()
        while True:
            for case, kind, question, gold in turns:
                start = time.monotonic_ns()
                row = {"id": case, "kind": kind, "role_count": len(gold)}
                try:
                    hits, _ = evidence(question, env, explicit=True)
                    retained = sum(any(h["file"] == path and expected in h["text"] for h in hits)
                                   for path, expected in gold.items())
                    row.update(count=len(hits), all_spans=(retained == len(gold) if gold else not hits),
                               retained=retained, recovered=sum(any(h["file"] == p for h in hits) for p in gold))
                except Exception as exc:
                    row["error"] = type(exc).__name__
                row["ms"] = round((time.monotonic_ns()-start)/1e6, 3)
                rows.append(row)
            if time.monotonic()-began >= args.soak_seconds:
                break
        good = [r["ms"] for r in rows if "error" not in r]
        report.update(rows=rows, errors=len(rows)-len(good), observations=len(rows),
                      cpu_seconds=time.process_time()-cpu, elapsed_seconds=time.monotonic()-began,
                      median_ms=statistics.median(good) if good else None,
                      p95_ms=sorted(good)[math.ceil(.95*len(good))-1] if len(good)>=100 else None,
                      peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                      (1 if sys.platform == "darwin" else 1024))
    args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
