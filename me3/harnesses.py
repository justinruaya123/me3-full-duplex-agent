"""Local harness adapters. Provider inference may be remote; jobs are not."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
from pathlib import Path
from typing import Mapping

from me3.configuration import worker_pin

HERMES_REVISION = "2b31d7b283191b8069311fd3514ee89419f76516"
PI_SOURCE_REVISION = "3e0eec29f50e7861e9db91f2d12723267411b4f3"


async def _drain(reader: asyncio.StreamReader) -> None:
    # Discard unread output without retaining provider logs or secrets.
    while await reader.read(8192):
        pass


async def _reap(process: asyncio.subprocess.Process) -> None:
    if process.returncode is None:
        if os.name == "nt":
            # Windows venv launchers may own a second interpreter with the pipes open.
            killer = await asyncio.create_subprocess_exec(
                str(Path(os.environ["SystemRoot"]) / "System32/taskkill.exe"),
                "/PID", str(process.pid), "/T", "/F",
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )
            await killer.wait()
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            await asyncio.wait_for(process.wait(), 1)
        except TimeoutError:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()


def _text(record: dict) -> str:
    text = record.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Harness returned no usable text")
    return text


class JsonProcessBackend:
    """One isolated process per request; no shell and no implicit fallback.

    This is an isolation baseline, not a persistent low-latency worker pool.
    Command/extra environment are operator configuration, never model output.
    """

    def __init__(
        self,
        command: tuple[str, ...],
        *,
        timeout: float = 180,
        max_bytes: int = 1_048_576,
        env: Mapping[str, str] | None = None,
        inherit_env: bool = True,
    ) -> None:
        if not command or timeout <= 0 or max_bytes < 1024:
            raise ValueError("Invalid harness process configuration")
        self.command = command
        self.timeout, self.max_bytes = timeout, max_bytes
        self.env = dict(env or {})
        self.inherit_env = inherit_env

    async def _exchange(self, process, prompt: str, foreground: bool) -> str:
        request = json.dumps({"prompt": prompt, "foreground": foreground})
        input_closed = False
        try:
            process.stdin.write(request.encode("utf-8"))
            await process.stdin.drain()
        except (BrokenPipeError, ConnectionResetError):
            # A fast-exiting child can leave buffered output after closing stdin.
            input_closed = True
        finally:
            process.stdin.close()
        chunks, size = [], 0
        while chunk := await process.stdout.read(8192):
            size += len(chunk)
            if size > self.max_bytes:
                raise ValueError("Harness output exceeded its limit")
            chunks.append(chunk)
        await process.wait()
        if process.returncode:
            raise RuntimeError(f"Harness exit code: {process.returncode}")
        if input_closed:
            raise RuntimeError("Harness closed its input before accepting the request")
        return _text(json.loads(b"".join(chunks)))

    async def run(
        self,
        prompt: str,
        workspace: Path,
        *,
        foreground: bool = False,
    ) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("A prompt is required")
        workspace.mkdir(parents=True, exist_ok=True)
        env = {**(os.environ if self.inherit_env else {}), **self.env}
        env["HERMES_HOME"] = str(workspace.resolve() / ".hermes")
        process = await asyncio.create_subprocess_exec(
            *self.command,
            cwd=workspace,
            env=env,
            start_new_session=True,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            limit=self.max_bytes,
        )
        diagnostics = asyncio.create_task(_drain(process.stderr))
        try:
            async with asyncio.timeout(self.timeout):
                return await self._exchange(process, prompt, foreground)
        finally:
            process.stdin.close()
            # An output-limit error can leave stdout flow-control paused.
            # Drain before waiting so process exit also closes its pipes.
            remaining_output = asyncio.create_task(_drain(process.stdout))
            try:
                await _reap(process)
                await asyncio.gather(remaining_output, diagnostics)
            finally:
                remaining_output.cancel()
                diagnostics.cancel()
                await asyncio.gather(
                    remaining_output,
                    diagnostics,
                    return_exceptions=True,
                )


class PiBackend(JsonProcessBackend):
    """Pi RPC: await agent_settled, not prompt acceptance or agent_end."""

    async def _exchange(self, process, prompt: str, foreground: bool) -> str:
        async def send(record):
            process.stdin.write(json.dumps(record).encode("utf-8") + b"\n")
            await process.stdin.drain()

        await send({"id": "turn", "type": "prompt", "message": prompt})
        requested_result = False
        total = 0
        while line := await process.stdout.readline():
            total += len(line)
            if total > self.max_bytes:
                raise ValueError("Pi event stream exceeded its limit")
            record = json.loads(line)
            kind = record.get("type")
            if kind == "message_end":
                message = record.get("message", {})
                if message.get("stopReason") in {"error", "aborted"}:
                    raise RuntimeError("Pi run failed or was aborted")
            if kind == "response":
                if not record.get("success"):
                    raise RuntimeError("Pi rejected a protocol command")
                data = record.get("data", {})
                if (
                    record.get("id") == "turn"
                    and data.get("disposition") == "handled"
                ):
                    raise RuntimeError("Pi handled prompt without a run")
                if record.get("id") == "result" and requested_result:
                    text = _text(data)
                    process.stdin.close()
                    await process.wait()
                    if process.returncode:
                        raise RuntimeError("Pi failed during shutdown")
                    return text
            if kind == "agent_settled" and not requested_result:
                requested_result = True
                await send({"id": "result", "type": "get_last_assistant_text"})
        raise RuntimeError("Pi exited before a settled result was received")


def hermes_backend(env: Mapping[str, str] | None = None, *, revision=HERMES_REVISION) -> JsonProcessBackend:
    values = os.environ if env is None else env
    required = ("ME3_HERMES_ROOT", "ME3_HERMES_PYTHON", "ME3_MODEL")
    if any(not values.get(key) for key in required):
        raise ValueError("Set " + ", ".join(required))
    root = Path(values["ME3_HERMES_ROOT"]).expanduser().resolve()
    python = Path(values["ME3_HERMES_PYTHON"]).expanduser().resolve()
    if not (root / "run_agent.py").is_file() or not python.is_file():
        raise ValueError("Hermes checkout or interpreter does not exist")
    runner = Path(__file__).with_name("hermes_runner.py").resolve()
    return JsonProcessBackend(
        (str(python), str(runner)),
        inherit_env=False,
        env={
            **{k: os.environ[k] for k in (
                "PATH", "SystemRoot", "HOME", "USERPROFILE", "TMPDIR", "TEMP",
                "TMP", "LANG", "APPDATA", "LOCALAPPDATA", "SSL_CERT_FILE",
            ) if k in os.environ},
            **{k: values[k] for k in (
                "ME3_MODEL", "ME3_MODEL_BASE_URL", "ME3_MODEL_API_KEY", "ME3_MODEL_PROVIDER",
            ) if k in values},
            "ME3_HERMES_ROOT": str(root),
            "ME3_HERMES_REVISION": revision,
            "HERMES_DISABLE_LAZY_INSTALLS": "1",
        },
    )


def configured_backend(env: Mapping[str, str] | None = None):
    values = os.environ if env is None else env
    name = values.get("ME3_HARNESS", "pi")
    if name == "direct":
        from me3.direct_worker import DirectWorker

        return DirectWorker.from_env(values)
    if name == "hermes":
        return hermes_backend(values)
    if name == "pi":
        executable = values.get("ME3_PI_BIN") or shutil.which("pi")
        binary = Path(executable or "").expanduser().resolve()
        model = values.get("ME3_WORKER_MODEL")
        provider = values.get("ME3_WORKER_PROVIDER", "")
        node_script = binary.suffix.lower() in {".js", ".mjs"}
        if not provider:
            raise ValueError("Set ME3_WORKER_PROVIDER and ME3_WORKER_MODEL")
        if (not binary.is_file() or (not node_script and not os.access(binary, os.X_OK))
                or not model or model != model.strip()):
            raise ValueError(
                "Set ME3_PI_BIN to pi's path and ME3_WORKER_MODEL"
            )
        executable_args = (str(binary),)
        if node_script:
            node = values.get("ME3_NODE") or shutil.which("node")
            if not node or not Path(node).is_file() or not os.access(node, os.X_OK):
                raise ValueError("Set ME3_NODE to the installed Node executable")
            executable_args = (node, str(binary))
        command = (
            *executable_args,
            "--mode",
            "rpc",
            "--no-tools",
            "--no-extensions",
            "--no-skills",
            "--no-prompt-templates",
            "--no-context-files",
            "--system-prompt",
            "You are the delegated worker. The host has already assigned this job to you. "
            "Return the requested deliverable directly, following any required output format. "
            "The host saves and verifies your output. Do not claim external actions.",
            "--model",
            model,
            "--provider",
            provider,
        )
        from me3.pi_worker import PersistentPiBackend

        extra = {}
        routing_provider = serving_name = ""
        if provider == "openrouter":
            routing_provider, serving_name = worker_pin(values, model)
            key = values.get("OPENROUTER_API_KEY", "")
            if not key.strip():
                raise ValueError("Set OPENROUTER_API_KEY")
            extra["OPENROUTER_API_KEY"] = key
            command += ("--offline", "--thinking", "medium")
        key_name = values.get("ME3_WORKER_API_KEY_ENV")
        if key_name:
            if provider == "openrouter" and key_name != "OPENROUTER_API_KEY":
                raise ValueError("OpenRouter worker requires OPENROUTER_API_KEY")
            if not key_name.isidentifier() or not values.get(key_name):
                raise ValueError(
                    "Configured worker API key variable is missing"
                )
            extra[key_name] = values[key_name]
        return PersistentPiBackend(
            command,
            model=model,
            provider=provider,
            routing_provider=routing_provider,
            serving_name=serving_name,
            env=extra,
            timeout=600,
            max_bytes=2_097_152,
        )
    raise ValueError("ME3_HARNESS must be pi, direct or hermes")
