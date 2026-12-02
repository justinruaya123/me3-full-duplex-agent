import tempfile
import unittest
from pathlib import Path

from PIL import Image

from me3.file_collection import build, open_collection


class LectureRetrievalTests(unittest.TestCase):
    def test_markdown_figure_caption_retrieves_original_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "course"
            figures = source / "assets"
            notes = source / "notes"
            figures.mkdir(parents=True)
            notes.mkdir()
            Image.new("RGB", (120, 120), "white").save(figures / "figure01.png")
            (notes / "guide.md").write_text("![Feedback loop](../assets/figure01.png)")
            cache = root / "index"
            build(source, cache, ocr=False)
            with open_collection(source, cache) as c:
                hits = c.search("feedback loop")
                self.assertIn("assets/figure01.png", [hit["path"] for hit in hits])
                hit = next(h for h in hits if h["path"].endswith(".png"))
                self.assertTrue(c.pixels(hit).startswith(b"\xff\xd8"))
                self.assertNotIn("Feedback loop", hit["text"])

    def test_spelled_network_acronym_with_no_other_terms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            note = root / "summary.md"
            note.write_text("Convolution: CNN.")
            build(note, root / "index")
            with open_collection(note, root / "index") as c:
                self.assertTrue(c.search("see en en"))
                self.assertTrue(c.search("see en en stuff"))
                self.assertEqual(c.search("see en en", literal=True), [])

    def test_refresh_reuses_ocr_only_for_unchanged_members(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "course"
            source.mkdir()
            for name in ("blue.png", "green.png"):
                Image.new("RGB", (24, 24), "white").save(source / name)
            cache = root / "index"
            with patch("me3.file_visual.ocr_terms", return_value="original") as ocr:
                build(source, cache)
                self.assertEqual(ocr.call_count, 2)
                ocr.reset_mock()
                Image.new("RGB", (24, 24), "red").save(source / "green.png")
                ocr.return_value = "updated"
                build(source, cache)
                self.assertEqual(ocr.call_count, 1)
            with open_collection(source, cache) as c:
                self.assertEqual(
                    [h["path"] for h in c.search("updated")], ["green.png"]
                )
                self.assertEqual(
                    [h["path"] for h in c.search("original")], ["blue.png"]
                )
