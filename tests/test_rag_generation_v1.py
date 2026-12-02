"""Fault a real SQLite build and race immutable generation readers."""
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from integrations.me4.rag_retrieval import retrieve, verify_evidence
from me3.file_collection import build, open_collection


class PublicationTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source, self.cache = root / 'data', root / 'index'
        self.source.mkdir()
        self.file = self.source / 'notes.md'
        self.file.write_text('Alpha pressure must not exceed 3 kPa.')
        self.first = build(self.source, self.cache, ocr=False)['generation']

    def test_generation_swap_mid_rank_is_fenced(self):
        def refresh():
            if not getattr(refresh, 'done', False):
                refresh.done = True
                build(self.source, self.cache, ocr=False)
        with open_collection(self.source, self.cache) as c:
            with self.assertRaisesRegex(ValueError, 'generation'):
                retrieve(c, [('pressure', None)], check=refresh)

    def test_deleted_or_edited_source_cannot_release(self):
        with open_collection(self.source, self.cache) as c:
            packet = retrieve(c, [('pressure', None)])
            self.file.write_text('Pressure can exceed 3 kPa.')
            with self.assertRaisesRegex(ValueError, 'changed'):
                verify_evidence(c, packet.items)
            self.file.unlink()
            with self.assertRaises((OSError, ValueError)):
                verify_evidence(c, packet.items)

    def test_full_sqlite_build_keeps_previous_generation(self):
        connect = sqlite3.connect
        def limited(path, *args, **kwargs):
            db = connect(path, *args, **kwargs)
            if not kwargs.get('uri'):
                db.execute('PRAGMA max_page_count=3')
            return db
        with patch('me3.file_collection.sqlite3.connect', side_effect=limited):
            with self.assertRaises(sqlite3.OperationalError) as failure:
                build(self.source, self.cache, ocr=False)
        self.assertEqual(failure.exception.sqlite_errorcode, sqlite3.SQLITE_FULL)
        with open_collection(self.source, self.cache) as c:
            self.assertEqual(c.generation, self.first)
            self.assertTrue(c.search('pressure'))

    def test_exit_before_publish_cleans_only_its_orphans_on_next_build(self):
        other = self.cache / 'other-index.build-pending'
        other.write_bytes(b'unrelated')
        program = """
import os, sys
from pathlib import Path
from me3.file_collection import build
def crash():
    os._exit(32)
build(Path(sys.argv[1]), Path(sys.argv[2]), ocr=False, unchanged=crash)
"""
        child = subprocess.run([sys.executable, '-c', program, str(self.source), str(self.cache)],
                               timeout=10, check=False)
        self.assertEqual(child.returncode, 32)
        with open_collection(self.source, self.cache) as c:
            self.assertEqual(c.generation, self.first)
            self.assertEqual(c.db.execute('PRAGMA journal_mode').fetchone()[0], 'delete')
        build(self.source, self.cache, ocr=False)
        self.assertTrue(other.exists())
        known = {p for p in self.cache.iterdir() if p.suffix in {'.lock', '.sqlite3'}}
        self.assertEqual(set(self.cache.iterdir()), known | {other})

    def test_refuse_replacing_a_target_with_an_external_wal_writer(self):
        with open_collection(self.source, self.cache) as c:
            target = c.target
        db = sqlite3.connect(target)
        try:
            self.assertEqual(db.execute('PRAGMA journal_mode=WAL').fetchone()[0], 'wal')
            db.execute('BEGIN IMMEDIATE')
            with self.assertRaisesRegex(ValueError, 'journal'):
                build(self.source, self.cache, ocr=False)
            self.assertEqual(db.execute('SELECT id FROM generation').fetchone()[0], self.first)
        finally:
            db.close()

    def test_reopen_legacy_text_without_page_or_ocr_columns(self):
        with open_collection(self.source, self.cache) as c:
            target = c.target
        db = sqlite3.connect(target)
        try:
            db.executescript("""
                DROP TABLE locations;
                DROP TABLE span_origins;
                ALTER TABLE passages RENAME TO migrated;
                CREATE VIRTUAL TABLE passages USING fts5(body, path, member UNINDEXED,
                    start UNINDEXED, end UNINDEXED, first UNINDEXED, last UNINDEXED);
                INSERT INTO passages SELECT body,path,member,start,end,first,last FROM migrated;
                DROP TABLE migrated;
            """)
        finally:
            db.close()
        with open_collection(self.source, self.cache) as c:
            p = retrieve(c, [('pressure', None)])
            self.assertEqual(len(p.items), 1)
            verify_evidence(c, p.items)
