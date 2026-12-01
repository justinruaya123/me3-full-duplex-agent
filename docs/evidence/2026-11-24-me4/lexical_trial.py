"""Offline ME4 experiment. Builds its own small ZIP from four repository docs."""

import hashlib
import json
import math
import re
import sqlite3
import tempfile
import time
import warnings
from contextlib import closing
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[3]
DOCUMENTS = (
    "docs/SETUP.md", "docs/BENCHMARK.md", "docs/MEMORY.md",
    "docs/DEPLOYMENT_2026-11-18.md",
)
# Expected originals fixed before ranking. Ordinals are zero-based, lines one-based.
CASES = (
    ("16 KiB", 0, "64 visible regular files"),
    ("--legacy", 1, "repeat the older profile"),
    ("/forget KEY", 2, "archived messages"),
    ("ME3_TTS_BACKEND=server", 3, "Both routes feed"),
    ("camellia", 4, "camellia"),
    ("amaryllis", 5, "amaryllis"),
)
PARAPHRASES = (
    ("How big can a saved note be?", 0, "64 visible regular files"),
    ("Can erasing a preference remove every rewording?", 2,
     "literal matching cannot find every paraphrase"),
)


def make_fixture(path):
    members = [(name, (ROOT / name).read_bytes()) for name in DOCUMENTS]
    members += [
        ("notes.txt", b"Specimen: camellia.\n"),
        ("notes.txt", b"Field note.\n" * 150 + b"Final specimen: amaryllis.\n"),
        ("unprocessed.png", b"fixture placeholder; never decoded"),
    ]
    with ZipFile(path, "w") as archive:
        for name, data in members:
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Duplicate name: 'notes.txt'")
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


def original_line(archive, hit):
    members = archive.infolist()
    if not 0 <= hit["member"] < len(members):
        raise ValueError("Citation member is outside the archive")
    info = members[hit["member"]]
    if info.filename != hit["path"]:
        raise ValueError("Citation path differs from the source member")
    data = archive.read(info)
    if hashlib.sha256(data).hexdigest() != hit["digest"]:
        raise ValueError(f"Member digest mismatch for {hit['path']}")
    lines = data.decode("utf-8").splitlines()
    if not 1 <= hit["line"] <= len(lines):
        raise ValueError("Citation line is outside the source member")
    return lines[hit["line"] - 1]


def build_index(archive, db):
    db.execute("CREATE TABLE members(id INTEGER PRIMARY KEY, path, digest, status)")
    db.execute("CREATE VIRTUAL TABLE lines USING fts5(body, member UNINDEXED,"
               " line UNINDEXED)")
    for ordinal, info in enumerate(archive.infolist()):
        if Path(info.filename).suffix not in {".md", ".txt"}:
            db.execute("INSERT INTO members VALUES (?, ?, NULL, 'unsupported')",
                       (ordinal, info.filename))
            continue
        data = archive.read(info)
        db.execute("INSERT INTO members VALUES (?, ?, ?, 'text_ready')",
                   (ordinal, info.filename, hashlib.sha256(data).hexdigest()))
        db.executemany("INSERT INTO lines VALUES (?, ?, ?)", (
            (body, ordinal, number)
            for number, body in enumerate(data.decode("utf-8").splitlines(), 1)
            if body.strip()
        ))
    db.commit()


def search(db, query, *, literal=False):
    # Fixed lexical baseline. Rank source lines using the words in the query.
    words = re.findall(r"\w+", query)
    if not words:
        return []
    expression = " OR ".join(f'"{word}"' for word in words)
    sql = (
        "SELECT lines.member, members.path, members.digest, lines.line, lines.body "
        "FROM lines JOIN members ON members.id = lines.member "
        "WHERE lines MATCH ?"
    )
    params = [expression]
    if literal:
        sql += " AND instr(lines.body, ?) > 0"
        params.append(query)
    return db.execute(sql + " ORDER BY rank, lines.rowid LIMIT 3", params).fetchall()


def evaluate(archive, db, cases, *, literal=False):
    results = []
    for query, member, anchor in cases:
        rank = None
        locators = []
        for position, hit in enumerate(search(db, query, literal=literal), 1):
            original = original_line(archive, hit)
            if original != hit["body"]:
                raise ValueError("Indexed excerpt differs from the original line")
            locators.append(f"{hit['path']}#{hit['member']}:L{hit['line']}")
            if hit["member"] == member and anchor in original and rank is None:
                rank = position
        results.append(dict(query=query, support_rank=rank, candidates=locators))
    return results


def main():
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "collection.zip"
        index = Path(folder) / "index.sqlite3"
        make_fixture(source)
        started = time.perf_counter()
        with ZipFile(source) as archive, closing(sqlite3.connect(index)) as db:
            build_index(archive, db)
        build_ms = (time.perf_counter() - started) * 1000

        # Both handles are new. Read-only SQLite prevents accidental reindexing.
        with closing(sqlite3.connect(f"{index.as_uri()}?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            with ZipFile(source) as archive:
                terms = evaluate(archive, db, CASES)
                paraphrases = evaluate(archive, db, PARAPHRASES)
                literal_terms = evaluate(archive, db, CASES, literal=True)
                original_bytes = sum(m.file_size for m in archive.infolist())
            coverage = dict(db.execute(
                "SELECT status, count(*) FROM members GROUP BY status"
            ))
            assert coverage == {"text_ready": 6, "unsupported": 1}
            assert all(row["support_rank"] == 1 for row in terms[-2:])
            absent_hits = len(search(db, "xyloturbine9000"))
            assert absent_hits == 0
            line_count = db.execute("SELECT count(*) FROM lines").fetchone()[0]
            timings = []
            for _ in range(20):
                for query, _, _ in CASES:
                    started = time.perf_counter()
                    search(db, query)
                    timings.append((time.perf_counter() - started) * 1000)
        timings.sort()
        print(json.dumps({
            "zip_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "input_bytes": original_bytes, "zip_bytes": source.stat().st_size,
            "coverage": coverage, "indexed_lines": line_count,
            "sqlite_bytes": index.stat().st_size, "build_ms": round(build_ms, 3),
            "keyword_queries": terms, "paraphrases": paraphrases,
            "literal_keyword_queries": literal_terms,
            "absent_term_hits": absent_hits, "warm_searches": len(timings),
            "warm_search_p50_ms": round(timings[math.ceil(.50 * len(timings)) - 1], 3),
            "warm_search_p95_ms": round(timings[math.ceil(.95 * len(timings)) - 1], 3),
        }, indent=2))


if __name__ == "__main__":
    main()
