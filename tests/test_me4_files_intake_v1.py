from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from me3.file_collection import build, open_collection


class FixtureEmbedder:
    MODEL = "test-local-vector"
    DIMENSIONS = 2
    BATCH_SIZE = 32

    def __init__(self):
        self.inputs = []

    def embed(self, texts):
        self.inputs.extend(texts)
        return [(1.0, 0.0) if "freight" in text or "parcel" in text else (0.0, 1.0)
                for text in texts]


class FilesIntakeTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.files, self.cache = root / "files", root / "index"
        self.files.mkdir()
        (self.files / "intro.md").write_text("Ordinary introduction to the project.")
        self.model = FixtureEmbedder()

    def test_new_file_is_embedded_and_searchable_without_reembedding_old_text(self):
        from integrations.me4.files_intake import refresh

        initial = refresh(self.files, self.cache, self.model, ocr=False)
        self.assertEqual(initial["ready"], 1)
        self.assertEqual(len(self.model.inputs), 1)
        self.assertIsNone(refresh(self.files, self.cache, self.model, ocr=False))
        (self.files / "shipping.md").write_text("A parcel arrived at the depot.")
        updated = refresh(self.files, self.cache, self.model, ocr=False)
        self.assertEqual(updated["ready"], 2)
        self.assertEqual(len(self.model.inputs), 2)
        with open_collection(self.files, self.cache) as collection:
            hits = collection.parent_hits("freight", embedder=self.model)
        self.assertEqual(hits[0]["path"], "shipping.md")

    def test_failed_refresh_keeps_the_previously_published_index(self):
        from integrations.me4.files_intake import refresh

        initial = refresh(self.files, self.cache, self.model, ocr=False)
        (self.files / "shipping.md").write_text("A parcel arrived at the depot.")

        class Unavailable(FixtureEmbedder):
            def embed(self, texts):
                raise ValueError("Local inference is unavailable")

        with self.assertRaisesRegex(ValueError, "unavailable"):
            refresh(self.files, self.cache, Unavailable(), ocr=False)
        with open_collection(self.files, self.cache) as collection:
            self.assertEqual(collection.generation, initial["generation"])

    def test_collection_budget_counts_combined_input(self):
        (self.files / "another.md").write_text("A second concise document.")
        with self.assertRaisesRegex(ValueError, "decoded-input limit"):
            build(self.files, self.cache, ocr=False, collection_bytes=40)
        report = build(self.files, self.cache, ocr=False, collection_bytes=100)
        self.assertEqual(report["ready"], 2)
