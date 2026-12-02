"""Shared-CPU limits for local document retrieval and indexing."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RagConfig:
    onnx_threads: int = 1
    embedding_batch: int = 1
    onnx_spinning: bool = False
    ocr_workers: int = 1
    text_deadline_ms: int = 250
    visual_deadline_ms: int = 750

    @classmethod
    def from_env(cls, env):
        def integer(name, default, low, high):
            raw = env.get(name, str(default))
            if not isinstance(raw, str) or not raw.isascii() or not raw.isdecimal():
                raise ValueError(f"{name} must be an integer between {low} and {high}")
            value = int(raw)
            if not low <= value <= high:
                raise ValueError(f"{name} must be between {low} and {high}")
            return value

        return cls(
            onnx_threads=integer("ME4_RAG_ONNX_THREADS", 1, 1, 2),
            text_deadline_ms=integer("ME4_RAG_TEXT_DEADLINE_MS", 250, 1, 10_000),
            visual_deadline_ms=integer("ME4_RAG_VISUAL_DEADLINE_MS", 750, 1, 10_000),
        )
