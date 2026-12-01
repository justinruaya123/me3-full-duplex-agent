"""Run the unmodified search algorithm on pinned documents and a larger fixture."""

import hashlib
import json
import math
import platform
import random
import resource
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from lexical_trial import ROOT, build_index, original_line, search


REVISION = "2c32c17c85d572471400ef8287cf4d257f651ed4"
JOB = "docs/JOB_REPORTING.md"
ROUTE = "docs/OPENROUTER.md"
PI = "docs/RASPBERRY_PI_TESTING.md"
DEFER = (JOB, 17)
WORKER = (ROUTE, 17)
AEC = (PI, 111)
# Each target is an exact supporting line in the pinned Git tree.
QUERIES = (
    ("exact", "/defer ID", [DEFER]),
    ("exact", "openRouterRouting", [WORKER]),
    ("exact", "pywebrtc-audio==0.2.0", [AEC]),
    ("exact", "600-second deadline", [(JOB, 6)]),
    ("paraphrase", "Can I postpone the announcement until I ask for the result?", [DEFER]),
    ("paraphrase", "Does editing an assignment reuse the old worker process?", [WORKER]),
    ("paraphrase", "Which library provides echo cancellation on the board?", [AEC]),
    ("multi-source", "How can I defer a job notice and does revising the task reuse the worker process?",
     [DEFER, WORKER]),
    ("absent", "xyloturbine9000", []),
    ("absent", "What is the tungsten rating of the voice board?", []),
)


def documents():
    paths = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", REVISION, "--", "docs", "README.md"],
        cwd=ROOT, text=True,
    ).splitlines()
    return {p: subprocess.check_output(["git", "show", f"{REVISION}:{p}"], cwd=ROOT)
            for p in paths if p.endswith(".md")}


def write_zip(path, docs, scaled, *, batches=128):
    with ZipFile(path, "w") as archive:
        for name, data in docs.items():
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
        if scaled:
            for batch in range(batches):
                rows = (f"Inspection {batch:03d}-{i:04d}: the voice board logged "
                        f"worker status {i % 5} for job {batch * 512 + i}.\n"
                        for i in range(512))
                archive.writestr(ZipInfo(f"synthetic/inspection-{batch}.txt"),
                                 "".join(rows), compress_type=ZIP_DEFLATED)


def milliseconds(start):
    return (time.perf_counter_ns() - start) / 1_000_000


def distribution(values):
    ordered = sorted(values)
    return {"n": len(values),
            "p50_ms": round(ordered[math.ceil(.50 * len(values)) - 1], 3),
            "p95_ms": round(ordered[math.ceil(.95 * len(values)) - 1], 3)}


def query_once(db, archive, query, literal=False):
    started = time.perf_counter_ns()
    hits = search(db, query, literal=literal)
    search_ms = milliseconds(started)
    for hit in hits:
        if original_line(archive, hit) != hit["body"]:
            raise ValueError("Source verification failed")
    return hits, search_ms


def measure(folder, docs, scaled):
    name = "scaled" if scaled else "project"
    source = folder / f"{name}.zip"
    index = folder / f"{name}.sqlite3"
    write_zip(source, docs, scaled)
    started = time.perf_counter_ns()
    with ZipFile(source) as archive, closing(sqlite3.connect(index)) as db:
        build_index(archive, db)
    build_ms = milliseconds(started)
    uri = f"{index.as_uri()}?mode=ro"
    results = []
    with closing(sqlite3.connect(uri, uri=True)) as db, ZipFile(source) as archive:
        db.row_factory = sqlite3.Row
        members = len(archive.infolist())
        input_bytes = sum(info.file_size for info in archive.infolist())
        lines = db.execute("SELECT count(*) FROM lines").fetchone()[0]
        for kind, query, expected in QUERIES:
            for literal in ([False, True] if kind == "exact" else [False]):
                hits, _ = query_once(db, archive, query, literal)
                found = [(hit["path"], hit["line"]) for hit in hits]
                results.append(dict(kind=kind, query=query, literal=literal,
                                    targets=expected, found=found,
                                    targets_found=sum(target in found for target in expected)))

        # Same seeded mix of queries for the warm and newly opened handle runs.
        schedule = [query for _, query, _ in QUERIES] * 12
        random.Random(231).shuffle(schedule)
        warm_search, warm_verified = [], []
        for query in schedule:
            started = time.perf_counter_ns()
            _, search_ms = query_once(db, archive, query)
            warm_verified.append(milliseconds(started))
            warm_search.append(search_ms)

    reopened = []
    for query in schedule:
        started = time.perf_counter_ns()
        with closing(sqlite3.connect(uri, uri=True)) as db, ZipFile(source) as archive:
            db.row_factory = sqlite3.Row
            query_once(db, archive, query)
        reopened.append(milliseconds(started))
    return dict(members=members, indexed_lines=lines, input_bytes=input_bytes,
                zip_bytes=source.stat().st_size, zip_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                index_bytes=index.stat().st_size, build_ms=round(build_ms, 3),
                warm_search=distribution(warm_search), warm_verified=distribution(warm_verified),
                reopened_verified=distribution(reopened), queries=results)


if __name__ == "__main__":
    docs = documents()
    with tempfile.TemporaryDirectory() as tmp:
        project = measure(Path(tmp), docs, False)
        scaled = measure(Path(tmp), docs, True)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(dict(revision=REVISION, platform=platform.system(), arch=platform.machine(),
                          python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                          process_peak_mib=round(rss / (1024**2 if sys.platform == "darwin" else 1024), 2),
                          project=project, scaled=scaled), indent=2))
