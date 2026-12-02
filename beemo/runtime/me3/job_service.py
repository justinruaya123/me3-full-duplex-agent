"""Authenticated loopback requests to one local job owner per chat."""
import asyncio
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

LIMIT = 524288
IDLE_SECONDS = 20


def chat_dir(runtime, session):
    return Path(runtime) / ".local/voice-worker/chats" / hashlib.sha256(session.encode()).hexdigest()


@contextmanager
def exclusive(path):
    """A process death releases this lock before a successor recovers SQLite."""
    with path.open("a+b") as stream:
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


async def request(runtime, session, message, env=None):
    directory = chat_dir(runtime, session)
    if message.get("op") == "submit" and message.get("kind") == "lecture_site":
        config = env if env is not None else os.environ
        message = {**message, "slides": {k: config[k] for k in ("ME3_LECTURE_SOURCE", "ME3_LECTURE_CACHE")}}
    endpoint = directory / "endpoint.json"
    started = False
    async with asyncio.timeout(18):
        while True:
            try:
                address = json.loads(endpoint.read_bytes())
                reader, writer = await asyncio.open_connection("127.0.0.1", address["port"], limit=LIMIT)
            except (FileNotFoundError, ConnectionError, OSError):
                if not started:
                    windows = os.name == "nt"
                    subprocess.Popen(
                        [sys.executable, "-m", "me3.voicechat_jobs", session, "--service"],
                        cwd=runtime, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, start_new_session=not windows,
                        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP if windows else 0,
                    )
                    # Popen owns no client pipes; the service has an independent lifetime.
                    started = True
                await asyncio.sleep(.075)
                continue
            try:
                wire = json.dumps({"token": address["token"], "request": message}).encode()
                if len(wire) > 131072:
                    raise ValueError("Oversized job request")
                writer.write(wire + b"\n")
                await writer.drain()
                result = json.loads(await reader.readline())
                if "error" in result:
                    raise ValueError(result["error"])
                return result["result"]
            finally:
                writer.close()
                await writer.wait_closed()


async def serve(directory, factory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with exclusive(directory / "service.lock") as owner:
        if not owner:
            return
        jobs = factory()
        token = secrets.token_urlsafe(32)
        active = 0
        last = time.monotonic()
        async def handle(reader, writer):
            nonlocal active, last
            active += 1
            try:
                async with asyncio.timeout(8):
                    record = json.loads(await reader.readline())
                    if not hmac.compare_digest(record.get("token", ""), token):
                        return
                    last = time.monotonic()
                    try:
                        result = {"result": jobs.dispatch(record["request"])}
                    except (KeyError, ValueError, RuntimeError, PermissionError) as exc:
                        result = {"error": str(exc)[:300]}
                    writer.write(json.dumps(result).encode() + b"\n")
                    await writer.drain()
            except (ValueError, TypeError, ConnectionError, TimeoutError):
                pass
            finally:
                active -= 1
                writer.close()
        path = directory / "endpoint.json"
        try:
            async with await asyncio.start_server(handle, "127.0.0.1", 0, limit=131073) as server:
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(dict(port=server.sockets[0].getsockname()[1], token=token)))
                tmp.chmod(0o600)
                tmp.replace(path)
                while True:
                    if jobs.has_active_jobs() or active:
                        last = time.monotonic()
                    elif time.monotonic() - last >= IDLE_SECONDS:
                        break
                    await asyncio.sleep(.25)
        finally:
            path.unlink(missing_ok=True)
            await jobs.close()
