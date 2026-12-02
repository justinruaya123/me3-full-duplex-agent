"""Acquire an exclusive file lock held until the owning stream closes."""

import errno
import os


def lock_exclusive(stream, *, wait):
    if os.name == "nt":
        import msvcrt
        import time

        stream.seek(0)
        while True:
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError as exc:
                if exc.errno != errno.EACCES:
                    raise
                if not wait:
                    raise BlockingIOError("File lock is already held") from exc
                time.sleep(0.1)
    else:
        import fcntl

        fcntl.flock(stream, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
