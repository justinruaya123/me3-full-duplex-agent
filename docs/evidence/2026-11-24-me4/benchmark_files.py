"""Compare terminal passage retrieval from the same directory and ZIP fixtures."""

import hashlib
import json
import platform
import random
import resource
import sqlite3
import sys
import tempfile
from pathlib import Path
from time import perf_counter_ns
from zipfile import ZipFile

from benchmark_lexical import QUERIES, REVISION, distribution, documents, write_zip

from me3.file_collection import build, open_collection
from me3.files import prepare


def elapsed(start):
    return (perf_counter_ns() - start) / 1e6


def scan(source):
    """Read all uncompressed member bytes and hash them with normal OS caching."""
    h = hashlib.sha256()
    if source.is_dir():
        for p in sorted(source.rglob("*")):
            if p.is_file():
                h.update(p.read_bytes())
    else:
        with ZipFile(source) as z:
            for m in sorted(z.infolist(), key=lambda m: m.filename):
                h.update(z.read(m))
    return h.hexdigest()


def measure(source, cache):
    scans = []
    for _ in range(10):
        start = perf_counter_ns()
        content_hash = scan(source)
        scans.append(elapsed(start))
    start = perf_counter_ns()
    status = build(source, cache)
    build_ms = elapsed(start)
    status.pop("generation")
    rebuilds = []
    for _ in range(10):
        start = perf_counter_ns()
        build(source, cache)
        rebuilds.append(elapsed(start))
    times = {
        k: []
        for k in (
            "rank",
            "verified_read",
            "search_and_read",
            "prompt",
            "reopen_search_and_read",
        )
    }
    rows = []
    schedule = [q for _, q, _ in QUERIES] * 12
    random.Random(231).shuffle(schedule)
    with open_collection(source, cache) as c:
        for kind, q, gold in QUERIES:
            hits = c.search(q)
            ranks = [
                next(
                    (
                        i
                        for i, h in enumerate(hits, 1)
                        if h["path"] == path
                        and h["line_start"] <= line <= h["line_end"]
                    ),
                    None,
                )
                for path, line in gold
            ]
            rows.append(
                {
                    "kind": kind,
                    "question": q,
                    "targets": gold,
                    "ranks": ranks,
                    "hits": [(h["path"], h["line_start"], h["line_end"]) for h in hits],
                }
            )
        for q in schedule:
            start = perf_counter_ns()
            ids = c.candidates(q)
            split = perf_counter_ns()
            c.read_many(ids)
            stop = perf_counter_ns()
            times["rank"].append((split - start) / 1e6)
            times["verified_read"].append((stop - split) / 1e6)
            times["search_and_read"].append((stop - start) / 1e6)
            start = perf_counter_ns()
            prepare(c, q)
            times["prompt"].append(elapsed(start))
        size = c.target.stat().st_size
    for q in schedule:
        start = perf_counter_ns()
        with open_collection(source, cache) as c:
            c.search(q)
        times["reopen_search_and_read"].append(elapsed(start))
    return {
        "content_hash": content_hash,
        "coverage": status,
        "build_ms": round(build_ms, 3),
        "rebuild": distribution(rebuilds),
        "index_bytes": size,
        "read_and_hash": distribution(scans),
        "queries": rows,
        "timings": {key: distribution(values) for key, values in times.items()},
    }


def main():
    docs = documents()
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, batches in [("project", 0), ("scaled", 128), ("extended", 512)]:
            packed = root / f"{name}.zip"
            folder = root / name
            write_zip(packed, docs, bool(batches), batches=batches)
            with ZipFile(packed) as z:
                total = sum(m.file_size for m in z.infolist())
                # Only names from the pinned Git tree or our own scale fixture.
                for m in z.infolist():
                    target = folder / m.filename
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(m))
            entry = {
                "input_bytes": total,
                "zip_bytes": packed.stat().st_size,
                "directory": measure(folder, root / "cache"),
                "zip": measure(packed, root / "cache"),
            }
            assert entry["directory"]["content_hash"] == entry["zip"]["content_hash"]
            results[name] = entry
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(
        json.dumps(
            {
                "revision": REVISION,
                "arch": platform.machine(),
                "os": platform.platform(),
                "python": platform.python_version(),
                "sqlite": sqlite3.sqlite_version,
                "peak_mib": round(
                    peak / (1024**2 if sys.platform == "darwin" else 1024), 2
                ),
                "results": results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
