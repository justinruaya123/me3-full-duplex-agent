"""Rank verified-source parents using their indexed lexical and vector children."""

import hashlib
import heapq
import itertools
import math
import operator
import struct
from threading import Lock

from me3 import file_chunks, file_embeddings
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


def _lexical_parents(db, children):
    if not children:
        return []
    fields = ",".join("?" for _ in children)
    mapping = dict(
        db.execute(
            f"SELECT child,parent FROM retrieval_children WHERE child IN ({fields})",
            children,
        )
    )
    return list(dict.fromkeys(mapping[child] for child in children))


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
    # Children of a parent are consecutive. Keep its best similarity to each
    # branch, then discard it unless it belongs in that branch's bounded heap.
    sql = "SELECT c.parent,c.vector FROM retrieval_children c"
    where, args = _path_filter(filename, directory)
    if where:
        sql += (
            " JOIN retrieval_parents g ON c.parent=g.first_child"
            " JOIN members m ON g.member=m.id" + where
        )
    vector_format = struct.Struct(f"<{dimensions}f")
    rows = db.execute(sql + " ORDER BY c.child", args)
    heaps = [[] for _ in queries]

    for parent, children in itertools.groupby(rows, key=operator.itemgetter(0)):
        best = [-math.inf] * len(queries)
        for _, blob in children:
            vector = vector_format.unpack(blob)
            for i, query in enumerate(queries):
                best[i] = max(best[i], _dot(query, vector))
        for heap, score in zip(heaps, best, strict=True):
            entry = (score, -parent)
            if len(heap) < CANDIDATE_DEPTH:
                heapq.heappush(heap, entry)
            else:
                heapq.heappushpop(heap, entry)
    return [[-p for _, p in sorted(heap, reverse=True)] for heap in heaps]


def _load_vectors(db, dimensions, np):
    count = db.execute("SELECT count(*) FROM retrieval_children").fetchone()[0]
    # The matrix and both per-parent arrays are allocated only after this check.
    if count * (dimensions * 8 + 16) > DENSE_CACHE_BYTES:
        return None
    matrix = np.empty((count, dimensions), dtype=np.float64)
    parents = np.empty(count, dtype=np.int64)
    starts = np.empty(count, dtype=np.int64)
    groups = 0
    previous = None
    for i, (parent, blob) in enumerate(db.execute(
        "SELECT c.parent,c.vector FROM retrieval_children c ORDER BY c.child"
    )):
        if len(blob) != dimensions * 4:
            return None  # Let the scoped streaming reader validate the requested rows.
        matrix[i] = np.frombuffer(blob, dtype="<f4")
        if parent != previous:
            parents[groups], starts[groups] = parent, i
            groups += 1
            previous = parent
    return matrix, parents[:groups], starts[:groups]


def _rank_cached(vectors, queries, allowed, np):
    matrix, parents, starts = vectors
    if not len(allowed):
        return [[] for _ in queries]
    scores = np.maximum.reduceat(matrix @ np.asarray(queries, dtype=np.float64).T, starts)
    result = []
    for query, column in zip(queries, scores.T, strict=True):
        scoped = column[allowed]
        if len(scoped) > CANDIDATE_DEPTH:
            split = len(scoped) - CANDIDATE_DEPTH
            cutoff = np.partition(scoped, split)[split]
            # Retain near ties at the cutoff for exact scoring and ID tie-breaking.
            margin = 8 * np.finfo(np.float64).eps * matrix.shape[1]
            candidates = allowed[scoped >= cutoff - margin]
        else:
            candidates = allowed

        def order(i):
            end = starts[i + 1] if i + 1 < len(starts) else len(matrix)
            exact = max(_dot(query, vector) for vector in matrix[starts[i]:end].tolist())
            return exact, -int(parents[i])

        best = heapq.nlargest(CANDIDATE_DEPTH, candidates, key=order)
        result.append([int(parents[i]) for i in best])
    return result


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
        key = (collection.target, collection.generation, embedder.MODEL, embedder.DIMENSIONS)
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


def parents(collection, question, filename=None, *, lexical_only=False,
            embedder=file_embeddings, directory=None, vector_cache=None):
    """Return the first-child references for up to four distinct parent spans."""

    db = collection.db
    _check_index(db, None if lexical_only else embedder)
    branches = query_branches(question)
    ranked = [
        _lexical_parents(db, children)
        for children in collection.child_ranks(
            question, filename=filename, limit=CANDIDATE_DEPTH, directory=directory,
        )
    ]
    if not lexical_only:
        queries = embedder.embed(branches)
        dense = (vector_cache.rank(collection, queries, filename, directory, embedder)
                 if vector_cache is not None else None)
        if dense is None:
            dense = _dense_parents(db, queries, filename, directory, embedder.DIMENSIONS)
        for i, (lex, vec) in enumerate(zip(ranked, dense, strict=True)):
            scores = {}
            for candidates in (lex, vec):
                for rank, parent in enumerate(candidates, 1):
                    scores[parent] = scores.get(parent, 0.0) + 1 / (RRF_K + rank)
            ranked[i] = sorted(scores, key=scores.get, reverse=True)
    # Yield one answer slot per subquestion before considering secondary hits.
    selected = dict.fromkeys(
        parent
        for rank in range(CANDIDATE_DEPTH)
        for branch in ranked
        for parent in branch[rank : rank + 1]
    )
    return [collection._ref(parent) for parent in list(selected)[:MAX_HITS]]
