"""Refresh Beemo's project file index on the client host."""

import argparse
import asyncio
from contextlib import ExitStack
from functools import lru_cache
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import time

from integrations.me4.rag_execution import IntakePriority, RetrievalExecutor
from me3.rag_config import RagConfig
from me3.rag_control import checkpoint
from me3.file_collection import _ocr_signature, build, open_collection
from me3.file_parents import encoder_fingerprint
from me3.file_sources import MAX_ENTRIES, Source, selected_path
from me3.local_file_embeddings import local_embedder

LECTURE_OCR = Path(__file__).resolve().parents[2] / "beemo/assets/lecture-ocr.json.gz"
PROJECT_COLLECTION_BYTES = 128 * 1024 * 1024


@lru_cache(maxsize=1)
def bundled_ocr():
    if not LECTURE_OCR.is_file():
        return None
    packed = LECTURE_OCR.read_bytes()
    if hashlib.sha256(packed).hexdigest() != "82977bd68f5752424e00b8364d171d70bc92aed5217a99f3c6455bdf253ecf41":
        raise ValueError("Bundled lecture OCR checksum mismatch")
    return json.loads(gzip.decompress(packed))


def fingerprint(root, model, ocr):
    records = []
    pending = [()]
    with ExitStack() as stack:
        source = Source(root, stack)
        while pending:
            checkpoint()
            parts = pending.pop()
            with source.open_directory(parts) as fd, os.scandir(fd) as entries:
                for entry in entries:
                    info = entry.stat(follow_symlinks=False)
                    path = (*parts, entry.name)
                    records.append((path, info.st_mode, info.st_ino, info.st_size,
                                    info.st_mtime_ns, info.st_ctime_ns))
                    if len(records) > MAX_ENTRIES:
                        raise ValueError("Project file collection exceeds the entry limit")
                    reparse = os.name == "nt" and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                    if not entry.name.startswith(".") and stat.S_ISDIR(info.st_mode) and not reparse:
                        pending.append(path)
    return hashlib.sha256(json.dumps((model, ocr, sorted(records))).encode()).hexdigest()


def refresh(root, cache, embedder, *, ocr=True, saved_ocr=None):
    root = selected_path(root)
    if not root.is_dir():
        raise ValueError("Choose the project files directory")
    encoding = encoder_fingerprint(embedder)
    extraction = (ocr, _ocr_signature() if ocr else "", hashlib.sha256(
        json.dumps(saved_ocr, sort_keys=True).encode()).hexdigest())
    signature = fingerprint(root, encoding, extraction)
    try:
        with open_collection(root, cache) as collection:
            if collection.db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='intake_snapshot' AND type='table'"
            ).fetchone():
                row = collection.db.execute("SELECT fingerprint FROM intake_snapshot").fetchone()
                if row and row[0] == signature:
                    return None
    except ValueError:
        pass  # The first refresh creates the index.
    return build(
        root, cache, ocr=ocr, saved_ocr=saved_ocr, embedder=embedder, fingerprint=signature,
        unchanged=lambda: fingerprint(root, encoding, extraction) == signature,
        ocr_workers=RagConfig.from_env(os.environ).ocr_workers,
        collection_bytes=PROJECT_COLLECTION_BYTES,
    )


def refresh_managed(root, cache, model_dir):
    root, cache = Path(root), Path(cache)
    embedder = local_embedder(Path(model_dir))
    report = refresh(root, cache, embedder, saved_ocr=bundled_ocr())
    if report is None:
        with open_collection(root, cache) as collection:
            report = collection.status()
    return {"ready": report["ready"], "skipped": report["skipped"]}


async def watch(env, notify, *, priority=None):
    priority = priority or IntakePriority()
    worker = RetrievalExecutor(config=RagConfig.from_env(env))
    priority.attach(worker)
    previous = None
    try:
        while True:
            try:
                report = await worker.run(
                    "managed-intake", time.monotonic() + 3600, refresh_managed,
                    str(env["ME4_FILES_DIR"]), str(env["ME3_LECTURE_CACHE"]),
                    str(env["ME4_FILES_MODEL_DIR"]))
                message = f"{report['ready']} files indexed. {report['skipped']} skipped."
            except (OSError, ImportError, RuntimeError, ValueError, sqlite3.Error) as error:
                message = f"Index refresh pending. {type(error).__name__} in local file intake."
            if message != previous:
                previous = message
                notify({"kind": "files_index", "message": message})
            await asyncio.sleep(2)
    finally:
        priority.attach(None)
        await worker.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    result = refresh(args.files, args.cache, local_embedder(args.model), saved_ocr=bundled_ocr())
    if result is None:
        with open_collection(args.files, args.cache) as collection:
            result = collection.status()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
