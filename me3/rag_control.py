"""Cooperative checkpoints owned by the current retrieval or intake operation."""

from contextlib import contextmanager
from contextvars import ContextVar
import threading
import time


class Revoked(RuntimeError):
    pass


class CancelSignal:
    def __init__(self, deadline=float("inf"), *, paused=False):
        self.deadline = deadline
        self._revoked = False
        self._paused = paused
        self._condition = threading.Condition()

    def revoke(self):
        with self._condition:
            self._revoked = True
            self._condition.notify_all()

    def set_paused(self, value):
        with self._condition:
            self._paused = value
            self._condition.notify_all()

    def check(self):
        with self._condition:
            while True:
                if self._revoked:
                    raise Revoked("Retrieval revoked")
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Local retrieval deadline expired")
                if not self._paused:
                    return
                self._condition.wait(None if remaining == float("inf") else remaining)

    def sqlite_progress(self):
        try:
            self.check()
        except (Revoked, TimeoutError):
            return 1
        return 0


_current = ContextVar("local_rag_signal", default=None)


@contextmanager
def controlled(signal):
    token = _current.set(signal)
    try:
        yield
    finally:
        _current.reset(token)


def checkpoint():
    if signal := _current.get():
        signal.check()


def register_sqlite(connection):
    if signal := _current.get():
        connection.set_progress_handler(signal.sqlite_progress, 1000)
