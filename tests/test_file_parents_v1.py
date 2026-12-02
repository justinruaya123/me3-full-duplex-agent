import importlib.util
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from me3 import file_parents
from me3.file_collection import build, open_collection


def fixture_vectors(texts):
    """Orthogonal fixture embeddings for the two question topics."""
    vectors = []
    for text in texts:
        axis = 0 if "freight" in text or "parcel" in text else 1
        values = [0.0] * 512
        values[axis] = 1.0
        vectors.append(values)
    return vectors


class FileParentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE passages(body, path, member, start, end, first, last, ocr);
            CREATE TABLE locations(passage INTEGER PRIMARY KEY, member, page);
            CREATE TABLE members(id INTEGER PRIMARY KEY, path);
            INSERT INTO members VALUES(1,'notes.txt'),(2,'diagram.pdf'),(3,'loose.md');
        """)
        self.collection = SimpleNamespace(db=self.db, _ref=lambda ident: f"gen.{ident}")
        self.embed = self.enterContext(
            patch("me3.file_embeddings.embed", side_effect=fixture_vectors)
        )

    def child(self, name, member, start, end, text="", ocr="", page=None):
        rowid = self.db.execute(
            "INSERT INTO passages VALUES (?,?,?,?,?,1,1,?)",
            (text, name, member, start, end, ocr),
        ).lastrowid
        if page is not None:
            self.db.execute(
                "INSERT INTO locations VALUES(?,?,?)", (rowid, member, page)
            )

    def test_text_ranges_pages_and_embedding_inputs(self):
        for n in range(4):
            self.child("notes.txt", 1, n, n + 1, text="x")
        self.child("notes.txt", 1, 8, 10, text="restarted")
        self.child("diagram.pdf", 2, 0, 1, text="Z", ocr="caption and OCR", page=1)
        self.child("diagram.pdf", 2, 1, 2, text="Q", page=1)
        self.child("diagram.pdf", 2, 0, 1, text="W", page=2)
        self.child("loose.md", 3, 0, 1, text="k")
        file_parents.index_children(self.db)
        for first, last in [(1, 3), (4, 4), (5, 5), (6, 7), (8, 8), (9, 9)]:
            self.assertEqual(file_parents.parent_range(self.db, first), (first, last))
        with self.assertRaises(ValueError):
            file_parents.parent_range(self.db, 7)
        texts = self.embed.call_args_list[0].args[0]
        self.assertTrue(
            any(
                "diagram.pdf" in x and "caption and OCR" in x and "Z" in x
                for x in texts
            )
        )

    def test_fusion_and_query_parts_have_distinct_parents(self):
        self.child("notes.txt", 1, 0, 1, text="parcel")
        self.child("notes.txt", 1, 1, 2, text="parcel")
        self.child("diagram.pdf", 2, 0, 1, text="invoice", page=1)
        self.child("loose.md", 3, 0, 1, text="invoice")
        file_parents.index_children(self.db)
        self.collection.child_ranks = lambda q, **kw: [[1, 2], [3, 4]]
        q = "freight cost and invoice total"
        self.assertEqual(
            file_parents.parents(self.collection, q)[:2], ["gen.1", "gen.3"]
        )
        self.embed.reset_mock()
        self.assertEqual(
            file_parents.parents(self.collection, q, lexical_only=True),
            ["gen.1", "gen.3", "gen.4"],
        )
        self.embed.assert_not_called()

    def test_dense_branch_recovers_no_word_match_and_respects_file_filter(self):
        self.child("notes.txt", 1, 0, 1, text="general")
        self.child("diagram.pdf", 2, 0, 1, text="parcel", page=1)
        file_parents.index_children(self.db)
        self.collection.child_ranks = lambda q, **kw: [[]]
        self.assertEqual(
            file_parents.parents(self.collection, "freight")[:1], ["gen.2"]
        )
        self.assertEqual(
            file_parents.parents(self.collection, "freight", "notes.txt"), ["gen.1"]
        )
        self.assertEqual(
            file_parents.parents(self.collection, "freight", "absent.txt"), []
        )

    def test_legacy_index_requires_explicit_rebuild(self):
        with self.assertRaisesRegex(ValueError, "hybrid"):
            file_parents.parents(self.collection, "parcel")
        self.embed.assert_not_called()

    def test_index_batch_failure_prevents_querying_incomplete_vectors(self):
        for n in range(40):
            self.child("notes.txt", 1, n, n + 1, text="paragraph")
        self.embed.side_effect = [
            fixture_vectors(["paragraph"] * 32),
            ValueError("embedding service unavailable"),
        ]
        with self.assertRaisesRegex(ValueError, "service unavailable"):
            file_parents.index_children(self.db)
        with self.assertRaisesRegex(ValueError, "rebuild"):
            file_parents.parents(self.collection, "question")


class FixtureEmbedder:
    MODEL = "cache-test-unit-vectors"
    DIMENSIONS = 512
    BATCH_SIZE = 32
    embed = staticmethod(fixture_vectors)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "optional NumPy is not installed")
class FileVectorCacheTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.source = root / "files"
        self.cache = root / "index"
        for folder in ("course", "course-notes"):
            directory = self.source / folder
            directory.mkdir(parents=True)
            (directory / "notes.md").write_text("Parcel and invoice notes.")
        build(self.source, self.cache, embedder=FixtureEmbedder, ocr=False)

    def test_warm_scoped_queries_do_not_read_vector_blobs(self):
        question = "freight cost and invoice total"
        with open_collection(self.source, self.cache) as index:
            index.parent_hits(question, embedder=FixtureEmbedder)
        statements = []
        with open_collection(self.source, self.cache) as index:
            index.db.set_trace_callback(statements.append)
            hits = index.parent_hits(question, embedder=FixtureEmbedder, directory="course")
        self.assertEqual([hit["path"] for hit in hits], ["course/notes.md"])
        self.assertFalse(any("c.vector" in sql for sql in statements), statements)

    def test_new_generation_reloads_vector_rows(self):
        with open_collection(self.source, self.cache) as index:
            before = index.parent_hits("freight", embedder=FixtureEmbedder)
        (self.source / "additional.md").write_text("Parcel tracking records.")
        build(self.source, self.cache, embedder=FixtureEmbedder, ocr=False)
        with open_collection(self.source, self.cache) as index:
            after = index.parent_hits("freight", embedder=FixtureEmbedder)
        self.assertNotEqual(before[0]["id"], after[0]["id"])
        self.assertIn("additional.md", [hit["path"] for hit in after])

    def test_large_index_keeps_using_the_streaming_scorer(self):
        with (
            patch.object(file_parents, "DENSE_CACHE_BYTES", 1),
            patch.object(file_parents, "_dense_parents", wraps=file_parents._dense_parents) as scan,
            open_collection(self.source, self.cache) as index,
        ):
            hits = index.parent_hits("freight", embedder=FixtureEmbedder)
            self.assertEqual(len(hits), 2)
            scan.assert_called_once()
