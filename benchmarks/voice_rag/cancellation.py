"""Offline POSIX cancellation probe. Each revocation follows a worker-entry signal."""

import argparse
import asyncio
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import platform
import tempfile
import threading
import time

from integrations.me4.rag_execution import RetrievalExecutor


def stalled(signal_path):
    with open(signal_path, "wb", buffering=0) as marker:
        marker.write(b"1")
    threading.Event().wait()


def process_id():
    return os.getpid()


def count_fds():
    for entries in (Path("/dev/fd"), Path("/proc/self/fd")):
        if entries.is_dir():
            return len(list(entries.iterdir()))
    return None


@contextmanager
def barrier():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "entered"
        os.mkfifo(path)
        fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
        loop = asyncio.get_running_loop()
        entered = asyncio.Queue(maxsize=1)

        def signal():
            os.read(fd, 1)
            entered.put_nowait(True)

        loop.add_reader(fd, signal)
        try:
            yield str(path), entered
        finally:
            loop.remove_reader(fd)
            os.close(fd)


async def measure(count):
    # Functions sent to another interpreter must use their stable module names.
    from benchmarks.voice_rag.cancellation import process_id, stalled

    executor = RetrievalExecutor()
    before = count_fds()
    observations = []
    peak_pending = 0
    failures = 0
    try:
        with barrier() as (path, entered):
            for n in range(count):
                deadline = time.monotonic() + 5
                old = executor.submit(n, deadline, stalled, path)
                await asyncio.wait_for(entered.get(), 5)
                old_pid = executor.pid
                start = time.monotonic_ns()
                executor.revoke()
                ack = time.monotonic_ns()
                replacement = executor.submit(n + 1, deadline, process_id)
                peak_pending = max(peak_pending, executor.pending_count)
                new_pid = await replacement
                done = time.monotonic_ns()
                if not old.cancelled() or old_pid == new_pid:
                    failures += 1
                observations.append({"revoke_us": (ack - start) / 1000,
                                     "replacement_ms": (done - start) / 1e6})
    finally:
        await executor.close()
    after = count_fds()
    def p95(key):
        return sorted(x[key] for x in observations)[math.ceil(0.95 * count) - 1]
    return {
        "host": {"system": platform.system(), "machine": platform.machine(),
                 "os_release": platform.release(), "python": platform.python_version()},
        "method": "Local stalled fixture in supervised process, one named-pipe entry signal per turn",
        "endpoints": {"revoke_us": "host revoke entry through old Future cancellation",
                      "replacement_ms": "same entry through reaped old process and reply from new process"},
        "observations": observations, "count": count, "failures": failures,
        "revoke_p95_us": p95("revoke_us"), "replacement_p95_ms": p95("replacement_ms"),
        "peak_pending": peak_pending, "worker_after_close": executor.pid,
        "host_fd_before": before, "host_fd_after": after}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.count <= 0:
        parser.error("count must be positive")
    if os.name != "posix":
        parser.error("The native-entry signal for this benchmark requires POSIX named pipes")
    report = asyncio.run(measure(args.count))
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    if report["failures"] or report["host_fd_before"] != report["host_fd_after"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
