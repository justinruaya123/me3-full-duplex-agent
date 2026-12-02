import hashlib
import io
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

from me3.file_collection import build, open_collection
from me3.file_sources import Source


class OfficeSourceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "corpus"
        self.root.mkdir()
        self.cache = self.root.parent / "index"
        png = io.BytesIO()
        Image.new("RGB", (60, 40), "red").save(png, "PNG")
        self.image = png.getvalue()

    def test_deep_word_document_and_cited_original_figure(self):
        directory = self.root.joinpath(*(["lesson"] * 40))
        directory.mkdir(parents=True)
        path = directory / "guide.docx"
        member = str(path.relative_to(self.root))
        with ZipFile(path, "w") as book:
            book.writestr(
                "word/document.xml",
                """<w:document
                xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
                xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
                <w:body><w:p><w:r><w:t>Convolution reuses filters.</w:t></w:r>
                <a:blip r:embed="rId2"/></w:p></w:body></w:document>""",
            )
            book.writestr(
                "word/_rels/document.xml.rels",
                """<Relationships
                xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
                <Relationship Id="rId2" Target="media/filter.png" Type="image"/>
                </Relationships>""",
            )
            book.writestr("word/media/filter.png", self.image)
        (directory / "overview.org").write_text("Course agenda")
        status = build(self.root, self.cache, ocr=False)
        self.assertEqual(status["ready"], 3)
        with open_collection(self.root, self.cache) as collection:
            hit = collection.search("Convolution", filename=member + "!/body/text.txt")[
                0
            ]
            self.assertEqual(hit["path"], member + "!/body/text.txt")
            self.assertIn("Convolution reuses filters.", hit["text"])
            refs = collection.page_refs(member + "!/body/figure-1.png", 1)
            figure = collection.read(refs[0])
            with Image.open(
                io.BytesIO(collection.crop(figure["id"], [0, 0, 500, 500]))
            ) as crop:
                self.assertEqual(crop.size, (30, 20))
                self.assertEqual(crop.getpixel((0, 0)), (255, 0, 0))
        with ExitStack() as stack:
            src = Source(self.root, stack)
            image, digest = src.read_with_digest(figure["path"], -1)
            self.assertIn(
                "Convolution reuses filters.", src.figure_hint(figure["path"])
            )
            self.assertEqual(image, self.image)
            self.assertEqual(digest, hashlib.sha256(path.read_bytes()).hexdigest())
        with ZipFile(path, "a") as book:
            book.writestr("docProps/core.xml", "<updated/>")
        with (
            open_collection(self.root, self.cache) as collection,
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            collection.crop(figure["id"], [0, 0, 500, 500])

    def test_aggregate_inner_office_bytes_are_bounded(self):
        from me3 import file_sources

        body = "<document><body><p><t>Topic</t></p></body></document>"
        for name in ("a.docx", "b.docx"):
            with ZipFile(self.root / name, "w") as book:
                book.writestr("word/document.xml", body)
                book.writestr("unused.txt", "x" * 4000, compress_type=8)
        with (
            patch.object(file_sources, "TOTAL_BYTES", 6000),
            self.assertRaisesRegex(ValueError, "limit"),
        ):
            build(self.root, self.cache)

    def test_presentation_order_uses_slide_list_and_relationships(self):
        path = self.root / "lecture.pptx"
        with ZipFile(path, "w") as book:
            book.writestr(
                "ppt/presentation.xml",
                """<p:presentation
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
                <p:sldIdLst><p:sldId r:id="second"/><p:sldId r:id="first"/>
                </p:sldIdLst></p:presentation>""",
            )
            book.writestr(
                "ppt/_rels/presentation.xml.rels",
                """<Relationships>
                <Relationship Id="first" Target="slides/slide1.xml"/>
                <Relationship Id="second" Target="slides/slide9.xml"/>
                </Relationships>""",
            )
            for n, word in [(9, "Attention"), (1, "Convolution")]:
                book.writestr(
                    f"ppt/slides/slide{n}.xml",
                    f"""<p:sld
                    xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                    xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
                    <a:p><a:r><a:t>{word}</a:t></a:r></a:p></p:sld>""",
                )
        self.assertEqual(build(path, self.cache, ocr=False)["ready"], 2)
        with open_collection(path, self.cache) as collection:
            self.assertEqual(
                collection.search("Attention")[0]["path"],
                "lecture.pptx!/slide-1/text.txt",
            )
