"""Score scoped retrieval and original-source rechecks on the frozen replay."""
import argparse
from collections import Counter
from itertools import zip_longest
import json
from pathlib import Path
import sqlite3
import statistics
import sys
import tempfile
import time

from benchmarks.voice_rag.run import fixture
from integrations.me4.project_context import managed_evidence_requests
from integrations.me4.rag_retrieval import retrieve, verify_evidence
from me3.file_collection import build, open_collection
from me3.file_parents import DENSE_CACHE, candidate_children
from me3.local_file_embeddings import local_embedder


def evaluate(directory):
    model = local_embedder(directory)
    counts = Counter()
    verify_ms = []
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source, cache = root / "files", root / "cache"
        turns = fixture(source)
        build(source, cache, embedder=model, ocr=False)
        with open_collection(source, cache) as collection:
            for _, kind, question, gold in turns:
                if kind not in {"direct", "comparison", "table", "version"}:
                    continue
                plans = managed_evidence_requests(collection, question)
                rankings = [candidate_children(
                    collection, query, directory=scope, embedder=model,
                    single_query=True, vector_cache=DENSE_CACHE,
                ) for query, scope in plans]
                paths = dict.fromkeys(
                    collection.span_location(collection._ref(row[1]))[0][2]
                    for group in zip_longest(*rankings) for row in group if row
                )
                packet = retrieve(collection, plans, embedder=model)
                repeat = retrieve(collection, plans, embedder=model)
                start = time.perf_counter()
                verify_evidence(collection, packet.items, directories=[p[1] for p in plans])
                verify_ms.append(1000 * (time.perf_counter() - start))
                counts["turns"] += 1
                counts["identical_packet_content"] += packet == repeat
                counts["expected_sources"] += len(gold)
                for depth in (4, 10):
                    counts[f"candidate_recall_at_{depth}"] += len(set(list(paths)[:depth]) & gold.keys())
                served = {i["file"]: i["text"] for i in packet.items}
                counts["served_expected_sources"] += len(served.keys() & gold.keys())
                counts["served_expected_spans"] += sum(
                    path in served and span in served[path] for path, span in gold.items()
                )
    return {"suite": "scoped standalone holdout questions, synthetic source families",
            "sqlite": sqlite3.sqlite_version, "platform": sys.platform,
            **counts, "release_verify_median_ms": round(statistics.median(verify_ms), 3),
            "release_verify_max_ms": round(max(verify_ms), 3)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.model.resolve()), indent=2))
