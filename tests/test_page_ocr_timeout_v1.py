"""The local OCR deadline applies independently to each rendered page."""

import io
import os
import unittest
from unittest.mock import patch

from me3 import file_visual


class PageOcrTimeoutTests(unittest.TestCase):
    def setUp(self):
        from PIL import Image

        data = io.BytesIO()
        with Image.new("RGB", (4, 4), "white") as image:
            image.save(data, format="PNG")
        self.png = data.getvalue()

    @patch("me3.file_visual.subprocess.run")
    def test_deadline_default_override_and_bounds(self, run):
        run.return_value.stdout = b"axis label"
        for setting, expected in ((None, 30), ("1", 1), ("90", 90), ("300", 300)):
            with self.subTest(setting=setting), patch.dict(os.environ, clear=True):
                if setting is None:
                    os.environ.pop("ME3_OCR_TIMEOUT_SECONDS", None)
                else:
                    os.environ["ME3_OCR_TIMEOUT_SECONDS"] = setting
                self.assertEqual(
                    file_visual.ocr_terms("plot.png", self.png, 1, ""), "axis label"
                )
                self.assertEqual(run.call_args.kwargs["timeout"], expected)

    @patch("me3.file_visual.subprocess.run")
    def test_invalid_deadlines_stop_before_launch(self, run):
        for value in ("0", "301", "never", "1.5", ""):
            with (
                self.subTest(value=value),
                patch.dict(os.environ, {"ME3_OCR_TIMEOUT_SECONDS": value}, clear=True),
                self.assertRaisesRegex(ValueError, "ME3_OCR_TIMEOUT_SECONDS"),
            ):
                file_visual.ocr_terms("plot.png", self.png, 1, "")
        self.assertEqual(run.call_count, 0)
