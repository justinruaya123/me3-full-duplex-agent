"""Prepare and launch the native Windows Beemo installation."""

import argparse
import hashlib
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
CLIENT = HERE.parent
TOOLS = CLIENT / ".local/windows-frontend"
INSTALL = CLIENT / ".local/bmo-windows"
PYTHON = TOOLS / "venv/Scripts/python.exe"
NODE = TOOLS / "node_modules/node/bin/node.exe"
NODE_VERSION = "24.13.0"


def run(*command, cwd=CLIENT, **kwargs):
    return subprocess.run(command, cwd=cwd, check=True, **kwargs)


def copy_changed(source, dest):
    if dest.is_file() and dest.read_bytes() == source.read_bytes():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        shutil.copyfile(source, staged)
        staged.replace(dest)
    finally:
        staged.unlink(missing_ok=True)


def sync_runtime():
    source = HERE / "runtime"
    for path in source.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            copy_changed(path, INSTALL / path.relative_to(source))


def install_js(npm, folder, check):
    lock = folder / "package-lock.json"
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    stamp = folder / "node_modules/.beemo-lock"
    command = [NODE, "--input-type=module", "-e", check]
    if stamp.exists() and stamp.read_text() == digest:
        if subprocess.run(command, cwd=folder, capture_output=True).returncode == 0:
            return
    cli = Path(npm).parent / "node_modules/npm/bin/npm-cli.js"
    installer = [NODE, cli] if cli.is_file() else [npm]
    run(*installer, "ci", "--no-audit", "--no-fund", cwd=folder,
        env={**os.environ, "PATH":str(NODE.parent) + os.pathsep + os.environ["PATH"]})
    run(*command, cwd=folder)
    stamp.write_text(digest)


def prepare(*, legacy=False):
    if os.name != "nt":
        raise SystemExit("The Beemo desktop setup requires native Windows.")
    uv, npm = shutil.which("uv"), shutil.which("npm.cmd")
    if not uv or not npm:
        raise SystemExit("Install uv and npm, then rerun Beemo setup.")
    TOOLS.mkdir(parents=True, exist_ok=True)
    if not PYTHON.is_file():
        run(uv, "venv", "--python", "3.13", PYTHON.parents[1])
    run(uv, "pip", "install", "--python", PYTHON, "-r", HERE / "requirements-windows.txt")
    prepare_native_runtime()
    if not NODE.is_file() or run(NODE, "-v", capture_output=True, text=True).stdout.strip() != "v"+NODE_VERSION:
        run(npm, "install", "--prefix", TOOLS, "--no-save", "--no-audit", "--no-fund", "node@"+NODE_VERSION)
    sync_runtime()
    voice = INSTALL / "integrations/voicechat"
    renderer = INSTALL / ".local/openintelligentui-renderer"
    upstream = INSTALL / "integrations/openintelligentui"
    for name in ("LICENSE", "package.json", "package-lock.json"):
        copy_changed(upstream / name, renderer / name)
    ts = upstream / "process-partial-html.ts"
    if hashlib.sha256(ts.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != "6a5cf9f0ed122f690a77ca308df504098259d3177791e4048f820ec60e2d693b":
        raise ValueError("OpenIntelligentUI renderer checksum mismatch")
    run(NODE, "--input-type=module", "-e",
        "import fs from 'node:fs';import {stripTypeScriptTypes as strip} from 'node:module';"
        "fs.writeFileSync(process.argv[2],strip(fs.readFileSync(process.argv[1],'utf8')))",
        ts, renderer / "process-partial-html.mjs")
    install_js(npm, renderer, "await import('parse5');import.meta.resolve('@xterm/xterm');")
    roles = run(NODE, "--env-file-if-exists=" + os.environ.get("ME3_ENV_FILE", ".env"),
                "-e", "console.log(JSON.stringify([process.env.ME3_HARNESS || 'pi',"
                "process.env.ME3_FOREGROUND_PROFILE || 'pi-fast']))",
                capture_output=True, text=True)
    harness, foreground = json.loads(roles.stdout)
    if legacy or harness == "pi" or foreground in {"pi-chat", "pi-fast"}:
        install_js(npm, voice, "await import('@earendil-works/pi-coding-agent');")
    if not legacy:
        lock = json.loads((CLIENT / "models.lock.json").read_bytes())
        directory = INSTALL / ".local/models/bmo-v1.0-voice"
        for asset in lock["voice"]["files"]:
            path = directory / asset["name"]
            if path.exists():
                with path.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != asset["sha256"]:
                        raise ValueError(f"Existing Beemo asset differs from its lock: {path.name}")
    run(PYTHON, "-m", "me3.bmo", cwd=INSTALL)
    run(PYTHON, __file__, "--check-runtime", cwd=INSTALL)


def prepare_native_runtime():
    """Expose the installed Microsoft runtime to native extensions in this venv."""
    probe = [PYTHON, "-c", "import onnxruntime, soxr, piper"]
    if subprocess.run(probe, capture_output=True).returncode == 0:
        return
    query = ("Get-AppxPackage -Name Microsoft.VCLibs.140.00.UWPDesktop | "
             "Where-Object Architecture -eq X64 | "
             "Sort-Object Version -Descending | Select-Object -First 1 -ExpandProperty InstallLocation")
    folder = Path(run("powershell.exe", "-NoProfile", "-Command", query,
                      capture_output=True, text=True).stdout.strip())
    if not folder.is_absolute() or not (folder / "msvcp140.dll").is_file():
        raise RuntimeError("Install the Microsoft Visual C++ x64 Redistributable, then rerun setup.")
    site = PYTHON.parents[1] / "Lib/site-packages"
    (site / "beemo_vclibs.pth").write_text(
        f"import os, sys; sys._beemo_dll_dir = os.add_dll_directory({str(folder)!r})\n",
        encoding="utf-8")
    run(*probe)


def check_runtime():
    sys.path.insert(0, str(INSTALL))
    from integrations.voicechat.window import FILES
    from me3.capture import SmartTurn
    from pipecat.audio.vad.silero import SileroVADAnalyzer

    missing = [name or "window.html" for name, path in FILES.items() if not path.is_file()]
    if missing:
        raise SystemExit("Missing Beemo assets: " + ", ".join(missing))
    SileroVADAnalyzer()
    SmartTurn()
    print("Frontend, Silero and SmartTurn ready.")


def selected_collection(reindex):
    env_path = CLIENT / os.environ.get("ME3_ENV_FILE", ".env")
    if "ME3_ENV_FILE" in os.environ and not env_path.is_file():
        raise FileNotFoundError("Selected ME3_ENV_FILE is missing.")
    if not env_path.exists():
        with env_path.open("x", encoding="utf-8") as stream:
            stream.write("ME3_FOREGROUND_PROFILE=pi-fast\nME3_FOREGROUND_PROVIDER=openai-codex\n"
                         "ME3_FOREGROUND_MODEL=gpt-6-luna\nME3_WORKER_PROVIDER=openai-codex\n"
                         "ME3_WORKER_MODEL=gpt-6.1-sol\nME3_LECTURE_SOURCE=.local/lecture-source\n"
                         "ME3_ASR_BACKEND=deepgram\nDEEPGRAM_API_KEY=\n")
    config = run(NODE, "--env-file=" + str(env_path), "-e",
                 "console.log(JSON.stringify([process.env.ME3_LECTURE_SOURCE,process.env.ME3_LECTURE_CACHE]))",
                 capture_output=True, text=True)
    source, cache = json.loads(config.stdout)
    if not source:
        return
    source = (CLIENT / source).resolve()
    if source == (CLIENT / ".local/lecture-source").resolve():
        run(PYTHON, CLIENT / "docs/evidence/2026-12-01-lecture/load.py", source)
    cache = CLIENT / (cache or ".local/windows-frontend/lecture-index")
    cmd = [PYTHON, "-m", "me3.files", "--cache", cache]
    status = subprocess.run([*cmd, "status", source], cwd=CLIENT, capture_output=True)
    if reindex or status.returncode:
        flags = [] if shutil.which("tesseract") else ["--no-ocr"]
        if flags and source == (CLIENT / ".local/lecture-source").resolve():
            run(PYTHON, __file__, "--index-example", source, cache)
            return
        if flags:
            print("Indexing native PDF text. Install English Tesseract and rerun with --reindex for OCR.")
        run(*cmd, "index", *flags, source)
    else:
        print(status.stdout.decode().strip())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-runtime", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--index-example", nargs=2, type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--install-rag-model", type=Path, metavar="DIRECTORY",
                        help="install and verify the pinned local MiniLM model, then exit")
    parser.add_argument("--setup-only", action="store_true")
    parser.add_argument("--legacy", action="store_true", help="Launch the previous Pi terminal")
    parser.add_argument("--reindex", action="store_true")
    args = parser.parse_args()
    if args.install_rag_model:
        sys.path.insert(0, str(CLIENT))
        from me3.rag_assets import install

        install(args.install_rag_model)
        print("Local MiniLM assets verified.")
        return
    if args.check_runtime:
        return check_runtime()
    if args.index_example:
        sys.path.insert(0, str(CLIENT))
        from me3.file_collection import build
        packed = (HERE / "assets/lecture-ocr.json.gz").read_bytes()
        if hashlib.sha256(packed).hexdigest() != "82977bd68f5752424e00b8364d171d70bc92aed5217a99f3c6455bdf253ecf41":
            raise ValueError("Bundled lecture OCR checksum mismatch")
        report = build(*args.index_example, ocr=False, saved_ocr=json.loads(gzip.decompress(packed)))
        print(json.dumps(report, indent=2))
        return
    prepare(legacy=args.legacy)
    selected_collection(args.reindex)
    target = CLIENT / ".local/bmod-target"
    if not args.legacy:
        run("cargo", "build", "--locked", "--release", "-p", "bmod", "--target-dir", target)
    if not args.setup_only:
        if args.legacy:
            run(NODE, INSTALL / "Launch-Beemo.mjs", cwd=INSTALL)
        else:
            run(target / "release/bmod.exe", "window")


if __name__ == "__main__":
    main()
