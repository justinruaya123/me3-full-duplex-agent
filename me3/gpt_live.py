"""Optional OpenAI Live WebSocket. ME3 owns turn and playback authority."""

from __future__ import annotations

import asyncio
import base64
from collections import deque
from contextlib import asynccontextmanager
import json
import logging
import re
from uuid import uuid4

from me3.incremental import TranscriptRevision

MODEL = "gpt-live-1.1"
ENDPOINT = "wss://api.openai.com/v1/live/sessions"
INSTRUCTIONS = (
    "Speak concisely and let the caller interrupt. Continue when a brief "
    "mm-hmm or yeah just acknowledges your explanation. Follow clear corrections "
    "and stop requests. Handle ordinary conversation. Promptly delegate requests "
    "for research, current facts, complex reasoning, deliverables, and job state "
    "to the ME3 backend. The backend speaks its verified answers directly. "
    "While it works you can continue the conversation. State only confirmed "
    "action and job status, and never repeat a backend answer on your own."
)


class Delegations:
    """Associate bounded provider hints with ME3's own audio-time windows."""

    def __init__(self) -> None:
        self.pending: deque[tuple[str, int]] = deque(maxlen=16)
        self.seen: set[str] = set()
        self.last_end_ms = -1

    def add(self, ident: str, offset_ms: int) -> bool:
        if ident in self.seen or offset_ms <= self.last_end_ms:
            return False
        if len(self.seen) >= 1024:
            raise RuntimeError("GPT-Live delegation limit reached. Reopen voice.")
        self.seen.add(ident)
        self.pending.append((ident, offset_ms))
        return True

    def match(self, event: TranscriptRevision, *, origin_ms: int) -> str | None:
        if not event.committed:
            return None
        start = origin_ms + round(event.start * 1000)
        end = origin_ms + round(event.end * 1000)
        if end <= self.last_end_ms:
            return None
        # Match a hint generated during this capture or its endpointing tail.
        # An earlier hint can never route a later captured request.
        start = max(start, self.last_end_ms + 1)
        return next((ident for ident, at in self.pending
                     if start <= at <= end + 400), None)

    def take(self, event: TranscriptRevision, *, origin_ms: int) -> str | None:
        if not event.committed:
            return None
        end = origin_ms + round(event.end * 1000)
        if end <= self.last_end_ms:
            return None
        matched = self.match(event, origin_ms=origin_ms)
        self.last_end_ms = end + 400
        self.pending = deque(
            ((ident, at) for ident, at in self.pending if at > end + 400),
            maxlen=16,
        )
        return matched


class OutputFence:
    """Drop the interrupted burst through its next observed quiet boundary."""

    def __init__(self) -> None:
        self.last_discarded: float | None = None
        self.stopped = False

    def interrupt(self, *, now: float, stop: bool = False) -> None:
        self.last_discarded = now
        self.stopped |= stop

    def reopen(self) -> None:
        self.stopped = False

    def accepts(self, pcm: bytes, *, now: float) -> bool:
        if not any(pcm):
            return False
        if self.stopped or (self.last_discarded is not None
                            and now - self.last_discarded < 0.20):
            self.last_discarded = now
            return False
        self.last_discarded = None
        return True


class LiveSession:
    """Run one fixed-model Live session with bounded microphone ingress."""

    def __init__(self, socket, started_at: float) -> None:
        self.socket, self.started_at = socket, started_at
        self.delegations = Delegations()
        self.microphone: asyncio.Queue[bytes] = asyncio.Queue(maxsize=32)
        self.finalized = False

    @classmethod
    @asynccontextmanager
    async def connect(cls, api_key: str, *, instructions=INSTRUCTIONS):
        if not api_key.strip():
            raise ValueError("Set OPENAI_API_KEY for /me3 voice live.")
        from websockets.asyncio.client import connect
        from websockets.exceptions import WebSocketException

        loop = asyncio.get_running_loop()
        try:
            async with connect(
                ENDPOINT, additional_headers={"Authorization": f"Bearer {api_key}"},
                open_timeout=10, close_timeout=2, max_size=262144,
            ) as socket:
                started_at = loop.time()
                await socket.send(json.dumps({
                    "type": "session.start",
                    "session": {
                        "model": MODEL, "instructions": instructions,
                        "audio": {"format": {"type": "audio/pcm", "rate": 24000}},
                        "delegation": {"type": "client", "acknowledgement_delay_ms": 800},
                        "store": False,
                    },
                }))
                async with asyncio.timeout(10):
                    while True:
                        event = cls._event(await socket.recv())
                        if event["type"] == "session.started":
                            break
                        if event["type"] == "session.closed":
                            raise RuntimeError("GPT-Live closed before confirming startup.")
                session = cls(socket, (started_at + loop.time()) / 2)
                try:
                    yield session
                finally:
                    if not session.finalized:
                        try:
                            async with asyncio.timeout(2):
                                await session.send({"type": "session.close"})
                                async for message in socket:
                                    if cls._event(message)["type"] == "session.closed":
                                        session.finalized = True
                                        break
                        except (RuntimeError, TimeoutError, WebSocketException):
                            pass
                        if not session.finalized:
                            logging.getLogger(__name__).warning(
                                "GPT-Live closed without confirming final session usage."
                            )
        except (OSError, TimeoutError, WebSocketException) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            detail = f"HTTP {status}" if status else type(exc).__name__
            raise RuntimeError(f"GPT-Live connection failed ({detail}).") from exc

    @staticmethod
    def _event(message):
        try:
            event = json.loads(message)
        except (ValueError, UnicodeError) as exc:
            raise RuntimeError("GPT-Live sent invalid JSON.") from exc
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            raise RuntimeError("GPT-Live sent an invalid event.")
        if event["type"] == "error":
            error = event.get("error")
            code = error.get("code") if isinstance(error, dict) else None
            if not isinstance(code, str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,80}", code):
                code = "provider_error"
            raise RuntimeError(f"GPT-Live rejected a request ({code}).")
        return event

    def feed(self, pcm: bytes) -> None:
        if not pcm:
            return
        try:
            self.microphone.put_nowait(pcm)
        except asyncio.QueueFull as exc:
            raise BufferError("GPT-Live microphone queue overran.") from exc

    async def send(self, event) -> None:
        await self.socket.send(json.dumps(event))

    async def send_audio(self) -> None:
        while True:
            pcm = await self.microphone.get()
            await self.send({"type": "session.input_audio.append",
                             "audio": base64.b64encode(pcm).decode("ascii")})

    async def receive(self, audio, caption=None) -> None:
        async for message in self.socket:
            event = self._event(message)
            kind = event["type"]
            if kind == "session.output_audio.delta":
                delta = event.get("delta")
                try:
                    pcm = base64.b64decode(delta, validate=True)
                except (ValueError, TypeError) as exc:
                    raise RuntimeError("GPT-Live sent malformed audio.") from exc
                if not pcm or len(pcm) % 2 or len(pcm) > 48000:
                    raise RuntimeError("GPT-Live sent an invalid PCM block.")
                audio(pcm)
            elif kind == "session.output_transcript.delta" and caption is not None:
                delta = event.get("delta")
                if isinstance(delta, str) and delta:
                    caption(delta[:1024])
            elif kind == "session.delegation.created":
                item, at = event.get("delegation"), event.get("offset_ms")
                if not isinstance(item, dict) or item.get("target") != "client":
                    raise RuntimeError("GPT-Live sent an invalid client delegation.")
                ident = item.get("id")
                if (not isinstance(ident, str) or not 0 < len(ident) <= 512
                        or type(at) is not int or at < 0):
                    raise RuntimeError("GPT-Live sent an invalid delegation reference.")
                if self.delegations.add(ident, at):
                    await self.send({
                        "type": "session.thinking.append", "content": "",
                        "event_id": uuid4().hex, "delegation_id": ident,
                    })
            elif kind == "session.closed":
                self.finalized = True
                break
        raise RuntimeError("GPT-Live session closed. Reopen voice to continue.")
