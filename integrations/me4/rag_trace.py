"""Payload-free, process-local monotonic trace for document turns."""
import hashlib
import json
import time


class TurnTrace:
    def __init__(self, sink, session, owner, revision, epoch):
        key = json.dumps([session, owner, revision, epoch]).encode()
        self.turn = hashlib.sha256(key).hexdigest()[:24]
        self.sink = sink
        self.revision = revision
        self.previous = time.monotonic_ns()

    def audio_end(self, at):
        if self.sink is None or type(at) is not int or not 0 < at <= self.previous:
            return
        # The Python capture and host processes use the same host monotonic clock.
        self.previous = at
        self.mark("user_audio_end", observed=at)

    def mark(self, stage, *, count=None, duration_ns=None, observed=None):
        if self.sink is None:
            return
        now = time.monotonic_ns() if observed is None else observed
        row = {"version": 1, "turn": self.turn, "revision": self.revision,
               "stage": stage, "monotonic_ns": now,
               "since_previous_ns": now - self.previous}
        if duration_ns is not None:
            row["duration_ns"] = int(duration_ns)
        if count is not None:
            row["count"] = int(count)
        self.previous = now
        self.sink.write(json.dumps(row, separators=(",", ":")) + "\n")
        self.sink.flush()
