import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from me3.file_collection import build, open_collection


class StudyTests(unittest.TestCase):
    def test_full_source_is_visible_before_the_optional_model_crop(self):
        from PIL import Image
        from me3.study import write_site

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "layers.png"
            Image.new("RGB", (60, 40), "white").save(image)
            index = root / "index"
            build(image, index, ocr=False)
            with open_collection(image, index) as collection:
                ref, = collection.page_refs(image.name, 1)
                claim = {"id": ref, "text": "Input connects to output.",
                         "bbox": [300, 300, 500, 500]}
                site = root / "layers.html"
                write_site(collection, site, "Layers", [("Network", [claim])], [])
            primary, detail = site.read_text().split("<details>", 1)
            self.assertIn("data:image/jpeg;base64", primary)
            self.assertIn("data:image/png;base64", detail)

    def test_local_sheet_cites_multiple_sources_and_escapes_markup(self):
        from me3.study import create_study

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "course"
            source.mkdir()
            (source / "guide.md").write_text(
                "A filter shares weights across positions."
            )
            (source / "notes.txt").write_text("A dense layer uses a weight matrix.")
            cache = root / "index"
            build(source, cache)
            dest = root / "networks.html"

            async def planner(prompt):
                self.assertIn("A filter shares weights", prompt)
                return json.dumps(
                    {
                        "sections": [
                            {
                                "title": "Network layers",
                                "sources": [
                                    {"file": "guide.md", "query": "filter weights"},
                                    {"file": "notes.txt", "query": "dense matrix"},
                                ],
                            }
                        ]
                    }
                )

            async def model(prompt, images=()):
                return json.dumps(
                    {
                        "claims": [
                            {
                                "source": "S1",
                                "text": "Filters share weights.",
                                "quote": "shares weights",
                            },
                            {
                                "source": "S2",
                                "text": "<dense> layers use a matrix.",
                                "quote": "weight matrix",
                            },
                        ]
                    }
                )

            with open_collection(source, cache) as collection:
                result = asyncio.run(
                    create_study(
                        collection,
                        "make a little site on networks",
                        dest,
                        planner=planner,
                        provider=model,
                    )
                )
                self.assertEqual(result["status"], "created")
                self.assertEqual(len(result["citations"]), 2)
                self.assertIn("guide.md", dest.read_text())
                self.assertIn("&lt;dense&gt;", dest.read_text())
                with self.assertRaises(FileExistsError):
                    asyncio.run(
                        create_study(
                            collection,
                            "networks",
                            dest,
                            planner=planner,
                            provider=model,
                        )
                    )
