"""One warm local retrieval process, one replaceable pending phase, no durable jobs."""

import asyncio
from contextlib import contextmanager, suppress
from dataclasses import dataclass
import importlib
import json
import math
import os
from pathlib import Path
import signal
import sqlite3
import sys
import threading
import time

from me3.rag_config import RagConfig
from me3.rag_control import CancelSignal, controlled

# Image bytes use a separate private pipe. Nothing over this size can reach the actor.
REQUEST_LIMIT = 128 * 1024
RESULT_LIMIT = 6 * 1024 * 1024
CLEANUP_GRACE = 0.05


class RetrievalBudget:
    def __init__(self, milliseconds):
        self.remaining = milliseconds / 1000

    @contextmanager
    def phase(self):
        start = time.monotonic()
        if self.remaining <= 0:
            raise TimeoutError("Local retrieval budget exhausted")
        try:
            yield start + self.remaining
        finally:
            self.remaining -= time.monotonic() - start
        if self.remaining < 0:
            raise TimeoutError("Local retrieval budget exhausted")


class IntakePriority:
    """Voice activity and foreground reasoning pause the next intake batch."""

    def __init__(self):
        self._count = 0
        self._voice = False
        self._worker = None

    def _update(self):
        paused = bool(self._count or self._voice)
        if self._worker is not None:
            self._worker.set_paused(paused)

    def attach(self, worker):
        self._worker = worker
        self._update()

    def set_voice(self, active):
        self._voice = active
        self._update()

    @contextmanager
    def foreground(self):
        self._count += 1
        self._update()
        try:
            yield
        finally:
            self._count -= 1
            self._update()


def _encode(record, limit):
    data = json.dumps(record, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode() + b"\n"
    if len(data) > limit:
        raise ValueError("Local retrieval frame exceeds its byte limit")
    return data


@dataclass
class _Phase:
    submitted_ns: int
    key: object
    serial: int
    wire: bytes
    deadline: float
    reply: asyncio.Future
    revoke: asyncio.Event


class RetrievalExecutor:
    def __init__(self, *, model_directory=None, config=None, on_started=None):
        self._config = config or RagConfig.from_env(os.environ)
        self._on_started = on_started
        self._model_directory = str(model_directory) if model_directory else None
        self._closing = asyncio.Event()
        self.warm = False
        self._serial = 0
        self._pending = self._active = self._driver = self._process = None
        self._start_lock = asyncio.Lock()
        self._closed = self._paused = False
        self.started = asyncio.Event()

    @property
    def pid(self):
        return self._process.pid if self._process is not None else None

    @property
    def pending_count(self):
        return int(self._pending is not None)

    async def start(self):
        async with self._start_lock:
            if self._closed:
                raise RuntimeError("Retrieval executor is closed")
            if self._process is not None:
                return
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "integrations.me4.rag_execution",
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL, limit=RESULT_LIMIT,
                start_new_session=os.name == "posix", env=_worker_env(self._config),
            )
            self._process = process
            read = asyncio.create_task(process.stdout.readline())
            closing = asyncio.create_task(self._closing.wait())
            try:
                process.stdin.write(_encode({"model": self._model_directory}, REQUEST_LIMIT))
                done, _ = await asyncio.wait((read, closing), timeout=30,
                                             return_when=asyncio.FIRST_COMPLETED)
                if read not in done:
                    raise RuntimeError("Local retrieval worker startup interrupted")
                reply = json.loads(read.result())
                if reply.get("ready") is not True:
                    raise RuntimeError("Local retrieval worker unavailable")
                self.warm = reply["warm"]
            except BaseException:
                read.cancel()
                await asyncio.gather(read, return_exceptions=True)
                await self._retire()
                raise
            finally:
                closing.cancel()
                await asyncio.gather(closing, return_exceptions=True)

    def submit(self, key, deadline, fn, *args, **kwargs):
        if self._closed:
            raise RuntimeError("Retrieval executor is closed")
        if not math.isfinite(deadline):
            raise ValueError("Local retrieval needs a finite deadline")
        if "<" in fn.__qualname__ or "." in fn.__qualname__:
            raise ValueError("Local retrieval needs a module-level operation")
        self._serial += 1
        data = _encode({"id": self._serial, "key": key, "deadline": deadline,
                        "module": fn.__module__, "function": fn.__name__,
                        "args": args, "kwargs": kwargs}, REQUEST_LIMIT)
        self.revoke()
        loop = asyncio.get_running_loop()
        phase = _Phase(time.monotonic_ns(), key, self._serial, data, deadline, loop.create_future(), asyncio.Event())
        self._pending = phase

        def expire():
            if not phase.reply.done():
                phase.reply.set_exception(TimeoutError("Local retrieval deadline expired"))
                phase.revoke.set()
            if self._pending is phase:
                self._pending = None

        # Start the timer at admission, including the pending slot and interpreter startup.
        timer = loop.call_later(max(0., deadline - time.monotonic()), expire)

        def completed(future):
            timer.cancel()
            if future.cancelled():
                phase.revoke.set()

        phase.reply.add_done_callback(completed)
        if self._driver is None:
            self._driver = loop.create_task(self._drain())
        return phase.reply

    async def run(self, key, deadline, fn, *args, **kwargs):
        return await self.submit(key, deadline, fn, *args, **kwargs)

    def revoke(self):
        for phase in (self._active, self._pending):
            if phase:
                phase.revoke.set()
                phase.reply.cancel()
        self._pending = None

    def _send_control(self, frame):
        if self._process and self._process.returncode is None:
            with suppress(BrokenPipeError, ConnectionResetError):
                self._process.stdin.write(_encode(frame, REQUEST_LIMIT))

    def set_paused(self, paused):
        if paused == self._paused:
            return
        self._paused = paused
        if self._active:
            self._send_control({"pause": paused})

    async def _retire(self):
        self.warm = False
        process, self._process = self._process, None
        if process is None:
            return
        if process.returncode is None:
            if os.name == "posix":
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
            elif os.name == "nt":
                # Include a live Tesseract child of the background intake worker.
                try:
                    tree = await asyncio.create_subprocess_exec(
                        "taskkill", "/PID", str(process.pid), "/T", "/F",
                        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                    try:
                        await asyncio.wait_for(tree.wait(), 2)
                    except TimeoutError:
                        with suppress(ProcessLookupError):
                            tree.kill()
                        await tree.wait()
                except OSError:
                    pass
                finally:
                    if process.returncode is None:
                        with suppress(ProcessLookupError):
                            process.kill()
        process.stdin.close()
        # Drain a partial image response even if it exceeded the asyncio pipe high-water mark.
        while await process.stdout.read(64 * 1024):
            pass
        await process.wait()

    async def _receive(self, phase):
        process = self._process
        self._send_control({"pause": self._paused})
        process.stdin.write(phase.wire)
        await process.stdin.drain()
        first = await process.stdout.readline()
        if json.loads(first) != {"started": phase.serial}:
            raise RuntimeError("Local retrieval worker protocol failed")
        if self._on_started and not phase.reply.done():
            self._on_started(phase.key, time.monotonic_ns() - phase.submitted_ns)
        self.started.set()
        response = json.loads(await process.stdout.readline())
        if response["id"] != phase.serial:
            raise RuntimeError("Local retrieval response crossed phase boundary")
        return response

    async def _execute(self, phase):
        await self.start()
        if phase.reply.done():
            return
        if time.monotonic() >= phase.deadline:
            phase.reply.set_exception(TimeoutError("Local retrieval deadline expired"))
            return
        read = asyncio.create_task(self._receive(phase))
        revoked = asyncio.create_task(phase.revoke.wait())
        try:
            await asyncio.wait((read, revoked), return_when=asyncio.FIRST_COMPLETED,
                               timeout=max(0., phase.deadline - time.monotonic()))
            if (not read.done() or phase.reply.done() or phase.revoke.is_set()
                    or time.monotonic() >= phase.deadline):
                if not phase.reply.done():
                    phase.reply.set_exception(TimeoutError("Local retrieval deadline expired"))
                self._send_control({"cancel": phase.serial})
                try:
                    async with asyncio.timeout(CLEANUP_GRACE):
                        await read
                except (TimeoutError, ValueError, OSError, RuntimeError):
                    await self._retire()
                return
            response = read.result()
            if error := response.get("error"):
                kind = {"TimeoutError": TimeoutError, "ValueError": ValueError,
                        "FileNotFoundError": FileNotFoundError, "ImportError": ImportError,
                        "ModuleNotFoundError": ImportError, "OperationalError": sqlite3.OperationalError
                        }.get(error, RuntimeError)
                phase.reply.set_exception(kind(response.get("message", "Local retrieval failed")))
            else:
                phase.reply.set_result(response["value"])
        finally:
            revoked.cancel()
            await asyncio.gather(revoked, return_exceptions=True)

    async def _drain(self):
        try:
            while self._pending:
                phase, self._pending = self._pending, None
                self._active = phase
                self.started.clear()
                try:
                    await self._execute(phase)
                except (OSError, ValueError, RuntimeError, KeyError) as exc:
                    if not phase.reply.done():
                        phase.reply.set_exception(exc)
                    await self._retire()
                finally:
                    self._active = None
        finally:
            self._driver = None

    async def close(self):
        self._closed = True
        self._closing.set()
        self.revoke()
        if self._driver:
            await self._driver
        async with self._start_lock:
            await self._retire()


def _worker_env(config):
    keep = {"PATH", "HOME", "TEMP", "TMP", "TMPDIR", "SYSTEMROOT", "WINDIR", "LANG",
            "USERPROFILE", "LOCALAPPDATA", "APPDATA", "PYTHONUTF8", "TESSDATA_PREFIX",
            "ME3_OCR_TIMEOUT_SECONDS"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env["ME4_RAG_ONNX_THREADS"] = str(config.onnx_threads)
    env.update(TOKENIZERS_PARALLELISM="false", OPENBLAS_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    return env


def warm_model(directory):
    from me3.local_file_embeddings import local_embedder

    model = local_embedder(Path(directory))
    vector, = model.embed(["document"])
    return len(vector) == model.DIMENSIONS


def rag_doctor(env):
    from me3.file_collection import open_collection
    from me3.file_parents import _check_index, encoder_fingerprint
    from me3.local_file_embeddings import LocalEmbedder
    from me3.rag_assets import manifest, verify

    config = RagConfig.from_env(env)
    lock = manifest()
    report = {
        "ready": False, "warm": False, "warm_scope": "fresh doctor process",
        "model": lock["id"], "revision": lock["revision"],
        "sha256": {asset["name"]: asset["sha256"] for asset in lock["files"]},
        "encoder_fingerprint": encoder_fingerprint(LocalEmbedder),
        "dimensions": LocalEmbedder.DIMENSIONS, "tokenizer_limit": LocalEmbedder.max_tokens,
        "provider": "CPUExecutionProvider", "runtime_available": False,
        "onnx_threads": config.onnx_threads, "sequential": True, "spinning": config.onnx_spinning,
        "embedding_batch": config.embedding_batch, "ocr_workers": config.ocr_workers,
        "text_deadline_ms": config.text_deadline_ms, "visual_deadline_ms": config.visual_deadline_ms,
        "sqlite": sqlite3.sqlite_version, "assets": "missing", "index": "not_configured",
    }
    try:
        import onnxruntime
        from tokenizers import Tokenizer

        onnxruntime.disable_telemetry_events()
        report["runtime_available"] = (
            callable(Tokenizer.from_file)
            and report["provider"] in onnxruntime.get_available_providers())
    except (ImportError, OSError):
        pass
    try:
        verify(Path(env.get("ME4_FILES_MODEL_DIR", ".local/files-model")), lock)
        report["assets"] = "matched"
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        report["assets"] = "invalid"

    if env.get("ME3_LECTURE_SOURCE") and env.get("ME3_LECTURE_CACHE"):
        try:
            with open_collection(Path(env["ME3_LECTURE_SOURCE"]),
                                 Path(env["ME3_LECTURE_CACHE"])) as collection:
                _check_index(collection.db, LocalEmbedder)
                report["generation"] = collection.generation
                report["index"] = "compatible"
        except (OSError, ValueError, sqlite3.Error):
            report["index"] = "unavailable_or_incompatible"
    report["ready"] = (report["runtime_available"] and report["assets"] == "matched"
                       and report["index"] == "compatible")
    return report


def _worker():
    # Only the parent constructs operations. Input is an inherited private pipe.
    state = None
    serial = None
    thread = None

    def send(record):
        sys.stdout.buffer.write(_encode(record, RESULT_LIMIT))
        sys.stdout.buffer.flush()

    def execute(frame, control):
        number = frame["id"]
        try:
            with controlled(control):
                send({"started": number})
                control.check()
                fn = getattr(importlib.import_module(frame["module"]), frame["function"])
                value = fn(*frame["args"], **frame["kwargs"])
                control.check()
                send({"id": number, "value": value})
        except Exception as exc:
            send({"id": number, "error": type(exc).__name__, "message": str(exc)[:500]})

    startup = json.loads(sys.stdin.buffer.readline(REQUEST_LIMIT + 1))
    warm = False
    if startup["model"]:
        try:
            warm = warm_model(startup["model"])
        except (ImportError, OSError, RuntimeError, ValueError):
            # Subsequent hybrid reads still require this provider and its verified bytes.
            pass
    send({"ready": True, "warm": warm})
    paused = False
    while data := sys.stdin.buffer.readline(REQUEST_LIMIT + 1):
        if not data.endswith(b"\n") or len(data) > REQUEST_LIMIT:
            break
        frame = json.loads(data)
        if "cancel" in frame:
            if state and frame["cancel"] == serial:
                state.revoke()
        elif "pause" in frame:
            paused = frame["pause"]
            if state:
                state.set_paused(paused)
        else:
            if thread:
                thread.join()
            serial = frame["id"]
            state = CancelSignal(frame["deadline"], paused=paused)
            thread = threading.Thread(target=execute, args=(frame, state), daemon=True)
            thread.start()
    if state:
        state.revoke()


if __name__ == "__main__":
    _worker()
