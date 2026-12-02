"""One local window around the project's real Pi TUI, with read-only side panels."""
import asyncio
import errno
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import webbrowser
import zipfile

from aiohttp import WSMsgType, web

from me3.deepgram import configured_key
from me3.microphones import list_devices, read_choice, resolve_choice, save_choice
from .face_assets import face_manifest
from .theme.appearance import appearance, read_appearance, TOKENS

if os.name == "nt":
    import msvcrt
    from winpty import PtyProcess
else:
    import fcntl
    from ptyprocess import PtyProcessUnicode as PtyProcess

HERE = Path(__file__).resolve().parent
LOCAL = HERE.parents[1] / ".local"
ASSETS = LOCAL / "openintelligentui-renderer/node_modules/@xterm"
FILES = {"": HERE / "window.html", "face.mjs": HERE / "face.mjs", "window.js": HERE / "window.js",
         "window.css": HERE / "window.css", "xterm.js": ASSETS / "xterm/lib/xterm.js",
         "fit.js": ASSETS / "addon-fit/lib/addon-fit.js", "xterm.css": ASSETS / "xterm/css/xterm.css"}
THEME = HERE / "theme"
FILES.update({name: THEME / name for name in ("readable.css", "display.mjs", "design.tokens.json")})
FILES.update({p.name: p for p in (THEME / "fonts").glob("*.ttf")})
FILES.update({name: HERE / name for name in ("files.mjs", "files.css")})


def speech_status(frontend=None):
    if (frontend or os.getenv("ME4_FRONTEND")) == "live":
        configured = bool(os.getenv("OPENAI_API_KEY", "").strip())
        message = "Set OPENAI_API_KEY for the selected Live voice profile."
    elif os.getenv("ME3_ASR_BACKEND") == "deepgram":
        configured = bool(configured_key())
        message = "Add DEEPGRAM_API_KEY to the project's .env, then click Mic off to try again."
    else:
        configured = bool(os.getenv("ME3_PARAKEET_URL") and os.getenv("ME3_ASR_TOKEN"))
        message = "Set ME3_PARAKEET_URL and ME3_ASR_TOKEN in the project's .env."
    return {"configured": configured, "message": "" if configured else message}


def website_download(name, folder, chats):
    match = re.fullmatch(r"website-([a-f0-9]{32})-([1-9][0-9]*)\.zip", name)
    if not match:
        return None
    try:
        jobs = json.loads((folder / "agents.json").read_bytes())
    except FileNotFoundError:
        return None
    for job in jobs:
        if (job.get("id") != match[1] or str(job.get("revision")) != match[2]
                or job.get("kind") != "website" or job.get("status") != "completed"):
            continue
        archive = Path(job.get("archive") or "")
        if not archive.is_absolute() or not archive.is_relative_to(chats):
            continue
        relative = archive.relative_to(chats)
        if (relative.parts[1:] == ("jobs", match[1], "revision-" + match[2], "website.zip")
                and archive.resolve() == chats.resolve() / relative and archive.is_file()):
            return archive
    return None


def website_asset(name, folder, chats):
    """Serve members from the same completed revision offered for download."""
    match = re.fullmatch(r"site/([a-f0-9]{32})/([1-9][0-9]*)/(.{1,128})", name)
    if not match:
        return None
    member = match[3]
    if "\\" in member or any(not p or p.startswith(".") for p in member.split("/")):
        return None
    archive = website_download(f"website-{match[1]}-{match[2]}.zip", folder, chats)
    if archive:
        try:
            with zipfile.ZipFile(archive) as bundle:
                info = bundle.getinfo(member)
                if not info.is_dir() and info.file_size <= 2_097_152:
                    return bundle.read(info)
        except (OSError, KeyError, zipfile.BadZipFile):
            pass
    return None


def open_window(url, profile):
    if os.environ.get("ME3_BMO_NO_BROWSER") == "1":
        return
    if sys.platform == "darwin":
        browser = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        browser = str(browser) if browser.is_file() else None
        if browser and activate_mac_window(browser, profile, url):
            return
    else:
        locations = (
            Path(os.environ["ProgramFiles"]) / "Google/Chrome/Application/chrome.exe",
            Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe",
        )
        browser = next((str(path) for path in locations if path.is_file()), None)
        browser = browser or shutil.which("chrome") or shutil.which("msedge")
    if browser:
        subprocess.Popen([browser, "--app=" + url, "--user-data-dir=" + str(profile),
                          "--no-first-run", "--no-default-browser-check"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif not webbrowser.open(url):
        raise OSError("Could not open Beemo in a graphical browser.")


def activate_mac_window(browser, profile, url):
    listing = subprocess.run(["/bin/ps", "-wwaxo", "pid=,args="],
                             capture_output=True, text=True)
    for line in listing.stdout.splitlines():
        pid, _, command = line.strip().partition(" ")
        if (command.startswith(browser + " ") and f" --app={url} " in command
                and f" --user-data-dir={profile} " in command):
            result = subprocess.run(
                ["/usr/bin/osascript", "-l", "JavaScript", "-e",
                 "function run(args) { ObjC.import('AppKit'); "
                 "const app = $.NSRunningApplication.runningApplicationWithProcessIdentifier(Number(args[0])); "
                 "if (!app.activateWithOptions(3)) throw Error('Beemo activation failed'); }", pid],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return result.returncode == 0
    return False


async def serve(argv, folder, lock):
    loop = asyncio.get_running_loop()
    stopped = asyncio.Event()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    host = "127.0.0.1:" + str(sock.getsockname()[1])
    origin = "http://" + host
    prefix = "/" + secrets.token_urlsafe(24) + "/"
    url = origin + prefix
    assets = face_manifest()
    images = {name: HERE / "faces" / name for group in assets.values() for name in group}
    prefs_path = LOCAL / "window-appearance.json"
    saved_mic = LOCAL / "window-microphone.json"
    session_mic = folder / "microphone.json"
    child = None
    connected = False
    idle = None
    history = bytearray()
    file_slots = asyncio.Semaphore(3)
    reader_locks = {op: asyncio.Lock() for op in ("branch", "preview")}
    file_readers = {}

    async def close_file_reader(op):
        process = file_readers.pop(op, None)
        if process is not None:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
            await process.communicate()

    async def read_file_metadata(args):
        op = args[0]
        async with reader_locks[op]:
            try:
                async with asyncio.timeout(12):
                    process = file_readers.get(op)
                    if process is None or process.returncode is not None:
                        await close_file_reader(op)
                        process = await asyncio.create_subprocess_exec(
                            os.environ["ME3_LECTURE_PYTHON"], "-m", "me3.lecture_view", "--serve",
                            cwd=os.environ["ME3_CLIENT_HOME"],
                            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                            stderr=asyncio.subprocess.DEVNULL, limit=1_048_576,
                        )
                        file_readers[op] = process
                    process.stdin.write(json.dumps(args).encode("utf-8") + b"\n")
                    await process.stdin.drain()
                    data = await process.stdout.readline()
                    if not data.endswith(b"\n"):
                        raise ValueError("Files worker stopped before replying")
            except asyncio.CancelledError:
                await close_file_reader(op)
                raise
            except (OSError, ValueError):
                await close_file_reader(op)
                data = b"null\n"
        if data == b"null\n":
            raise web.HTTPConflict(text="The selected index or page is unavailable.")
        return data

    async def file_query(args):
        async with file_slots:
            if args[0] != "image":
                return await read_file_metadata(args)
            process = await asyncio.create_subprocess_exec(
                os.environ["ME3_LECTURE_PYTHON"], "-m", "me3.lecture_view", "--", *args,
                cwd=os.environ["ME3_CLIENT_HOME"], stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL)
            try:
                data, _ = await asyncio.wait_for(process.communicate(), 12)
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
            if process.returncode:
                raise web.HTTPConflict(text="The selected index or page is unavailable.")
            return data
    headers = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
               "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
               "Content-Security-Policy": "default-src 'none'; script-src 'self'; "
               "style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src 'self'; "
               "img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}

    async def handle(req):
        nonlocal child, connected, idle
        if req.host != host:
            raise web.HTTPNotFound()
        name = req.match_info.get("name", "")
        if name in {"branch.json", "file-preview.json", "context-page.jpg"}:
            if not os.getenv("ME3_LECTURE_SOURCE") or not os.getenv("ME3_LECTURE_EXTENSION"):
                raise web.HTTPNotFound(text="No collection attached.")
            if name != "context-page.jpg":
                op = "branch" if name == "branch.json" else "preview"
                data = await file_query([op, req.query.get("path", ""), req.query.get("after", "")])
                return web.Response(body=data, content_type="application/json", headers=headers)
            digest = req.query.get("image", "")
            try:
                receipt = json.loads((folder / "files.json").read_bytes())
            except FileNotFoundError:
                raise web.HTTPNotFound()
            if re.fullmatch("[0-9a-f]{64}", digest):
                for packet in receipt.get("packets", []):
                    for item in packet["items"]:
                        if item.get("image_sha256") == digest:
                            data = await file_query(["image", item["file"], str(item["page"]), digest])
                            return web.Response(body=data, content_type="image/jpeg", headers=headers)
            raise web.HTTPNotFound()
        if name.startswith("site/"):
            body = website_asset(name, folder, LOCAL / "voice-worker/chats")
            if body is None:
                raise web.HTTPNotFound()
            security = {**headers, "X-Frame-Options": "SAMEORIGIN",
                        "Content-Security-Policy": "sandbox; default-src 'none'; "
                        "style-src 'self' 'unsafe-inline'; img-src 'self'; "
                        "base-uri 'none'; form-action 'none'; frame-ancestors 'self'"}
            if req.query.get("download") == "1" and name.endswith("/index.html"):
                security["Content-Disposition"] = 'attachment; filename="index.html"'
            return web.Response(body=body, headers=security,
                                content_type=mimetypes.guess_type(name)[0] or "application/octet-stream")
        if name.startswith("website-"):
            archive = website_download(name, folder, LOCAL / "voice-worker/chats")
            if archive is None:
                raise web.HTTPNotFound()
            return web.FileResponse(archive, headers={**headers, "Content-Type": "application/zip",
                                    "Content-Disposition": 'attachment; filename="website.zip"'})
        if name == "speech-config.json":
            try:
                state = json.loads((folder / "voice.json").read_bytes()) if os.getenv("BMOD_BIN") else {}
            except FileNotFoundError:
                state = {}
            return web.json_response(speech_status(state.get("frontend")), headers=headers)
        if name == "display.json":
            try:
                devices = await asyncio.to_thread(list_devices)
                mic_status = "" if devices else "No compatible microphone is available."
            except (ImportError, OSError, ValueError):
                devices = []
                mic_status = "Could not list microphones. Check Windows audio settings."
            return web.json_response({"appearance": read_appearance(prefs_path), "faces": assets,
                                      "me4": bool(os.getenv("BMOD_BIN")),
                                      "tokens": TOKENS, "speech": speech_status(), "microphone": {
                                          "choices": [{"key": device.key, "label": device.label} for device in devices],
                                          "saved": read_choice(saved_mic), "selected": read_choice(session_mic),
                                          "status": mic_status,
                                      }}, headers=headers)
        if name in images:
            return web.FileResponse(images[name], headers={**headers, "Cache-Control": "private, max-age=86400"})
        if name in FILES:
            return web.FileResponse(FILES[name], headers={**headers, "Access-Control-Allow-Origin": "*"}
                                    if name.endswith(".ttf") else headers)
        if name != "stream" or req.headers.get("Origin") != origin or connected:
            raise web.HTTPForbidden()
        ws = web.WebSocketResponse(max_msg_size=16384, heartbeat=10)
        await ws.prepare(req)
        connected = True
        idle.cancel()
        async def output():
            nonlocal child
            versions = {}
            cache = os.getenv("ME3_LECTURE_CACHE")
            checked_at = 0
            if history:
                await ws.send_bytes(bytes(history))
            while True:
                chunk = None
                if child and select.select([child.fileobj], [], [], 0)[0]:
                    try:
                        chunk = (child.fileobj.recv(32768) if os.name == "nt"
                                 else os.read(child.fileobj.fileno(), 32768))
                    except OSError:
                        chunk = b""
                if chunk == b"" or (child and not child.isalive()):
                    stopped.set()
                    return
                if chunk:
                    history.extend(chunk)
                    del history[:-65536]
                    await ws.send_bytes(chunk)
                if cache and loop.time() >= checked_at:
                    checked_at = loop.time() + 1
                    try:
                        generation = Path(cache).stat().st_mtime_ns
                    except FileNotFoundError:
                        generation = 0
                    if generation != versions.get("collection"):
                        await ws.send_json({"panel":"collection", "data":str(generation)})
                        versions["collection"] = generation
                for panel in ("voice", "canvas", "agents", "files", "files-index", "focus"):
                    path = folder / (panel + ".json")
                    try:
                        version = path.stat().st_mtime_ns
                        if versions.get(panel) != version:
                            await ws.send_json({"panel": panel, "version": str(version),
                                                "data": json.loads(path.read_bytes())})
                            versions[panel] = version
                    except FileNotFoundError:
                        pass
                await asyncio.sleep(.03 if chunk else .08)

        writer = asyncio.create_task(output())
        try:
            async for msg in ws:
                if msg.type == WSMsgType.BINARY and child:
                    await asyncio.to_thread(child.write, msg.data.decode("utf-8"))
                elif msg.type == WSMsgType.TEXT:
                    size = json.loads(msg.data)
                    if isinstance(size, dict) and "microphone" in size:
                        try:
                            key, remember = size["microphone"], size.get("remember")
                            if not isinstance(key, str) or len(key) != 64 or type(remember) is not bool:
                                raise ValueError("Choose an available microphone.")
                            resolve_choice(key, await asyncio.to_thread(list_devices))
                            save_choice(saved_mic, key if remember else None)
                            save_choice(session_mic, key)
                        except (ImportError, OSError, ValueError) as exc:
                            message = str(exc) if isinstance(exc, ValueError) else "Could not save the microphone selection."
                            await ws.send_json({"panel": "microphone_error", "data": message})
                        else:
                            await ws.send_json({"panel": "microphone_selected", "data": key})
                        continue
                    if isinstance(size, dict) and "appearance" in size:
                        try:
                            prefs = appearance(size["appearance"])
                            temp = prefs_path.with_suffix(".tmp")
                            temp.write_text(json.dumps(prefs))
                            temp.replace(prefs_path)
                        except (ValueError, OSError):
                            await ws.send_json({"panel": "preference_error", "data": "Could not save display settings."})
                        continue
                    cols, rows = int(size["cols"]), int(size["rows"])
                    if not (2 <= cols <= 500 and 2 <= rows <= 250):
                        break
                    if child is None:
                        env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor",
                                   ME3_WINDOW_DIR=str(folder))
                        child = PtyProcess.spawn(argv, env=env, dimensions=(rows, cols))
                    else:
                        child.setwinsize(rows, cols)
        finally:
            writer.cancel()
            await asyncio.gather(writer, return_exceptions=True)
            connected = False
            idle = loop.call_later(15, stopped.set)
        return ws

    app = web.Application()
    app.router.add_get(prefix, handle)
    app.router.add_get(prefix + "{name:site/.+}", handle)
    app.router.add_get(prefix + "{name}", handle)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    await web.SockSite(runner, sock).start()
    idle = loop.call_later(90, stopped.set)
    try:
        lock.seek(0)
        lock.truncate()
        lock.write(url)
        lock.flush()
        open_window(url, LOCAL / "pi-window-browser")
        print("Beemo window listening on loopback.", flush=True)
        await stopped.wait()
    finally:
        idle.cancel()
        try:
            if child:
                await asyncio.to_thread(child.close, True)
        finally:
            try:
                await runner.cleanup()
            finally:
                await asyncio.gather(*(close_file_reader(op) for op in reader_locks))


def main():
    LOCAL.mkdir(exist_ok=True, mode=0o700)
    path = LOCAL / "pi-window.lock"
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), "r+") as lock:
        # Keep the byte lock beyond the URL so another launcher can read it.
        lock.seek(4096)
        try:
            if os.name == "nt":
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.lockf(lock, fcntl.LOCK_EX | fcntl.LOCK_NB, 1, 4096)
        except OSError as exc:
            if exc.errno not in {errno.EACCES, errno.EAGAIN}:
                raise
            lock.seek(0)
            url = os.read(lock.fileno(), 256).decode("ascii").strip()
            if url:
                open_window(url, LOCAL / "pi-window-browser")
            return
        with tempfile.TemporaryDirectory(prefix="me3-window-") as folder:
            asyncio.run(serve(sys.argv[1:], Path(folder), lock))


if __name__ == "__main__":
    main()
