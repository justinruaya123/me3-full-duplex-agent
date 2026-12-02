"""Install the pinned MiniLM files only when the operator requests setup."""

import hashlib
import json
import os
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

LOCK = Path(__file__).resolve().parents[1] / "models.lock.json"


def manifest():
    return json.loads(LOCK.read_bytes())["file_embeddings"]


def verify(directory, record):
    for item in record["files"]:
        path = directory / item["name"]
        if path.is_symlink() or path.stat().st_size != item["bytes"]:
            raise ValueError(f"Invalid local MiniLM asset: {item['name']}")
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"Local MiniLM checksum mismatch: {item['name']}")


def _fetch(url):
    return urlopen(url, timeout=30)


def install(directory, record=None, *, opener=_fetch):
    record = manifest() if record is None else record
    directory = Path(directory)
    if directory.is_symlink():
        raise ValueError("Choose a local model installation directory")
    if directory.exists():
        verify(directory, record)
        return
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent, prefix=".minilm-install-") as tmp:
        staged = Path(tmp) / "assets"
        staged.mkdir(mode=0o700)
        for item in record["files"]:
            url = f"{record['base_url']}/resolve/{record['revision']}/{item['path']}"
            for attempt in range(2):
                try:
                    size = 0
                    with opener(url) as source, (staged / item["name"]).open("wb") as dest:
                        while chunk := source.read(64 * 1024):
                            size += len(chunk)
                            if size > item["bytes"]:
                                raise ValueError("MiniLM asset exceeded its pinned byte limit")
                            dest.write(chunk)
                        dest.flush()
                        os.fsync(dest.fileno())
                    break
                except (HTTPError, URLError, TimeoutError):
                    if attempt:
                        raise
        verify(staged, record)
        try:
            staged.rename(directory)
        except OSError:
            if not directory.is_dir() or directory.is_symlink():
                raise
            verify(directory, record)
