"""Exercise local hybrid retrieval, managed intake and paced digital PCM concurrently."""

import argparse
import asyncio
from collections import Counter
from dataclasses import asdict
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import sqlite3
import statistics
import struct
import subprocess
import tempfile
import time

from integrations.me4.files_intake import refresh_managed
from integrations.me4.rag_execution import IntakePriority, RetrievalExecutor
from me3.incremental import PCMBuffer
from me3.rag_assets import manifest
from me3.rag_config import RagConfig

TICK = .020
FRAME = b"".join(struct.pack("<h", round(9000 * math.sin(2 * math.pi * i / 48)))
                 for i in range(480))
SUBJECTS = ("amber", "silver", "cobalt", "indigo", "ivory", "copper", "vermilion", "lilac")


def hardware_manifest(path):
    if path is None:
        return {}
    allowed = {"board", "cooling", "power", "storage", "audio_input", "audio_output", "hailo"}
    with path.open("rb") as stream:
        data = stream.read(4097)
    if len(data) > 4096:
        raise ValueError("Hardware manifest exceeds 4096 bytes")
    values = json.loads(data)
    if not isinstance(values, dict) or values.keys() - allowed or any(
        not isinstance(v, str) or not 0 < len(v) <= 160 or not v.isprintable()
        for v in values.values()
    ):
        raise ValueError("Invalid hardware manifest fields")
    return values


def latency(values):
    seq = sorted(values)
    return {"observations": len(seq), "median_ms": statistics.median(seq) if seq else None,
            "p95_ms": seq[math.ceil(.95 * len(seq)) - 1] if len(seq) >= 100 else None}


def change_file(folder, revision):
    rows = []
    for slot in range(6):
        body = f"The auxiliary winding Z-{slot} has calibration entry {revision}-{slot}. "
        rows.append(body * 4)
    (folder / "intake.txt").write_text("\n\n".join(rows), encoding="utf8")


def query(source, cache, model, number):
    from integrations.me4.rag_retrieval import retrieve, verify_evidence
    from me3.file_collection import open_collection
    from me3.local_file_embeddings import local_embedder

    i = number % len(SUBJECTS)
    text = f"What voltage does {SUBJECTS[i]} gauge AG-{710+i} measure?"
    with open_collection(Path(source), Path(cache)) as collection:
        packet = retrieve(collection, [(text, None)], embedder=local_embedder(Path(model)))
        verify_evidence(collection, packet.items)
        ok = any(f"{51+i} mV" in item["text"] for item in packet.items)
        return {"supported": ok, "generation": packet.generation, "stage_ns": packet.stage_ns}


def native_stall(marker):
    import threading

    Path(marker).touch()
    threading.Event().wait()


class AudioProbe:
    """A software PCM16 source and independently scheduled playback callback."""

    def __init__(self):
        self.buffer = PCMBuffer(max_bytes=8 * len(FRAME))
        self.counts = Counter()
        self.next_read = self.next_write = 0.
        self.active = False
        self.checksum = hashlib.sha256()

    def start(self, now):
        self.active = True
        self.buffer.append(FRAME)  # One frame of ordinary playout lead.
        self.next_read = self.next_write = now
        self.counts["bursts"] += 1

    def stop(self):
        self.counts["flushed_at_burst_end_bytes"] += self.buffer.size
        self.buffer.flush()
        self.active = False

    def produce(self, now):
        if now < self.next_write:
            return
        # Supply 60 ms of PCM per producer callback. Playback consumes 20 ms.
        if self.buffer.size <= self.buffer.max_bytes - 3 * len(FRAME):
            self.buffer.append(FRAME * 3)
        periods = 1 + int((now - self.next_write) / (3 * TICK))
        self.next_write += periods * 3 * TICK
        self.counts["max_queued_bytes"] = max(self.counts["max_queued_bytes"], self.buffer.size)

    def consume(self, now, reading, indexing):
        while now >= self.next_read:
            self.counts["late_callback_frames"] += int(now - self.next_read >= TICK)
            self.counts["digital_underrun_frames"] += int(self.buffer.size < len(FRAME))
            self.checksum.update(self.buffer.read(len(FRAME)))
            self.counts["pcm_bytes"] += len(FRAME)
            self.counts["frames"] += 1
            self.counts["overlap_frames"] += int(reading and indexing)
            self.next_read += TICK


def read_board():
    for name in ("/proc/device-tree/model", "/sys/firmware/devicetree/base/model"):
        try:
            return Path(name).read_text().rstrip("\0\n")[:160]
        except OSError:
            pass
    return None


class Thermal:
    def __init__(self, board):
        self.sensor = None
        self.command = shutil.which("vcgencmd") if board and "Raspberry Pi" in board else None
        for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
            try:
                if zone.joinpath("type").read_text().strip() in (
                        "cpu-thermal", "cpu_thermal", "soc_thermal", "x86_pkg_temp"):
                    self.sensor = zone / "temp"
                    break
            except OSError:
                continue

    def sample(self):
        temp = throttled = None
        if self.sensor:
            try:
                temp = int(self.sensor.read_text()) / 1000
            except (OSError, ValueError):
                pass
        if self.command:
            try:
                probe = subprocess.run([self.command, "get_throttled"], capture_output=True,
                                       text=True, timeout=1, check=True)
                match = re.fullmatch(r"throttled=(0x[0-9a-fA-F]+)", probe.stdout.strip())
                throttled = int(match[1], 16) if match else None
            except (OSError, subprocess.SubprocessError):
                pass
        return {"cpu_temp_c": temp, "vcgencmd_throttled_mask": throttled}


class Resources:
    def __init__(self):
        import psutil

        self.ps = psutil
        self.seen = {os.getpid(): ("runner", psutil.Process())}
        self.initial_fds = self.fd_count()
        self.last = {}
        self.unobserved = set()
        self.rows = []

    def observe(self, name, pid):
        if pid and pid not in self.seen:
            try:
                self.seen[pid] = (name, self.ps.Process(pid))
                self.unobserved.discard(pid)
            except self.ps.NoSuchProcess:
                pass
            except (OSError, self.ps.Error):
                self.unobserved.add(pid)

    def fd_count(self):
        process = self.ps.Process()
        fn = getattr(process, "num_fds", None) or getattr(process, "num_handles", None)
        try:
            return fn() if fn else None
        except (OSError, self.ps.Error):
            return None

    def sample(self, now, elapsed, fg, bg):
        self.observe("retrieval", fg.pid)
        self.observe("intake", bg.pid)
        processes = []
        for pid, (role, process) in self.seen.items():
            try:
                if not process.is_running():
                    continue
                cpu = process.cpu_times()
                seconds = cpu.user + cpu.system
                previous = self.last.get(pid)
                pct = (100 * (seconds - previous[1]) / (now - previous[0])
                       if previous and now > previous[0] else None)
                self.last[pid] = (now, seconds)
                processes.append({"role": role, "pid": pid, "rss_bytes": process.memory_info().rss,
                                  "cpu_seconds": round(seconds, 6),
                                  "cpu_percent_since_sample": round(pct, 2) if pct is not None else None})
            except (OSError, self.ps.Error):
                continue
        missing = sorted({os.getpid(), fg.pid, bg.pid} - {None} - {p["pid"] for p in processes})
        old = sum(p["role"] != "runner" and p["pid"] not in (fg.pid, bg.pid) for p in processes)
        row = {"elapsed_s": round(elapsed, 3), "processes": processes, "retired_alive": old,
               "active_pids_without_sample": missing, "retrieval_pending": fg.pending_count, "intake_pending": bg.pending_count,
               "cpu_temp_c": None, "vcgencmd_throttled_mask": None,
               "rss_sum_bytes": sum(p["rss_bytes"] for p in processes),
               "cpu_percent_sum": (round(sum(p["cpu_percent_since_sample"] for p in processes), 2)
                                   if processes and not missing and all(p["cpu_percent_since_sample"] is not None
                                                        for p in processes) else None)}
        self.rows.append(row)
        return row

    def cleanup(self):
        live = []
        unavailable = sorted(self.unobserved)
        for pid, (role, process) in self.seen.items():
            if role != "runner":
                try:
                    if process.is_running():
                        live.append(pid)
                except (OSError, self.ps.Error):
                    unavailable.append(pid)
        return {"observed_worker_processes": len(self.seen) - 1, "live_after_close": live,
                "unverified_after_close": unavailable, "host_fd_before": self.initial_fds,
                "host_fd_after": self.fd_count()}


async def measure(model_dir, duration, sample_seconds, hardware):
    # The child interpreter must be able to import dispatched functions by name.
    from benchmarks.voice_rag.qualification import native_stall, query

    config = RagConfig.from_env(os.environ)
    model = str(model_dir.resolve())
    priority = IntakePriority()
    fg = RetrievalExecutor(model_directory=model, config=config)
    bg = RetrievalExecutor(config=config)
    priority.attach(bg)
    resources = Resources()
    audio = AudioProbe()
    board = read_board()
    thermal = Thermal(board)
    flags = {"reading": False, "indexing": False}
    observations = []
    counts = Counter()
    restart = []
    queues = Counter()
    repo = Path(__file__).resolve().parents[2]
    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True,
                            text=True, check=True).stdout.strip()
    sources = ("integrations/me4/rag_retrieval.py", "integrations/me4/rag_execution.py",
               "integrations/me4/files_intake.py", "me3/file_collection.py", "me3/file_parents.py",
               "me3/local_file_embeddings.py", "me3/incremental.py")

    def source_hashes():
        return {name: hashlib.sha256((repo / name).read_bytes()).hexdigest() for name in sources}

    initial_hashes = source_hashes()
    with tempfile.TemporaryDirectory(prefix="beemo-rag-qualification-") as temp:
        root = Path(temp) / "files"
        root.mkdir()
        cache = str(Path(temp) / "cache")
        for i, subject in enumerate(SUBJECTS):
            (root / f"{subject}.txt").write_text(
                f"The {subject} gauge AG-{710+i} measures {51+i} mV only below {15+i} kHz.\n")
        change_file(root, 0)
        corpus = hashlib.sha256(b"".join(p.name.encode() + b"\0" + p.read_bytes()
                                        for p in sorted(root.iterdir()))).hexdigest()
        args = (str(root), cache, model)

        async def run_phase(executor, name, key, deadline, fn, *params):
            future = executor.submit(key, deadline, fn, *params)
            queues[name] = max(queues[name], executor.pending_count)
            return await future

        async def ingest():
            n = 0
            while True:
                n += 1
                change_file(root, n)
                flags["indexing"] = True
                try:
                    result = await run_phase(bg, "intake", n, time.monotonic() + 180,
                                             refresh_managed, *args)
                    counts["published_builds"] += int(result["ready"] == len(SUBJECTS) + 1)
                except (OSError, RuntimeError, ValueError, sqlite3.Error):
                    counts["ingestion_errors"] += 1
                finally:
                    flags["indexing"] = False
                await asyncio.sleep(.02)

        async def observe_reap(row, process, then):
            try:
                while process.is_running():
                    await asyncio.sleep(.003)
            except (OSError, resources.ps.Error):
                return
            row["observed_reap_ms"] = round((time.monotonic_ns() - then)/1e6, 3)

        reap_tasks = []

        async def search():
            n = 0
            next_stall = min(2., duration / 2)
            while True:
                elapsed = time.monotonic() - start
                after_stall = elapsed >= next_stall
                if after_stall:
                    path = Path(temp) / f"entered-{len(restart)}"
                    old = fg.submit(n, time.monotonic() + 10, native_stall, str(path))
                    try:
                        async with asyncio.timeout(5):
                            while not path.exists() and not old.done():
                                await asyncio.sleep(.003)
                        if old.done():
                            await old
                        resources.observe("retrieval", fg.pid)
                        then = time.monotonic_ns()
                        fg.revoke()
                        row = {"old_pid": fg.pid, "elapsed_s": round((then/1e9)-start, 3),
                               "revoked": old.cancelled(),
                               "revoke_us": (time.monotonic_ns()-then)/1e3, "observed_reap_ms": None}
                        restart.append(row)
                        if fg.pid in resources.seen:
                            reap_tasks.append(asyncio.create_task(observe_reap(
                                row, resources.seen[fg.pid][1], then)))
                    finally:
                        fg.revoke()
                        await asyncio.gather(old, return_exceptions=True)
                    next_stall = elapsed + 30
                flags["reading"] = True
                began = time.monotonic()
                row = {"elapsed_s": round(began-start, 3), "case": n % len(SUBJECTS),
                       "after_forced_revocation": after_stall}
                try:
                    with priority.foreground():
                        value = await run_phase(fg, "retrieval", n, began + config.text_deadline_ms/1000,
                                                query, *args, n)
                    row.update(value)
                except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
                    row["failure"] = type(exc).__name__
                finally:
                    flags["reading"] = False
                row["ms"] = round(1000 * (time.monotonic() - began), 3)
                observations.append(row)
                n += 1
                await asyncio.sleep(.10)

        async def digital():
            try:
                while True:
                    now = time.monotonic()
                    active = (now - start) % 1.0 < .40
                    if active and not audio.active:
                        audio.start(now)
                        priority.set_voice(True)
                    if not active and audio.active:
                        audio.stop()
                        priority.set_voice(False)
                    if active:
                        # Count expired deadlines before replenishing an overdue buffer.
                        if audio.buffer.size or now > audio.next_read + TICK:
                            audio.consume(now, flags["reading"], flags["indexing"])
                        audio.produce(now)
                        audio.consume(now, flags["reading"], flags["indexing"])
                    await asyncio.sleep(.004)
            finally:
                audio.stop()
                priority.set_voice(False)

        async def record_resources():
            while True:
                now = time.monotonic()
                row = resources.sample(now, now-start, fg, bg)
                row.update(await asyncio.to_thread(thermal.sample))
                await asyncio.sleep(sample_seconds)

        try:
            await asyncio.gather(fg.start(), bg.start())
            if not fg.warm:
                raise RuntimeError("Pinned local MiniLM failed its warmup")
            await bg.run("initial", time.monotonic() + 180, refresh_managed, *args)
            start = time.monotonic()
            tasks = [asyncio.create_task(fn()) for fn in (ingest, search, digital, record_resources)]
            try:
                done, _ = await asyncio.wait(tasks, timeout=duration,
                                             return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                elapsed = time.monotonic()-start
                counts["active_queries_at_stop"] = int(flags["reading"])
                counts["active_builds_at_stop"] = int(flags["indexing"])
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                resources.sample(time.monotonic(), elapsed, fg, bg)
        finally:
            priority.attach(None)
            await asyncio.gather(fg.close(), bg.close())
            if reap_tasks:
                _, unfinished = await asyncio.wait(reap_tasks, timeout=1)
                for task in unfinished:
                    task.cancel()
                await asyncio.gather(*reap_tasks, return_exceptions=True)

    times = [v["ms"] for v in observations if v.get("supported")]
    samples = resources.rows
    return {
        "mode": "concurrent synthetic text indexing, verified hybrid retrieval and paced software PCM",
        "commit": commit, "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_sha256": initial_hashes, "runtime_sources_stable": initial_hashes == source_hashes(),
        "duration_requested_s": duration, "duration_measured_s": round(elapsed, 3),
        "platform": {"os": platform.system(), "release": platform.release(), "arch": platform.machine(),
                     "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                     "logical_cpu": os.cpu_count(), "ram_bytes": resources.ps.virtual_memory().total,
                     "board": board, "operator_hardware": hardware},
        "config": asdict(config), "model": manifest(), "initial_corpus_sha256": corpus,
        "packages": {p: importlib.metadata.version(p) for p in ("onnxruntime","numpy","tokenizers","psutil")},
        "counts": dict(counts), "queries": observations, "queries_completed": len(observations),
        "queries_unsupported_or_failed": len(observations) - len(times), "supported_latency": latency(times),
        "max_pending_at_admission": dict(queues), "revocations": restart, "cleanup": resources.cleanup(),
        "resources": samples, "peak_sampled_rss_sum_bytes": max(r["rss_sum_bytes"] for r in samples),
        "peak_sampled_rss_by_role": {role: max((p["rss_bytes"] for row in samples for p in row["processes"]
                                                 if p["role"] == role), default=None)
                                     for role in ("runner","retrieval","intake")},
        "temperature_sensor": str(thermal.sensor) if thermal.sensor else None,
        "throttle_probe_available": bool(thermal.command),
        "digital_playback": {**audio.counts, "sample_rate": 24000, "callback_ms": 20,
                             "sha256": audio.checksum.hexdigest(), "queue_after_close": audio.buffer.size},
        "device_audio_underruns": None, "acoustic_capture": None, "substantive_audible_onset_ms": None,
        "rendering_and_ocr_load": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--profile", choices=["smoke", "pi5-30m"], default="smoke")
    parser.add_argument("--duration-seconds", type=float, help="override the 8 or 1800 second profile")
    parser.add_argument("--sample-seconds", type=float, default=1.)
    parser.add_argument("--hardware-manifest", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    duration = args.duration_seconds if args.duration_seconds is not None else (
        1800 if args.profile == "pi5-30m" else 8)
    if not 1 <= duration <= 7200 or not .1 <= args.sample_seconds <= 10:
        parser.error("duration must be 1–7200 seconds and sample interval 0.1–10 seconds")
    report = asyncio.run(measure(args.model, duration, args.sample_seconds, hardware_manifest(args.hardware_manifest)))
    report["profile"] = args.profile
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8")
    if (not report["supported_latency"]["observations"] or not report["counts"].get("published_builds")
            or not report["digital_playback"].get("overlap_frames") or report["cleanup"]["live_after_close"]
            or report["cleanup"]["unverified_after_close"]
            or report["cleanup"]["host_fd_before"] != report["cleanup"]["host_fd_after"]):
        raise SystemExit("Concurrent smoke did not demonstrate all three workloads and worker cleanup")


if __name__ == "__main__":
    main()
