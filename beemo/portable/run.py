"""Start the self-contained Windows testing runtime from its extracted folder."""
import asyncio
from getpass import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from dotenv import dotenv_values, set_key

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / ".local"
RUNTIME = LOCAL / "bmo-windows"
NODE = LOCAL / "windows-frontend/node_modules/node/bin/node.exe"
PI = RUNTIME / "integrations/voicechat/node_modules/@earendil-works/pi-coding-agent/dist/cli.js"
BMOD = LOCAL / "bmod-target/release/bmod.exe"
CONFIG = ROOT / ".env"
DEFAULTS = """ME3_FOREGROUND_PROFILE=pi-fast
ME3_FOREGROUND_PROVIDER=openai-codex
ME3_FOREGROUND_MODEL=gpt-6-luna
ME3_WORKER_PROVIDER=openai-codex
ME3_WORKER_MODEL=gpt-6.1-sol
ME3_HARNESS=pi
ME3_ASR_BACKEND=deepgram
ME3_VOICE_TTS=bmo
ME3_LECTURE_SOURCE=.local/lecture-source
DEEPGRAM_API_KEY=
"""


def command(*args, cwd=ROOT, **kwargs):
    return subprocess.run(args, cwd=cwd, check=True, **kwargs)


def configure():
    os.chdir(ROOT)
    try:
        with CONFIG.open("x", encoding="utf8") as stream:
            stream.write(DEFAULTS)
    except FileExistsError:
        pass
    profile = Path(os.getenv("PI_CODING_AGENT_DIR") or LOCAL / "pi").resolve()
    profile.mkdir(parents=True, exist_ok=True)
    for key, value in {
        "ME3_CLIENT_HOME": ROOT, "ME3_ENV_FILE": CONFIG, "ME4_BEEMO_RUNTIME": RUNTIME,
        "ME3_PYTHON": sys.executable, "ME3_NODE": NODE, "ME3_PI_BIN": PI,
        "PI_CODING_AGENT_DIR": profile, "PLAYWRIGHT_BROWSERS_PATH": LOCAL / "browsers",
    }.items():
        os.environ[key] = str(value)
    os.environ.pop("PYTHONPATH", None)
    os.environ["PYTHONNOUSERSITE"] = "1"
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PATH"] = os.pathsep.join((str(NODE.parent), str(Path(sys.executable).parent), os.environ["PATH"]))
    return profile


def index():
    from me3.file_collection import open_collection
    config = dotenv_values(CONFIG, interpolate=False)
    source = (ROOT / (config.get("ME3_LECTURE_SOURCE") or ".local/lecture-source")).resolve()
    cache = (ROOT / (config.get("ME3_LECTURE_CACHE") or ".local/windows-frontend/lecture-index")).resolve()
    try:
        with open_collection(source, cache) as collection:
            collection.current()
            return source, cache
    except ValueError as exc:
        if "Run index for this source first" not in str(exc):
            raise
    if source == (LOCAL / "lecture-source").resolve():
        command(sys.executable, ROOT / "beemo/setup.py", "--index-example", source, cache)
    else:
        command(sys.executable, "-m", "me3.files", "--cache", cache, "index", "--no-ocr", source)
    return source, cache


def voice(prompt):
    if prompt and not (os.getenv("DEEPGRAM_API_KEY") or dotenv_values(CONFIG).get("DEEPGRAM_API_KEY")):
        key = getpass("Deepgram API key (Enter for typed testing): ").strip()
        if key:
            set_key(str(CONFIG), "DEEPGRAM_API_KEY", key)
    command(sys.executable, "-m", "me3.bmo", cwd=RUNTIME)


def login():
    print("In Pi, enter /login and select OpenAI Codex. After signing in, enter /quit.", flush=True)
    command(NODE, PI, "--no-session", "--no-tools", "--no-extensions", "--no-skills", "--no-context-files")


def check_website():
    # The installed website worker has its own me3 package, just as it does in a live job.
    sys.path.insert(0, str(RUNTIME))
    from me3.website import BUNDLE_PREFIX, prepare_website
    html = ('<meta name="viewport" content="width=device-width"><p id="ok"></p>'
            '<script>document.getElementById("ok").textContent="Ready"</script>')
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        asyncio.run(prepare_website(BUNDLE_PREFIX + json.dumps({"files": {"index.html": html}}),
                                    work, lambda: True))
        receipt = json.loads((work / "verification.json").read_bytes())
        if not receipt["passed"] or set(receipt["browser"]["viewports"]) != {"desktop", "mobile"}:
            raise RuntimeError("Packaged website verification failed")


def check():
    from me3.file_collection import open_collection
    source, cache = index()
    with open_collection(source, cache) as collection:
        hits = collection.search_pages("scaled dot product Transformer attention")
        if not hits or not any(h.get("page") for h in hits):
            raise ValueError("The lecture search did not return a cited page")
    command(sys.executable, ROOT / "beemo/setup.py", "--check-runtime", cwd=RUNTIME)
    command(NODE, PI, "--version")
    # Exercise the actual executable and validate a complete local browser launch.
    frame = command(BMOD, "--stdio", input=b'{"kind":"typed","text":"Hello"}\n', capture_output=True)
    if json.loads(frame.stdout).get("op") != "answer":
        raise RuntimeError("Rust session did not accept the test turn")
    command(sys.executable, __file__, "--check-website")
    print("Offline checks passed: bundled Pi, Rust, Beemo frontend, Silero, SmartTurn, slide retrieval and Chromium.")


def main():
    profile = configure()
    args = sys.argv[1:] or ["window"]
    mode = args[0]
    if mode == "--check-website":
        return check_website()
    if mode == "check":
        return check()
    if mode == "login":
        return login()
    if mode == "voice":
        return voice(True)
    if mode not in {"window", "console", "ask", "doctor"}:
        raise ValueError("Use window, console, ask, doctor, check, login or voice")
    if mode in {"window", "console", "doctor"}:
        voice(mode == "window")
    index()
    if mode == "window" and not (profile / "auth.json").exists():
        login()
    command(BMOD, *args)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
