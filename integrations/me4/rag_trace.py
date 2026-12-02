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

    def packet(self, packet, *, configured_provider):
        if self.sink is not None:
            self._row("packet_prepared", packet_id=packet["packet_id"], generation=packet["generation"],
                      query_scope_hash=packet["query_scope_fingerprint"],
                      sources=[{"digest":item["source_digest"], "span_ids":item["span_ids"]}
                               for item in packet["items"]],
                      inference="configured_foreground" if configured_provider else "local_extractive")

    def abstention(self, reason):
        if self.sink is not None:
            self._row("clarification", reason=reason)

    def mark(self, stage, *, count=None, duration_ns=None, observed=None):
        if self.sink is None:
            return
        details = {}
        if duration_ns is not None:
            details["duration_ns"] = int(duration_ns)
        if count is not None:
            details["count"] = int(count)
        self._row(stage, observed=observed, **details)

    def _row(self, stage, *, observed=None, **details):
        now = time.monotonic_ns() if observed is None else observed
        row = {"version": 1, "turn": self.turn, "revision": self.revision,
               "stage": stage, "monotonic_ns": now,
               "since_previous_ns": now - self.previous}
        row.update(details)
        self.previous = now
        self.sink.write(json.dumps(row, separators=(",", ":")) + "\n")
        self.sink.flush()
