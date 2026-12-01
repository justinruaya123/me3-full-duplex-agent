"""Start the self-contained Windows testing runtime from its extracted folder."""
from getpass import getpass
import json
import os
from pathlib import Path
import subprocess
import sys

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


def check():
    from me3.file_collection import open_collection
    from playwright.sync_api import sync_playwright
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
    with sync_playwright() as pw:
        browser = pw.chromium.launch(chromium_sandbox=True)
        try:
            page = browser.new_page(offline=True)
            page.set_content("<p>Beemo offline check</p>")
            assert page.locator("p").inner_text() == "Beemo offline check"
        finally:
            browser.close()
    print("Offline checks passed: bundled Pi, Rust, Beemo frontend, Silero, SmartTurn, slide retrieval and Chromium.")


def main():
    profile = configure()
    args = sys.argv[1:] or ["window"]
    mode = args[0]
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
