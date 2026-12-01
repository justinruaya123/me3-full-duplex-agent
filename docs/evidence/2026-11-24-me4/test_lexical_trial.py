"""Behavior checks for the offline retrieval experiment on its supported inputs."""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from lexical_trial import build_index, make_fixture, original_line, search


class RetrievalChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        source = Path(folder.name) / "collection.zip"
        index = Path(folder.name) / "index.sqlite3"
        make_fixture(source)
        with ZipFile(source) as archive:
            writer = sqlite3.connect(index)
            try:
                build_index(archive, writer)
            finally:
                writer.close()
        self.db = sqlite3.connect(f"{index.as_uri()}?mode=ro", uri=True)
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        self.archive = ZipFile(source)
        self.addCleanup(self.archive.close)

    def test_read_only_restart_preserves_coverage(self):
        counts = dict(self.db.execute("SELECT status, count(*) FROM members GROUP BY status"))
        self.assertEqual(counts, {"text_ready": 6, "unsupported": 1})
        with self.assertRaises(sqlite3.OperationalError):
            self.db.execute("DELETE FROM lines")

    def test_duplicate_paths_and_late_line_resolve_to_their_originals(self):
        for query, ordinal, line in [("camellia", 4, 1), ("amaryllis", 5, 151)]:
            with self.subTest(query=query):
                hit, = search(self.db, query)
                self.assertEqual((hit["path"], hit["member"], hit["line"]),
                                 ("notes.txt", ordinal, line))
                self.assertEqual(original_line(self.archive, hit), hit["body"])

    def test_wrong_path_or_source_version_is_rejected(self):
        hit = dict(search(self.db, "camellia")[0])
        for change in ({"path": "other.md"}, {"digest": "0" * 64}, {"member": 5}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                original_line(self.archive, hit | change)

    def test_out_of_range_member_and_line_are_rejected(self):
        hit = dict(search(self.db, "amaryllis")[0])
        for change in ({"line": 0}, {"line": -1}, {"line": 152},
                       {"member": -2}, {"member": 7}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                original_line(self.archive, hit | change)

    def test_literal_filter_preserves_punctuation_and_case(self):
        for query in ("ME3_TTS_BACKEND=server", "/forget KEY"):
            hits = search(self.db, query, literal=True)
            self.assertTrue(hits)
            self.assertTrue(all(query in hit["body"] for hit in hits))
        self.assertFalse(search(self.db, "ME3/TTS/BACKEND=server", literal=True))
        self.assertFalse(search(self.db, "AMARYLLIS", literal=True))

    def test_search_is_bounded_and_treats_operators_as_data(self):
        self.assertEqual(len(search(self.db, 'voice OR "job"')), 3)
        for query in ("", " ?!", "xyloturbine9000"):
            self.assertFalse(search(self.db, query))

    def test_unsupported_bytes_are_excluded_from_search(self):
        self.assertFalse(search(self.db, "placeholder; never decoded", literal=True))
