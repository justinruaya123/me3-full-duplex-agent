"""Assemble the tested native Windows installation into a credential-free ZIP.

Run with the installed Beemo Python after beemo/setup.py --setup-only.
Application sources come from Git HEAD. Dependencies come from the installed
wheel records, the locked npm trees, and Playwright's matching browser build.
"""
import argparse
from hashlib import file_digest, sha256
import io
import json
from importlib import metadata
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / ".local"
NATIVE = LOCAL / "bmo-windows"
TOOLS = LOCAL / "windows-frontend"
PY = ".local/python"
BROWSER = ".local/browsers"
RUNTIME = ".local/bmo-windows"
VOICE = "integrations/voicechat"
RENDER = ".local/openintelligentui-renderer"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


class Payload:
    def __init__(self, archive):
        self.archive = archive
        self.names = set()

    def stream(self, name, stream, size):
        if name in self.names:
            return
        self.names.add(name)
        member = tarfile.TarInfo(name)
        member.size = size
        member.mode = 0o644
        self.archive.addfile(member, stream)

    def data(self, name, data):
        self.stream(name, io.BytesIO(data), len(data))

    def file(self, name, path):
        with path.open("rb") as stream:
            self.stream(name, stream, path.stat().st_size)

    def tree(self, name, path, *, omit=()):
        if not path.is_dir():
            raise FileNotFoundError(path)
        for directory, dirs, files in os.walk(path):
            base = Path(directory)
            dirs[:] = sorted(d for d in dirs if d not in {*omit, "__pycache__", ".git", ".bin"}
                             and not (base / d).is_symlink() and not (base / d).is_junction())
            for filename in sorted(files):
                item = base / filename
                if filename in omit or item.suffix in {".pyc", ".pyo"}:
                    continue
                if item.is_symlink() or filename in {".env", ".npmrc", "auth.json"}:
                    raise ValueError(f"Unexpected local configuration or link in dependency: {item.name}")
                self.file(name + "/" + item.relative_to(path).as_posix(), item)


def python_runtime(payload, crt):
    base = Path(sys.base_prefix)
    site = Path(sys.prefix) / "Lib/site-packages"
    if site.resolve() != (TOOLS / "venv/Lib/site-packages").resolve() or sys.version_info[:2] != (3, 13):
        raise ValueError("Run using .local/windows-frontend/venv/Scripts/python.exe")
    for item in ["python.exe", "pythonw.exe", "python3.dll", "python313.dll", "LICENSE.txt"]:
        payload.file(PY + "/" + item, base / item)
    for folder in ["Lib", "DLLs", "tcl"]:
        payload.tree(PY + "/" + folder, base / folder, omit={"site-packages"})
    if not (crt / "msvcp140.dll").is_file():
        raise ValueError("Select the x64 Microsoft Visual C++ app-local CRT redistributable directory")
    for dll in sorted(crt.glob("*.dll")):
        payload.file(PY + "/" + dll.name, dll)
    roots = [Requirement(line) for line in (ROOT / "beemo/requirements-windows.txt").read_text().splitlines()
             if line.strip() and not line.startswith("#")]
    roots.extend(Requirement(n) for n in ("Pillow", "numpy", "httpx"))
    done = set()
    while roots:
        req = roots.pop()
        name = canonicalize_name(req.name)
        if name in done:
            continue
        dist = metadata.distribution(name)
        if dist.version not in req.specifier:
            raise ValueError(f"Installed version differs from requirements: {name}")
        done.add(name)
        for child in map(Requirement, dist.requires or ()):
            if not child.marker or child.marker.evaluate():
                roots.append(child)
        for member in dist.files or ():
            path = Path(dist.locate_file(member)).resolve()
            if (not path.is_relative_to(site) or "__pycache__" in path.parts or path.suffix == ".pyc"
                    or path.name in {"direct_url.json", "uv_cache.json"} or not path.is_file()):
                continue
            payload.file(PY + "/Lib/site-packages/" + path.relative_to(site).as_posix(), path)
    return len(done)


def sources(payload, revision):
    paths = ["me3", "beemo/runtime", "beemo/setup.py", "beemo/assets", "beemo/portable/run.py",
             "integrations/me4", "integrations/bmo_lectures.mjs", "contracts", "models.lock.json",
             "docs/evidence/2026-12-01-lecture/sources.json"]
    with tarfile.open(fileobj=io.BytesIO(git("archive", revision, *paths))) as source:
        for entry in source:
            if entry.isfile():
                data = source.extractfile(entry).read()
                payload.data(entry.name, data)
                if entry.name.startswith("beemo/runtime/"):
                    payload.data(RUNTIME + "/" + entry.name.removeprefix("beemo/runtime/"), data)
    payload.file(".local/bmod-target/release/bmod.exe", LOCAL / "bmod-target/release/bmod.exe")
    node = TOOLS / "node_modules/node/bin/node.exe"
    payload.file(".local/windows-frontend/node_modules/node/bin/node.exe", node)
    version = subprocess.check_output([node, "--version"], text=True).strip()
    if version != "v24.13.0":
        raise ValueError("Prepare the locked Beemo Node runtime first")
    with urlopen("https://raw.githubusercontent.com/nodejs/node/" + version + "/LICENSE", timeout=30) as response:
        payload.data(".local/windows-frontend/node_modules/node/LICENSE.txt", response.read())
    for folder in [VOICE, RENDER]:
        install = NATIVE / folder
        expected = ROOT / "beemo/runtime" / (VOICE if folder == VOICE else "integrations/openintelligentui")
        if (install / "package-lock.json").read_bytes() != (expected / "package-lock.json").read_bytes():
            raise ValueError("Installed npm lock differs from source: " + folder)
        payload.tree(f"{RUNTIME}/{folder}/node_modules", install / "node_modules")
    for file in ["LICENSE", "package.json", "package-lock.json", "process-partial-html.mjs"]:
        payload.file(f"{RUNTIME}/{RENDER}/{file}", NATIVE / RENDER / file)

    manifest = json.loads(git("show", revision + ":docs/evidence/2026-12-01-lecture/sources.json"))
    for doc in manifest["documents"]:
        path = LOCAL / "lecture-source" / doc["path"]
        if digest(path) != doc["sha256"]:
            raise ValueError(f"Source PDF differs from manifest: {path.name}")
        payload.file(".local/lecture-source/" + doc["path"], path)

    site = TOOLS / "venv/Lib/site-packages"
    revisions = json.loads((site / "playwright/driver/package/browsers.json").read_bytes())["browsers"]
    browsers = Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH") or Path(os.environ["LOCALAPPDATA"]) / "ms-playwright")
    for item in revisions:
        if item["name"] in {"chromium-headless-shell", "winldd", "ffmpeg"}:
            name = item["name"].replace("-", "_") + "-" + item["revision"]
            payload.tree(BROWSER + "/" + name, browsers / name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--crt", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    revision = git("rev-parse", "HEAD").decode().strip()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise FileExistsError(args.output)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as folder:
        package = Path(folder) / "runtime.tar.gz"
        with tarfile.open(package, "w:gz", compresslevel=3) as archive:
            payload = Payload(archive)
            sources(payload, revision)
            wheels = python_runtime(payload, args.crt)
            payload.data("SOURCE-REVISION.txt", (revision + "\n").encode())
        staged = Path(folder) / "Beemo.zip"
        with ZipFile(staged, "w", allowZip64=True) as archive:
            for filename in ("Beemo.cmd", "START-HERE.txt"):
                archive.writestr(filename, git("show", revision + ":beemo/portable/" + filename),
                                 compress_type=ZIP_DEFLATED)
            archive.write(package, "runtime.tar.gz", compress_type=ZIP_STORED)
        staged.rename(args.output)
    print(f"{args.output.resolve()} | {len(payload.names)} payload files | {wheels} distributions | {digest(args.output)}")


if __name__ == "__main__":
    main()
