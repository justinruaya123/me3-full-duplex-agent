"""Offline ViDoRe replay against supplied, versioned per-page Markdown.

Run once for computer-science (215 historical English queries) and once for
hr (318). Supply a page map as JSONL {page_id,path[,sha256]}, queries as JSONL
{query_id,query[,language]} or BEIR {_id,text}, and qrels as BEIR TSV, TREC
four-column text, or JSONL {query_id,page_id,relevance}. Paths in the map are
relative to --pages. Unlisted files and all query/answer material are excluded.

python -m benchmarks.voice_rag.vidore --dataset hr --revision PACK_REVISION \
    --pages /pack/markdown --page-map /pack/page-map.jsonl \
    --queries /pack/queries.jsonl --qrels /pack/qrels.tsv \
    --model /local/pinned-minilm --output /private/results/hr.json
"""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import statistics
import tempfile
import time

from integrations.me4.rag_retrieval import retrieve
from me3.file_collection import build, open_collection
from me3.file_parents import DENSE_CACHE, candidate_children, encoder_fingerprint
from me3.file_sources import MAX_ENTRIES, TOTAL_BYTES, Source, selected_path
from me3.local_file_embeddings import local_embedder

HISTORICAL = {"computer-science": 215, "hr": 318}


def _identifier(record, names):
    for name in names:
        value = record.get(name)
        if type(value) in (str, int) and str(value).strip():
            return str(value)
    raise ValueError("Missing record identifier")


def _jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def _metadata_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _stage_pages(source, page_map, stage):
    mapping, identities, digests = {}, set(), []
    with ExitStack() as stack:
        reader = Source(selected_path(source), stack)
        if reader.directory is None:
            raise ValueError("Select a local unpacked Markdown pages directory")
        for row in _jsonl(page_map):
            page = _identifier(row, ("page_id", "corpus_id", "_id"))
            path = row["path"]
            if (Path(path).suffix.lower() not in {".md", ".markdown"}
                    or path in mapping or page in identities or len(mapping) >= MAX_ENTRIES):
                raise ValueError("Invalid, oversized or duplicate page mapping")
            data, digest = reader.read_with_digest(path, -1)
            if reader.input_bytes > TOTAL_BYTES:
                raise ValueError("Supplied page corpus exceeds the decoded-input budget")
            if "sha256" in row and digest != row["sha256"]:
                raise ValueError("Page digest differs from supplied manifest")
            dest = stage / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as file:
                file.write(data)
            identities.add(page)
            mapping[path] = page
            digests.append((page, path, digest))
    if not mapping:
        raise ValueError("Empty page map")
    canonical = json.dumps(sorted(digests), ensure_ascii=False).encode()
    return mapping, hashlib.sha256(canonical).hexdigest()


def _questions(path):
    queries = {}
    for row in _jsonl(path):
        if str(row.get("language", row.get("lang", "en"))).lower() not in {"en", "english"}:
            continue
        qid = _identifier(row, ("query_id", "question_id", "_id", "id"))
        question = next((row[k] for k in ("query", "text", "question") if k in row), None)
        if not isinstance(question, str) or not question.strip() or qid in queries:
            raise ValueError("Invalid or duplicate English question")
        queries[qid] = question
    if not queries:
        raise ValueError("No English questions")
    return queries


def _judgments(path):
    if path.suffix.lower() in {".jsonl", ".ndjson"}:
        for row in _jsonl(path):
            yield (_identifier(row, ("query_id", "question_id", "query-id")),
                   _identifier(row, ("page_id", "corpus_id", "corpus-id")),
                   row["relevance"] if "relevance" in row else row["score"])
        return
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            fields = line.split()
            if not fields or fields[0] in {"query-id", "query_id"}:
                continue
            if len(fields) == 4:
                qid, _, page, grade = fields
            elif len(fields) == 3:
                qid, page, grade = fields
            else:
                raise ValueError("Invalid BEIR/TREC relevance record")
            yield qid, page, grade


def _scores(ranking, gold, depth):
    def dcg(grades):
        return sum((2 ** grade - 1) / math.log2(i + 2) for i, grade in enumerate(grades))
    ranking = ranking[:depth]
    positive = {p for p, grade in gold.items() if grade > 0}
    if not positive:
        raise ValueError("English query lacks positive judgments")
    ideal = dcg(sorted(gold.values(), reverse=True)[:depth])
    return (len(set(ranking) & positive) / len(positive),
            dcg([gold.get(p, 0) for p in ranking]) / ideal)


def evaluate(pages, page_map, queries, qrels, *, model, dataset, revision):
    if not dataset.strip() or not revision.strip():
        raise ValueError("Supply the dataset name and exact pack revision")
    questions = _questions(queries)
    errors = Counter()
    scores = {"candidate": Counter(), "served": Counter()}
    elapsed = []
    with tempfile.TemporaryDirectory(prefix="me4-vidore-") as tmp:
        root = Path(tmp)
        stage = root / "pages"
        mapping, corpus_hash = _stage_pages(pages, page_map, stage)
        ids = set(mapping.values())
        gold = defaultdict(dict)
        for qid, page, value in _judgments(qrels):
            if qid not in questions:
                continue
            if page not in ids:
                raise ValueError("Relevance judgment references unknown page")
            grade = int(value)
            if not 0 <= grade <= 16 or page in gold[qid]:
                raise ValueError("Invalid or duplicate relevance grade")
            gold[qid][page] = grade
        if any(not any(gold[qid].values()) for qid in questions):
            raise ValueError("English query lacks positive judgments")
        status = build(stage, root / "index", ocr=False, embedder=model)
        with open_collection(stage, root / "index") as c:
            for qid, query in questions.items():
                started = time.monotonic_ns()
                try:
                    candidates = candidate_children(c, query, embedder=model, vector_cache=DENSE_CACHE)
                    refs = {}
                    for _, child, _, _ in candidates:
                        ref = c._ref(child)
                        path = c.span_location(ref)[0][2]
                        refs.setdefault(mapping[path], ref)
                        if len(refs) == 10:
                            break
                    selected = list(refs.values())
                    for i in range(0, len(selected), 4):
                        c.read_many(selected[i:i + 4])
                    ranked = list(refs)
                    packet = retrieve(c, [(query, None)], embedder=model)
                    served = list(dict.fromkeys(mapping[i["file"]] for i in packet.items))
                except (ValueError, OSError, sqlite3.Error, RuntimeError) as exc:
                    errors[type(exc).__name__] += 1
                    ranked, served = [], []
                elapsed.append((time.monotonic_ns() - started) / 1e6)
                for label, results, depths in (("candidate", ranked, (4, 10)),
                                               ("served", served, (4,))):
                    for depth in depths:
                        recall, ndcg = _scores(results, gold[qid], depth)
                        scores[label][f"recall_at_{depth}"] += recall
                        scores[label][f"ndcg_at_{depth}"] += ndcg
    n = len(questions)
    return {
        "dataset": dataset, "dataset_revision": revision, "english_queries": n,
        "matched_historical_query_count": HISTORICAL.get(dataset) == n,
        "page_corpus_sha256": corpus_hash, "page_map_sha256": _metadata_digest(page_map),
        "queries_sha256": _metadata_digest(queries), "qrels_sha256": _metadata_digest(qrels),
        "model": model.MODEL, "encoder_fingerprint": encoder_fingerprint(model),
        "sqlite": sqlite3.sqlite_version, "mapped_pages": len(mapping),
        "indexed_pages": status["ready"], "skipped_pages": status["skipped"],
        "errors": sum(errors.values()), "error_classes": dict(errors),
        "median_combined_candidate_and_packing_ms": round(statistics.median(elapsed), 3),
        "score_definition": "macro-average per English query, binary recall and exponential graded nDCG, 0-1; errors score zero",
        **{s: {metric: value/n for metric, value in values.items()} for s, values in scores.items()},
    }


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("pages", "page-map", "queries", "qrels", "model", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--dataset", required=True, choices=list(HISTORICAL))
    p.add_argument("--revision", required=True)
    args = p.parse_args()
    result = evaluate(args.pages, args.page_map, args.queries, args.qrels,
                      model=local_embedder(args.model.resolve()),
                      dataset=args.dataset, revision=args.revision)
    with args.output.open("x", encoding="utf-8") as report:
        json.dump(result, report, indent=2)
        report.write("\n")


if __name__ == "__main__":
    main()
