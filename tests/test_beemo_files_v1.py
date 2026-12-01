import tempfile
import unittest
from pathlib import Path

from me3.file_collection import build, open_collection
from me3.lecture_view import branch


class FileViewTests(unittest.TestCase):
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
