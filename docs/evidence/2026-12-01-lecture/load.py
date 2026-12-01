"""Load the pinned public lecture PDFs into their own local collection."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve().parent
DEFAULT_DEST = HERE.parents[2] / ".local" / "lecture-source"


def load(document, destination):
    target = destination / document["path"]
    expected = document["sha256"]
    if target.exists():
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Existing source differs from manifest: {target}")
        return
    url = (
        "https://drive.usercontent.google.com/download"
        f"?id={document['drive_id']}&export=download&confirm=t"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        downloaded = Path(scratch) / "download"
        subprocess.run([
            "curl", "--fail", "--location", "--silent", "--show-error",
            "--max-time", "90", "--max-filesize", str(document["bytes"]),
            "--output", str(downloaded), url,
        ], check=True)
        if hashlib.sha256(downloaded.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Download differs from pinned source: {target.name}")
        os.replace(downloaded, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, nargs="?", default=DEFAULT_DEST)
    args = parser.parse_args()
    manifest = json.loads((HERE / "sources.json").read_text())
    for document in manifest["documents"]:
        load(document, args.destination)
    print(f"Verified {len(manifest['documents'])} PDFs in {args.destination}")


if __name__ == "__main__":
    main()
