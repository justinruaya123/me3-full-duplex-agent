import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from me3.file_collection import build, open_collection
from me3.lecture_view import branch


class FileViewTests(unittest.TestCase):
    def test_files_worker_reads_the_latest_generation_and_rejects_stale_previews(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "lectures"
            source.mkdir()
            note = source / "notes.md"
            note.write_text("First lecture.")
            cache = Path(temp) / "index"
            before = build(source, cache, ocr=False)
            env = {**os.environ, "ME3_LECTURE_SOURCE": str(source),
                   "ME3_LECTURE_CACHE": str(cache)}
            with subprocess.Popen(
                [sys.executable, "-m", "me3.lecture_view", "--serve"],
                env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True,
            ) as worker:
                def request(operation, path):
                    worker.stdin.write(json.dumps([operation, path, ""]) + "\n")
                    worker.stdin.flush()
                    line = worker.stdout.readline()
                    self.assertTrue(line, worker.stderr.read() if not line else "")
                    return json.loads(line)

                try:
                    self.assertEqual(request("branch", "")["generation"], before["generation"])
                    self.assertEqual(request("preview", "notes.md")["text"], "First lecture.")
                    note.write_text("Revised lecture.")
                    self.assertIsNone(request("preview", "notes.md"))
                    self.assertIsNone(request("branch", "../"))
                    after = build(source, cache, ocr=False)
                    self.assertEqual(request("branch", "")["generation"], after["generation"])
                    self.assertEqual(request("preview", "notes.md")["text"], "Revised lecture.")
                finally:
                    worker.stdin.close()
                    worker.wait(timeout=12)

    def test_browsing_lists_only_indexed_children_and_pages_siblings(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "lectures"
            week = source / "week"
            week.mkdir(parents=True)
            for name in ("a.md", "b.md", ".hidden.md"):
                (week / name).write_text("Convolution lecture.")
            cache = Path(temp) / "index"
            build(source, cache, ocr=False)
            with open_collection(source, cache) as index:
                root = branch(index, "")
                self.assertEqual(root["items"], [{"name":"week", "kind":"folder"}])
                first = branch(index, "week", limit=1)
                self.assertEqual(first["items"][0]["name"], "a.md")
                self.assertEqual(branch(index, "week", first["next"])["items"],
                                 [{"name":"b.md", "kind":"file"}])
                with self.assertRaises(ValueError):
                    branch(index, "../")
