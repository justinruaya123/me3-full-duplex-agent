import tempfile
import unittest
from pathlib import Path

from me3.file_collection import build, open_collection


class LectureMatchTests(unittest.TestCase):
    def test_match_uses_indexed_terms_excluding_artifact_instructions(self):
        from me3.lecture_match import has_evidence

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "lectures"
            folder.mkdir()
            (folder / "class.txt").write_text("Get started with convolution filters. They act on pixels.")
            build(folder, root / "cache")
            with open_collection(folder, root / "cache") as collection:
                self.assertFalse(has_evidence(collection, "How do I get started with painting?"))
                self.assertTrue(has_evidence(collection, "How do I get started with pixels?"))
                self.assertTrue(has_evidence(collection, "make a website about pixels"))
                self.assertFalse(has_evidence(collection, "make me a different website"))
                self.assertFalse(has_evidence(collection, "how do I poach an egg?"))
