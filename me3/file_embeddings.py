"""Explicit OpenAI embedding inference for selected document passages."""

import http.client
import json
import math
import os

MODEL = "text-embedding-3-large"
DIMENSIONS = 512
# Each UTF-8 byte can occupy at most one byte-level tokenizer token.
# Bound both the per-input length and aggregate tokens in each request.
MAX_INPUT_BYTES = 8000
BATCH_SIZE = 32
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024


def _input_text(text):
    if not isinstance(text, str):
        raise TypeError("Embedding inputs must be strings")
    try:
        prefix = text.strip()[:MAX_INPUT_BYTES].encode("utf-8")[:MAX_INPUT_BYTES]
    except UnicodeEncodeError:
        raise ValueError("Embedding input must be valid Unicode") from None
    if not prefix:
        raise ValueError("Embedding inputs must be nonempty strings")
    # Slicing a byte string may leave a partial trailing code point.
    return prefix.decode("utf-8", errors="ignore")


def _request(texts, key):
    body = json.dumps(
        {
            "model": MODEL,
            "dimensions": DIMENSIONS,
            "encoding_format": "float",
            "input": texts,
        },
        ensure_ascii=False,
    ).encode()
    connection = http.client.HTTPSConnection("api.openai.com", timeout=30)
    try:
        connection.request(
            "POST",
            "/v1/embeddings",
            body=body,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
        )
        response = connection.getresponse()
        if response.status == 200:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
    except (OSError, http.client.HTTPException, ValueError):
        raise ValueError("OpenAI embedding request failed") from None
    finally:
        connection.close()
    if response.status != 200:
        # Do not follow redirects or include provider bodies in logs/errors.
        raise ValueError(f"OpenAI embedding request failed (HTTP {response.status})")
    if len(raw) > _MAX_RESPONSE_BYTES:
        raise ValueError("OpenAI embedding response exceeds the size limit")
    return raw


def _vectors(raw, count):
    try:
        data = json.loads(raw)["data"]
        if not isinstance(data, list) or len(data) != count:
            raise ValueError
        ordered = [None] * count
        for entry in data:
            index = entry["index"]
            values = entry["embedding"]
            if (
                type(index) is not int
                or not 0 <= index < count
                or ordered[index] is not None
            ):
                raise ValueError
            if (
                not isinstance(values, list)
                or len(values) != DIMENSIONS
                or not all(type(v) in (int, float) for v in values)
            ):
                raise ValueError
            norm = math.hypot(*values)
            if not math.isfinite(norm) or norm == 0:
                raise ValueError
            ordered[index] = [v / norm for v in values]
        return ordered
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        raise ValueError("Invalid OpenAI embedding response") from None


def embed(texts):
    """Return one unit vector per input, preserving order across batches.

    Only the first MAX_INPUT_BYTES of each stripped string are embedded.
    The source and its complete citable text stay under the host's control.
    """
    if not isinstance(texts, (tuple, list)):
        raise TypeError("Supply a list of text inputs for embedding")
    if not texts:
        return []
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        raise ValueError("Set OPENAI_API_KEY for OpenAI embeddings")
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = [_input_text(t) for t in texts[start : start + BATCH_SIZE]]
        vectors.extend(_vectors(_request(batch, key), len(batch)))
    return vectors
