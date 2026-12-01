"""Native Live media adapter. Delegation IDs and transcript fragments stay distinct."""

import asyncio
import json
import os
import queue
import sys
import threading
from collections import deque
from pathlib import Path
from uuid import uuid4

from me3.gpt_live import LiveSession

INSTRUCTIONS = (
    "Speak conversationally. The local host owns its files, tasks and display. "
    "Delegate questions requiring those resources to the client. Wait for its result "
    "before reporting facts or task completion."
)


class DelegatedTranscript:
    def __init__(self):
        self.fragments = []
        self.seen = set()
        self.offered = None
        self.last_end = -1
        self.serial = 0

    def fragment(self, ident, start, end, text):
        if type(start) is not int or type(end) is not int or start < 0 or end < start:
            raise ValueError("Invalid Live transcript interval")
        if not isinstance(ident, str) or not isinstance(text, str):
            raise ValueError("Invalid Live transcript")
        if end <= self.last_end or any(f[2] == ident for f in self.fragments):
            return
        if len(self.fragments) >= 256 or sum(len(f[3]) for f in self.fragments) + len(text) > 4000:
            raise ValueError("Live transcript limit reached; reopen the microphone")
        self.fragments.append((start, end, ident, text))
        self.serial += 1
        self.offered = None

    def offer(self, ident, at):
        if not isinstance(ident, str) or not 0 < len(ident) <= 512 or type(at) is not int:
            raise ValueError("Invalid Live delegation")
        if ident in self.seen or at <= self.last_end:
            return None
        if len(self.seen) >= 1024:
            raise ValueError("Live delegation limit reached; reopen the microphone")
        self.seen.add(ident)
        parts = sorted(self.fragments, key=lambda f: (f[0], f[1]))
        if not parts or parts[-1][1] > at:
            return None
        # A long interval or gap could include multiple conversational turns.
        # Keep only the latest contiguous fragment group for operator review.
        start = len(parts) - 1
        while start and parts[start][0] - parts[start-1][1] <= 1200:
            start -= 1
        if at - parts[-1][1] > 3000:
            return None
        self.offered = (self.serial, ident, at, "".join(f[3] for f in parts[start:]).strip())
        return self.offered

    def confirm(self, proposal):
        if not proposal or proposal != self.offered:
            return None
        _, ident, self.last_end, text = proposal
        self.fragments.clear()
        self.offered = None
        return ident, text


def emit(kind, **values):
    print(json.dumps({"kind": kind, **values}), flush=True)


async def media(live, device, commands):
    transcript = DelegatedTranscript()
    pending = None
    serial = 0
    caption = deque(maxlen=32)

    async def capture():
        while True:
            if device.overrun:
                raise BufferError("Live capture overran")
            try:
                live.feed(device.capture())
            except queue.Empty:
                await asyncio.sleep(.005)

    async def receive():
        nonlocal pending
        async for message in live.socket:
            event = live._event(message)
            kind = event["type"]
            if kind == "session.input_transcript.delta":
                reviewing = transcript.offered is not None
                transcript.fragment(event["event_id"], event["start_ms"], event["end_ms"], event["delta"])
                if pending is not None or (reviewing and transcript.offered is None):
                    pending = None
                    emit("revised")
                emit("caption", speaker="input", text="".join(f[3] for f in sorted(transcript.fragments))[-4000:])
            elif kind == "session.delegation.created":
                ref = event.get("delegation", {})
                if ref.get("target") != "client":
                    raise ValueError("Unexpected Live delegation target")
                proposal = transcript.offer(ref.get("id"), event.get("offset_ms"))
                pending = None
                emit("revised")
                if proposal:
                    emit("review", text=proposal[3], token=proposal[0])
            elif kind == "session.output_audio.delta":
                device.native_audio(event["delta"])
            elif kind == "session.output_transcript.delta":
                caption.append(event["delta"][:1024])
                emit("caption", speaker="output", text="".join(caption)[-4000:])
            elif kind == "session.closed":
                live.finalized = True
                raise RuntimeError("Live provider closed the session")
        raise RuntimeError("Live provider disconnected")

    async def control():
        nonlocal serial, pending
        while True:
            command = await commands.get()
            op = command["op"]
            if op == "close":
                return
            if op == "confirm":
                proposal = transcript.offered
                if proposal and proposal[0] == command["token"]:
                    accepted = transcript.confirm(proposal)
                    if accepted:
                        ident, text = accepted
                        serial += 1
                        pending = (ident, serial)
                        item = str(serial)
                        emit("onset", id=item)
                        emit("final", id=item, text=text)
                        emit("commit", id=item, text=text, epoch=serial)
            elif op == "say" and pending and pending[1] == command.get("epoch"):
                text = command["text"]
                if not text:
                    continue
                # UTF-8 byte length upper-bounds byte-pair tokens.
                if len(text.encode()) > 500:
                    text = "The complete result is in the console."
                ident, _ = pending
                pending = None
                await live.send({"type": "session.commentary.append", "content": text,
                                 "delegation_id": ident, "event_id": uuid4().hex})
            elif op == "cut":
                # The provider does not tag output PCM with a generation. Close
                # this session before opening the next media lease.
                device.clear()
                return

    tasks = [asyncio.create_task(fn()) for fn in (capture, live.send_audio, receive, control)]
    try:
        emit("ready")
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def run(smoke=False):
    async with LiveSession.connect(os.environ.get("OPENAI_API_KEY", ""), instructions=INSTRUCTIONS) as live:
        if smoke:
            emit("ready", transport="websocket", media=False)
            return
        from beemo.runtime.me3.microphones import list_devices, read_choice, resolve_choice
        from beemo.runtime.me3.pi_audio_device import Devices

        mic = None
        if folder := os.getenv("ME3_WINDOW_DIR"):
            mic = resolve_choice(read_choice(Path(folder) / "microphone.json"), list_devices())
        speaker = os.environ.get("ME3_SPEAKER_DEVICE_INDEX")
        device = Devices(frames=480, queue_frames=100, input_index=mic,
                         output_index=int(speaker) if speaker else None)
        loop = asyncio.get_running_loop()
        commands = asyncio.Queue(maxsize=16)

        def read_commands():
            try:
                while line := sys.stdin.buffer.readline(8193):
                    if len(line) > 8192:
                        break
                    record = json.loads(line)
                    asyncio.run_coroutine_threadsafe(commands.put(record), loop).result()
                    if record.get("op") in {"close", "cut"}:
                        return
            finally:
                if not loop.is_closed():
                    asyncio.run_coroutine_threadsafe(commands.put({"op": "close"}), loop)

        threading.Thread(target=read_commands, daemon=True).start()
        try:
            await media(live, device, commands)
        finally:
            device.close()


if __name__ == "__main__":
    try:
        asyncio.run(run("--smoke" in sys.argv))
    except (RuntimeError, ValueError, BufferError, OSError, ImportError) as exc:
        emit("error", message=str(exc))
        sys.exit(1)
