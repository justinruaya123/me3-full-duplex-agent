"""Rank verified-source parents using their indexed lexical and vector children."""

import hashlib
import heapq
import itertools
import math
import operator
import struct
import time
from threading import Lock

from me3 import file_chunks, file_embeddings
from me3.rag_control import checkpoint
from me3.file_collection import MAX_HITS, query_branches

# Search a deeper list locally than the four parents supplied to the foreground.
CANDIDATE_DEPTH = 32
RRF_K = 60
TEXT_CHILDREN = 3
DENSE_CACHE_BYTES = 32 * 1024 * 1024


def encoder_fingerprint(embedder):
    fields = (file_chunks.SCHEMA, embedder.MODEL, str(embedder.DIMENSIONS),
              getattr(embedder, "fingerprint", "provider-pinned-by-name"))
    return hashlib.sha256("\0".join(fields).encode()).hexdigest()


def _embedding_text(path, native, ocr, embedder):
    if hasattr(embedder, "token_offsets"):
        text = file_chunks.title_prefix(path, embedder) + native
        if embedder.token_count(text) > embedder.max_tokens:
            raise ValueError("Embedding child exceeds the tokenizer limit")
        return text
    filename = path.encode()[-1024:].decode(errors="ignore")
    text = f"{filename}\n{native}\n{ocr}"
    return text.encode()[: file_embeddings.MAX_INPUT_BYTES].decode(errors="ignore")


def index_children(db, *, embedder=file_embeddings, prior=None):
    """Persist groups and vectors inside the caller's unpublished build."""
    vector_format = struct.Struct(f"<{embedder.DIMENSIONS}f")
    if prior is not None:
        try:
            _check_index(prior, embedder)
            if "input_digest" not in {r[1] for r in prior.execute("PRAGMA table_info(retrieval_children)")}:
                prior = None
        except ValueError:
            prior = None
    db.execute(
        "CREATE TABLE retrieval_parents (first_child INTEGER PRIMARY KEY, "
        "last_child INTEGER NOT NULL, member INTEGER NOT NULL)"
    )
    db.execute(
        "CREATE TABLE retrieval_children (child INTEGER PRIMARY KEY, "
        "parent INTEGER NOT NULL, vector BLOB NOT NULL, input_digest TEXT NOT NULL)"
    )
    db.execute("CREATE INDEX retrieval_input_digest ON retrieval_children(input_digest)")
    db.execute("CREATE TABLE retrieval_model (model TEXT, dimensions INTEGER, fingerprint TEXT)")
    has_origins = db.execute(
        "SELECT 1 FROM sqlite_master WHERE name='span_origins'"
    ).fetchone()
    origin = "o.provenance" if has_origins else "'native'"
    join = " LEFT JOIN span_origins o ON o.passage=p.rowid" if has_origins else ""
    cursor = db.execute(
        f"SELECT {origin},p.rowid,p.member,l.page,p.start,p.end,p.path,p.body,p.ocr "
        "FROM passages p LEFT JOIN locations l ON l.passage=p.rowid" + join + " ORDER BY p.rowid"
    )
    first = previous_child = previous_end = previous_member = previous_page = None
    prior_origin = None
    while rows := cursor.fetchmany(embedder.BATCH_SIZE):
        checkpoint()
        texts = []
        children = []
        for origin, child, member, page, start, end, path, native, ocr in rows:
            new_group = member != previous_member or page != previous_page or origin != prior_origin
            prior_origin = origin
            if page is None and first is not None:
                new_group = (
                    new_group or child - first >= TEXT_CHILDREN or start > previous_end
                )
            if first is None or new_group:
                if first is not None:
                    db.execute(
                        "INSERT INTO retrieval_parents VALUES (?,?,?)",
                        (first, previous_child, previous_member),
                    )
                first = child
            children.append((child, first))
            texts.append(_embedding_text(path, native, ocr, embedder))
            previous_child, previous_member, previous_page, previous_end = (
                child,
                member,
                page,
                end,
            )
        digests = [hashlib.sha256(text.encode()).hexdigest() for text in texts]
        inputs = dict(zip(digests, texts, strict=True))
        vectors = {}
        if prior is not None:
            fields = ",".join("?" for _ in inputs)
            vectors.update(prior.execute(
                f"SELECT input_digest,vector FROM retrieval_children WHERE input_digest IN ({fields})",
                tuple(inputs),
            ))
        missing = [digest for digest in digests if digest not in vectors]
        if missing:
            generated = embedder.embed([inputs[digest] for digest in missing])
            vectors.update((digest, vector_format.pack(*vector))
                           for digest, vector in zip(missing, generated, strict=True))
        db.executemany(
            "INSERT INTO retrieval_children VALUES (?,?,?,?)",
            (
                (child, parent, vectors[digest], digest)
                for (child, parent), digest in zip(children, digests, strict=True)
            ),
        )
    if first is not None:
        db.execute(
            "INSERT INTO retrieval_parents VALUES (?,?,?)",
            (first, previous_child, previous_member),
        )
    db.execute(
        "INSERT INTO retrieval_model VALUES (?,?,?)",
        (embedder.MODEL, embedder.DIMENSIONS, encoder_fingerprint(embedder)),
    )


def _check_index(db, embedder=None):
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='retrieval_model'"
    ).fetchone():
        raise ValueError("Rebuild this collection with hybrid indexing enabled")
    row = db.execute("SELECT * FROM retrieval_model").fetchone()
    if not row or (embedder is not None and tuple(row) != (embedder.MODEL, embedder.DIMENSIONS, encoder_fingerprint(embedder))):
        raise ValueError("Embedding model changed; rebuild the hybrid index")


def parent_range(db, first_child):
    """Resolve only a canonical parent start within this index generation."""
    _check_index(db)
    row = db.execute(
        "SELECT first_child,last_child FROM retrieval_parents WHERE first_child=?",
        (first_child,),
    ).fetchone()
    if not row:
        raise ValueError("Unknown parent evidence reference")
    return tuple(row)


def _dot(left, right):
    if hasattr(math, "sumprod"):
        return math.sumprod(left, right)
    return sum(map(operator.mul, left, right))


def _path_filter(filename, directory):
    clauses = []
    args = []
    if filename is not None:
        clauses.append("m.path=?")
        args.append(filename)
    if directory is not None:
        prefix = directory + "/"
        clauses.append("substr(m.path,1,?)=?")
        args.extend((len(prefix), prefix))
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), args


def _dense_parents(db, queries, filename, directory, dimensions):
    # Stream only eligible children and retain a bounded heap per subquery.
    sql = "SELECT c.child,c.vector FROM retrieval_children c"
    where, args = _path_filter(filename, directory)
    if where:
        sql += (" JOIN retrieval_parents g ON c.parent=g.first_child"
                " JOIN members m ON g.member=m.id" + where)
    vector_format = struct.Struct(f"<{dimensions}f")
    heaps = [[] for _ in queries]
    rows = db.execute(sql + " ORDER BY c.child", args)
    while batch := rows.fetchmany(64):
        checkpoint()
        for child, blob in batch:
            vector = vector_format.unpack(blob)
            for query, heap in zip(queries, heaps, strict=True):
                entry = (_dot(query, vector), -child)
                if len(heap) < CANDIDATE_DEPTH:
                    heapq.heappush(heap, entry)
                else:
                    heapq.heappushpop(heap, entry)
    return [[-child for _, child in sorted(heap, reverse=True)] for heap in heaps]


def _load_vectors(db, dimensions, np):
    count = db.execute("SELECT count(*) FROM retrieval_children").fetchone()[0]
    if count * (dimensions * 8 + 16) > DENSE_CACHE_BYTES:
        return None
    matrix = np.empty((count, dimensions), dtype=np.float64)
    ids = np.empty(count, dtype=np.int64)
    parents = np.empty(count, dtype=np.int64)
    for i, (child, parent, blob) in enumerate(db.execute(
        "SELECT c.child,c.parent,c.vector FROM retrieval_children c ORDER BY c.child"
    )):
        if i % 64 == 0:
            checkpoint()
        if len(blob) != dimensions * 4:
            return None
        matrix[i] = np.frombuffer(blob, dtype="<f4")
        ids[i], parents[i] = child, parent
    return matrix, parents, ids


def _rank_cached(vectors, queries, allowed, np):
    matrix, _, ids = vectors
    if not len(allowed):
        return [[] for _ in queries]
    # Scope filtering happens before dot products. Slice in bounded blocks
    # so a sparse scope never allocates a second complete vector matrix.
    heaps = [[] for _ in queries]
    query_matrix = np.asarray(queries, dtype=np.float64).T
    for start in range(0, len(allowed), 64):
        checkpoint()
        block = allowed[start:start + 64]
        scores = matrix[block] @ query_matrix
        for column, heap in zip(scores.T, heaps, strict=True):
            for index, score in zip(block, column, strict=True):
                item = (float(score), -int(ids[index]))
                if len(heap) < CANDIDATE_DEPTH:
                    heapq.heappush(heap, item)
                else:
                    heapq.heappushpop(heap, item)
    return [[-child for _, child in sorted(heap, reverse=True)] for heap in heaps]


class _VectorCache:
    def __init__(self):
        self.lock = Lock()
        self.key = None
        self.vectors = None

    def rank(self, collection, queries, filename, directory, embedder):
        try:
            import numpy as np
        except ImportError:
            return None
        key = (collection.target, collection.generation, encoder_fingerprint(embedder))
        with self.lock:
            if key != self.key:
                self.key = self.vectors = None
                collection.current()
                self.vectors = _load_vectors(collection.db, embedder.DIMENSIONS, np)
                self.key = key
            if self.vectors is None:
                return None
            _, parents, _ = self.vectors
            where, args = _path_filter(filename, directory)
            if where:
                eligible = [row[0] for row in collection.db.execute(
                    "SELECT g.first_child FROM retrieval_parents g "
                    "JOIN members m ON g.member=m.id" + where, args,
                )]
                allowed = np.flatnonzero(np.isin(parents, eligible))
            else:
                allowed = np.arange(len(parents))
            return _rank_cached(self.vectors, queries, allowed, np)


DENSE_CACHE = _VectorCache()


def candidate_children(collection, question, filename=None, *, lexical_only=False,
                       embedder=file_embeddings, directory=None, vector_cache=None,
                       single_query=False, stage_ns=None):
    """Return parent and matched child IDs with their per-branch ranks."""
    db = collection.db
    _check_index(db, None if lexical_only else embedder)
    branches = [question] if single_query else query_branches(question)
    if single_query:
        lexical = [[row[0] for row in collection._ranked_rows(
            question, question, filename, False, CANDIDATE_DEPTH, directory=directory,
        )]]
    else:
        lexical = collection.child_ranks(
            question, filename=filename, limit=CANDIDATE_DEPTH, directory=directory,
        )
    dense = [[] for _ in lexical]
    if not lexical_only:
        started = time.monotonic_ns() if stage_ns is not None else None
        queries = embedder.embed(branches)
        if started is not None:
            elapsed = time.monotonic_ns() - started
            stage_ns["query_embedding"] = stage_ns.get("query_embedding", 0) + elapsed
        dense = (vector_cache.rank(collection, queries, filename, directory, embedder)
                 if vector_cache is not None else None)
        if dense is None:
            dense = _dense_parents(db, queries, filename, directory, embedder.DIMENSIONS)
    rankings = []
    for lex, vec in zip(lexical, dense, strict=True):
        checkpoint()
        lex_ranks = {child: i for i, child in enumerate(lex, 1)}
        vec_ranks = {child: i for i, child in enumerate(vec, 1)}
        ids = list(lex_ranks.keys() | vec_ranks.keys())
        if not ids:
            rankings.append([])
            continue
        fields = ",".join("?" for _ in ids)
        parents = dict(db.execute(
            f"SELECT child,parent FROM retrieval_children WHERE child IN ({fields})", ids
        ))
        scores = {}
        children = {}
        for ranks in (lex_ranks, vec_ranks):
            seen = set()
            for child, rank in ranks.items():
                parent = parents[child]
                if parent not in seen:
                    scores[parent] = scores.get(parent, 0) + 1 / (RRF_K + rank)
                    seen.add(parent)
        for child in ids:
            parent = parents[child]
            score = sum(1 / (RRF_K + ranks[child]) for ranks in (lex_ranks, vec_ranks)
                        if child in ranks)
            choice = (score, -lex_ranks.get(child, 1000), -child)
            if parent not in children or choice > children[parent]:
                children[parent] = choice
        ordered = sorted(scores, key=lambda p: (-scores[p], p))
        rankings.append([(p, -children[p][2], lex_ranks.get(-children[p][2]),
                          vec_ranks.get(-children[p][2])) for p in ordered])
    result = {}
    for row in itertools.zip_longest(*rankings):
        for item in row:
            if item is not None:
                result.setdefault(item[0], item)
    return list(result.values())[:64]


def parents(collection, question, filename=None, **options):
    ranked = candidate_children(collection, question, filename, **options)
    return [collection._ref(parent) for parent, _, _, _ in ranked[:MAX_HITS]]
