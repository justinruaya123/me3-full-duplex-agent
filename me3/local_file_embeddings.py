"""Local, pinned MiniLM embeddings for Beemo's project file intake."""

from functools import lru_cache
import hashlib
import os
from pathlib import Path
import sys

MODEL = "all-MiniLM-L6-v2/1110a243-onnx"
CHECKSUMS = {
    "model.onnx": "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}

# The eight-core M2 benchmark favored single-passage inference on four threads.
_MAC_EIGHT_CORE = (
    sys.platform == "darwin" and os.uname().machine == "arm64" and os.cpu_count() == 8
)


class LocalEmbedder:
    MODEL = MODEL
    DIMENSIONS = 384
    BATCH_SIZE = 1 if _MAC_EIGHT_CORE else 16
    INTRA_OP_THREADS = 4 if _MAC_EIGHT_CORE else 2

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
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = self.INTRA_OP_THREADS
        self.session = onnxruntime.InferenceSession(
            str(directory / "model.onnx"), options, providers=["CPUExecutionProvider"],
        )

    def embed(self, texts):
        import numpy as np

        encoded = self.tokenizer.encode_batch(texts)
        mask = np.array([row.attention_mask for row in encoded], dtype=np.int64)
        inputs = {
            "input_ids": np.array([row.ids for row in encoded], dtype=np.int64),
            "attention_mask": mask,
            "token_type_ids": np.array([row.type_ids for row in encoded], dtype=np.int64),
        }
        (tokens,) = self.session.run(["last_hidden_state"], inputs)
        weights = mask[..., None]
        pooled = (tokens * weights).sum(axis=1) / weights.sum(axis=1).clip(min=1)
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.isfinite(pooled).all() or (norms <= 0).any():
            raise ValueError("Local MiniLM returned an invalid embedding")
        return (pooled / norms).tolist()


@lru_cache(maxsize=1)
def local_embedder(directory: Path):
    return LocalEmbedder(directory)
