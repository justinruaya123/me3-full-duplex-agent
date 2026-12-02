from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from integrations.me4 import backend, live
from integrations.me4.project_context import managed_evidence_requests
from me3.file_collection import build, open_collection


class FixtureEmbedder:
    MODEL = "multi-context-fixture"
    DIMENSIONS = 2
    BATCH_SIZE = 32

    @staticmethod
    def embed(texts):
        return [(1.0, 0.0) for _ in texts]


class ProjectContextTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        source = root / "lectures"
        for year, topic in (("2025", "vae"), ("2026", "cnn"), ("2026", "transformer")):
            directory = source / "versions" / year / "theory" / topic
            directory.mkdir(parents=True)
            (directory / "example.md").write_text(
                f"{year} {topic}: a lantern example demonstrates a model.", encoding="utf-8",
            )
        index = root / "index"
        build(source, index, ocr=False)
        self.env = {"ME3_LECTURE_SOURCE": str(source), "ME3_LECTURE_CACHE": str(index)}

    async def test_folder_question_browses_the_same_2026_tree_without_inference(self):
        with patch.object(backend, "worker", return_value=object()):
            host = backend.Host(self.env)
        with patch.object(host, "generate", new_callable=AsyncMock) as model, patch.object(backend, "emit") as emit:
            await host.answer({"revision": 1, "text": "What folders can you see?", "history": []})
        model.assert_not_called()
        presentation = emit.call_args.args[0]["presentation"]
        self.assertIn("2026", presentation["speech"][0]["text"])
        self.assertIn("cnn/", presentation["visuals"][0]["markdown"])
        self.assertNotIn("vae", presentation["visuals"][0]["markdown"])

    def test_examples_default_to_2026_and_explicit_other_version_uses_its_own_pages(self):
        current, _ = backend.evidence("Explain the lantern example", self.env, explicit=True)
        previous, _ = backend.evidence("Explain the 2025 lantern example", self.env, explicit=True)
        self.assertTrue(current)
        self.assertTrue(all(item["file"].startswith("versions/2026/theory/") for item in current))
        self.assertTrue(previous)
        self.assertTrue(all(item["file"].startswith("versions/2025/") for item in previous))

    def test_live_prompt_knows_catalog_without_including_lecture_text(self):
        instructions = live.project_instructions(self.env)
        self.assertIn("versions/2026/theory", instructions)
        self.assertIn("cnn", instructions)
        self.assertIn("transformer", instructions)
        self.assertNotIn("a lantern example", instructions)

    def test_managed_retrieval_covers_each_named_context(self):
        source = Path(self.env["ME3_LECTURE_SOURCE"])
        for folder, text in (
            ("slides", "Jacobi iterations update all coordinates from the preceding iterate."),
            ("reference", "The Jacobi iteration matrix is explained in the reference book."),
        ):
            directory = source / "courses" / "cs138" / folder
            directory.mkdir(parents=True)
            (directory / "notes.md").write_text(text, encoding="utf-8")
        build(source, Path(self.env["ME3_LECTURE_CACHE"]), embedder=FixtureEmbedder, ocr=False)
        env = {**self.env, "ME4_FILES_DIR": str(source), "ME4_FILES_MODEL_DIR": "unused"}
        cases = (
            ("Explain Jacobi from the CS 138 slides", ("courses/cs138/slides/",)),
            ("Compare Jacobi in the CS 138 slides and the reference book",
             ("courses/cs138/slides/", "courses/cs138/reference/")),
            ("Compare Jacobi in CS 138 with a CNN in the 2026 theory lectures",
             ("courses/cs138/", "versions/2026/")),
        )
        with patch.object(backend, "local_embedder", return_value=FixtureEmbedder):
            for question, scopes in cases:
                with self.subTest(question=question):
                    hits, _ = backend.evidence(question, env, explicit=True)
                    paths = [hit["file"] for hit in hits]
                    self.assertTrue(all(path.startswith(scopes) for path in paths), paths)
                    for scope in scopes:
                        self.assertTrue(any(path.startswith(scope) for path in paths), paths)
                    self.assertLessEqual(len(paths), 4)
        self.assertIn("CS 138", live.project_instructions(env))
        with open_collection(source, Path(env["ME3_LECTURE_CACHE"])) as collection:
            plan = managed_evidence_requests(
                collection, "Compare Jacobi in the CS 138 slides and the reference book",
            )
            self.assertEqual([scope for _, scope in plan], [
                "courses/cs138/slides", "courses/cs138/reference",
            ])
            self.assertTrue(all("Jacobi" in query for query, _ in plan))
