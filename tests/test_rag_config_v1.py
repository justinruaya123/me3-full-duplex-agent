import hashlib
import io
import tempfile
import unittest
from pathlib import Path


class ConfigTests(unittest.TestCase):
    def test_shared_cpu_profile_and_bounded_override(self):
        from me3.rag_config import RagConfig

        default = RagConfig.from_env({})
        self.assertEqual((default.onnx_threads, default.embedding_batch,
                          default.onnx_spinning, default.ocr_workers), (1, 1, False, 1))
        self.assertEqual((default.text_deadline_ms, default.visual_deadline_ms), (250, 750))
        self.assertEqual(RagConfig.from_env({"ME4_RAG_ONNX_THREADS": "2"}).onnx_threads, 2)
        for value in ("0", "4", "x", "", "-1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                RagConfig.from_env({"ME4_RAG_ONNX_THREADS": value})

    def test_effective_worker_settings_use_selected_profile_and_hide_credentials(self):
        from unittest.mock import patch
        from integrations.me4.rag_execution import _worker_env
        from me3.rag_config import RagConfig

        selected = RagConfig.from_env({"ME4_RAG_ONNX_THREADS": "2"})
        with patch.dict("os.environ", {"OPENAI_API_KEY": "synthetic secret",
                                      "ME4_RAG_ONNX_THREADS": "1"}):
            effective = _worker_env(selected)
        self.assertEqual(effective["ME4_RAG_ONNX_THREADS"], "2")
        self.assertNotIn("OPENAI_API_KEY", effective)
        self.assertEqual(effective["OPENBLAS_NUM_THREADS"], "1")

    def test_install_atomic_and_rejects_oversized_input(self):
        from me3.rag_assets import install

        good = b"fixture"
        files = [{"name": name, "path": name, "sha256": hashlib.sha256(good).hexdigest(),
                  "bytes": len(good)} for name in ("model.onnx", "tokenizer.json")]
        manifest = {"revision": "0" * 40, "base_url": "https://example.invalid",
                    "files": files}
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "model"
            def bad(url):
                return io.BytesIO(good if url.endswith("onnx") else good + b"x")
            with self.assertRaises(ValueError):
                install(directory, manifest, opener=bad)
            self.assertFalse(directory.exists())
            self.assertEqual(list(directory.parent.iterdir()), [])
            install(directory, manifest, opener=lambda url: io.BytesIO(good))
            self.assertEqual((directory / "tokenizer.json").read_bytes(), good)
            install(directory, manifest, opener=lambda _: self.fail("unexpected download"))

    def test_doctor_safe_missing_model_report(self):
        from integrations.me4.rag_execution import rag_doctor

        with tempfile.TemporaryDirectory() as folder:
            result = rag_doctor({"ME4_FILES_MODEL_DIR": folder, "EXAMPLE_KEY": "secret"})
        self.assertFalse(result["ready"])
        self.assertFalse(result["warm"])
        self.assertNotIn("secret", str(result))
        self.assertEqual(result["tokenizer_limit"], 256)
