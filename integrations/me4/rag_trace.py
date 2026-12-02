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

    def mark(self, stage, *, count=None, duration_ns=None):
        if self.sink is None:
            return
        now = time.monotonic_ns()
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
