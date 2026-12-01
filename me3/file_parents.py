"""Rank verified-source parents using their indexed lexical and vector children."""

import heapq
import itertools
import math
import operator
import struct

from me3 import file_embeddings
from me3.file_collection import MAX_HITS, query_branches

# Search a deeper list locally than the four parents supplied to the foreground.
CANDIDATE_DEPTH = 32
RRF_K = 60
TEXT_CHILDREN = 3
VECTOR = struct.Struct(f"<{file_embeddings.DIMENSIONS}f")


def _embedding_text(path, native, ocr):
    filename = path.encode()[-1024:].decode(errors="ignore")
    text = f"{filename}\n{native}\n{ocr}"
    return text.encode()[: file_embeddings.MAX_INPUT_BYTES].decode(errors="ignore")


def index_children(db):
    """Persist groups and vectors inside the caller's unpublished build."""
    db.execute(
        "CREATE TABLE retrieval_parents (first_child INTEGER PRIMARY KEY, "
        "last_child INTEGER NOT NULL, member INTEGER NOT NULL)"
    )
    db.execute(
        "CREATE TABLE retrieval_children (child INTEGER PRIMARY KEY, "
        "parent INTEGER NOT NULL, vector BLOB NOT NULL)"
    )
    db.execute("CREATE TABLE retrieval_model (model TEXT, dimensions INTEGER)")
    cursor = db.execute(
        "SELECT p.rowid,p.member,l.page,p.start,p.end,p.path,p.body,p.ocr "
        "FROM passages p LEFT JOIN locations l ON l.passage=p.rowid ORDER BY p.rowid"
    )
    first = previous_child = previous_end = previous_member = previous_page = None
    while rows := cursor.fetchmany(file_embeddings.BATCH_SIZE):
        texts = []
        children = []
        for child, member, page, start, end, path, native, ocr in rows:
            new_group = member != previous_member or page != previous_page
            if page is None and first is not None:
                new_group = (
                    new_group or child - first >= TEXT_CHILDREN or start != previous_end
                )
            if first is None or new_group:
                if first is not None:
                    db.execute(
                        "INSERT INTO retrieval_parents VALUES (?,?,?)",
                        (first, previous_child, previous_member),
                    )
                first = child
            children.append((child, first))
            texts.append(_embedding_text(path, native, ocr))
            previous_child, previous_member, previous_page, previous_end = (
                child,
                member,
                page,
                end,
            )
        vectors = file_embeddings.embed(texts)
        db.executemany(
            "INSERT INTO retrieval_children VALUES (?,?,?)",
            (
                (child, parent, VECTOR.pack(*vector))
                for (child, parent), vector in zip(children, vectors, strict=True)
            ),
        )
    if first is not None:
        db.execute(
            "INSERT INTO retrieval_parents VALUES (?,?,?)",
            (first, previous_child, previous_member),
        )
    db.execute(
        "INSERT INTO retrieval_model VALUES (?,?)",
        (file_embeddings.MODEL, file_embeddings.DIMENSIONS),
    )


def _check_index(db):
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='retrieval_model'"
    ).fetchone():
        raise ValueError("Rebuild this collection with hybrid indexing enabled")
    row = db.execute("SELECT model, dimensions FROM retrieval_model").fetchone()
    if not row or tuple(row) != (file_embeddings.MODEL, file_embeddings.DIMENSIONS):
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


def _dense_parents(db, queries, filename):
    # Children of a parent are consecutive. Keep its best similarity to each
    # branch, then discard it unless it belongs in that branch's bounded heap.
    sql = "SELECT c.parent,c.vector FROM retrieval_children c"
    args = ()
    if filename is not None:
        sql += (
            " JOIN retrieval_parents g ON c.parent=g.first_child"
            " JOIN members m ON g.member=m.id WHERE m.path=?"
        )
        args = (filename,)
    rows = db.execute(sql + " ORDER BY c.child", args)
    heaps = [[] for _ in queries]

    for parent, children in itertools.groupby(rows, key=operator.itemgetter(0)):
        best = [-math.inf] * len(queries)
        for _, blob in children:
            vector = VECTOR.unpack(blob)
            for i, query in enumerate(queries):
                best[i] = max(best[i], _dot(query, vector))
        for heap, score in zip(heaps, best, strict=True):
            entry = (score, -parent)
            if len(heap) < CANDIDATE_DEPTH:
                heapq.heappush(heap, entry)
            else:
                heapq.heappushpop(heap, entry)
    return [[-p for _, p in sorted(heap, reverse=True)] for heap in heaps]


def parents(collection, question, filename=None, *, lexical_only=False):
    """Return the first-child references for up to four distinct parent spans."""

    db = collection.db
    _check_index(db)
    branches = query_branches(question)
    ranked = [
        _lexical_parents(db, children)
        for children in collection.child_ranks(
            question, filename=filename, limit=CANDIDATE_DEPTH
        )
    ]
    if not lexical_only:
        queries = file_embeddings.embed(branches)
        dense = _dense_parents(db, queries, filename)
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
