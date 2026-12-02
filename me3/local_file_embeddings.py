"""Local, pinned MiniLM embeddings for Beemo's project file intake."""

from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
from me3.rag_config import RagConfig
from me3.rag_control import checkpoint

MODEL = "all-MiniLM-L6-v2/1110a243-onnx"
CHECKSUMS = {
    "model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}

class LocalEmbedder:
    MODEL = MODEL
    max_tokens = 256
    fingerprint = hashlib.sha256(json.dumps(
        [CHECKSUMS, "onnx-fp32", "attention-mean", "l2", max_tokens],
        sort_keys=True,
    ).encode()).hexdigest()
    DIMENSIONS = 384
    BATCH_SIZE = 1

    def __init__(self, directory: Path):
        import onnxruntime
        from tokenizers import Tokenizer

        onnxruntime.disable_telemetry_events()
        for name, expected in CHECKSUMS.items():
            path = directory / name
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"Local MiniLM asset failed its checksum: {name}")
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.no_truncation()
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        config = RagConfig.from_env(os.environ)
        self.BATCH_SIZE = config.embedding_batch
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = config.onnx_threads
        options.inter_op_num_threads = 1
        options.execution_mode = onnxruntime.ExecutionMode.ORT_SEQUENTIAL
        for mode in ("inter", "intra"):
            options.add_session_config_entry(
                f"session.{mode}_op.allow_spinning", str(int(config.onnx_spinning)),
            )
        self.session = onnxruntime.InferenceSession(
            str(directory / "model.onnx"), options, providers=["CPUExecutionProvider"],
        )

    def token_offsets(self, text):
        return self.tokenizer.encode(text, add_special_tokens=False).offsets

    def token_count(self, text):
        return len(self.tokenizer.encode(text).ids)

    def embed(self, texts):
        import numpy as np

        checkpoint()
        encoded = self.tokenizer.encode_batch(texts)
        if any(len(row.ids) > self.max_tokens for row in encoded):
            raise ValueError("Local embedding input exceeds its tokenizer window")
        mask = np.array([row.attention_mask for row in encoded], dtype=np.int64)
        inputs = {
            "input_ids": np.array([row.ids for row in encoded], dtype=np.int64),
            "attention_mask": mask,
            "token_type_ids": np.array([row.type_ids for row in encoded], dtype=np.int64),
        }
        (tokens,) = self.session.run(["last_hidden_state"], inputs)
        checkpoint()
        weights = mask[..., None]
        pooled = (tokens * weights).sum(axis=1) / weights.sum(axis=1).clip(min=1)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.isfinite(pooled).all() or (norms <= 0).any():
            raise ValueError("Local MiniLM returned an invalid embedding")
        return (pooled / norms).tolist()


@lru_cache(maxsize=1)
def local_embedder(directory: Path):
    return LocalEmbedder(directory)
