import asyncio
import importlib
import os
from tempfile import TemporaryDirectory
import sqlite3
import threading
import time
import unittest
from unittest.mock import patch

from benchmarks.voice_rag.cancellation import count_fds


def hold_forever():
    threading.Event().wait()


def long_sql_scan(marker=None):
    from me3.rag_control import register_sqlite

    conn = sqlite3.connect(":memory:")
    try:
        register_sqlite(conn)

        def first_row():
            if marker:
                with open(marker, "wb", buffering=0) as handle:
                    handle.write(b"1")
            return 1

        conn.create_function("first_row", 0, first_row)
        conn.execute("WITH RECURSIVE n(x) AS (VALUES(first_row()) UNION ALL SELECT x+1 FROM n) "
                     "SELECT sum(x) FROM n").fetchone()
    finally:
        conn.close()


def echo(turn):
    return [turn, os.getpid()]


class CancellationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from integrations.me4.rag_execution import RetrievalExecutor

        self.executor = RetrievalExecutor()
        self.addAsyncCleanup(self.executor.close)
        self.module = "tests.test_rag_cancellation_v1"

    def submit(self, number, function, *args):
        # Discovery can import this file through a temporary top-level module.
        fn = getattr(importlib.import_module(self.module), function.__name__)
        return self.executor.submit({"revision": number}, time.monotonic() + 5, fn, *args)

    @unittest.skipUnless(os.name == "posix", "named pipe admission barrier requires POSIX")
    async def test_stalled_child_and_one_hundred_replacements(self):
        from benchmarks.voice_rag.cancellation import barrier, stalled

        before = count_fds()
        with barrier() as (path, entered):
            first = self.executor.submit(0, time.monotonic() + 5, stalled, path)
            await asyncio.wait_for(entered.get(), 5)
        first_pid = self.executor.pid
        jobs = [first]
        for i in range(1, 101):
            jobs.append(self.submit(i, echo, i))
            self.assertLessEqual(self.executor.pending_count, 1)
            self.assertTrue(jobs[-2].cancelled())
        n, last_pid = await jobs[-1]
        self.assertEqual(n, 100)
        self.assertNotEqual(first_pid, last_pid)
        with self.assertRaises(ProcessLookupError):
            os.kill(first_pid, 0)
        self.assertEqual(self.executor.pending_count, 0)
        await self.executor.close()
        self.assertIsNone(self.executor.pid)
        if before is not None:
            self.assertEqual(count_fds(), before)

    async def test_pending_future_expires_while_process_is_still_starting(self):
        entered, release = asyncio.Event(), asyncio.Event()

        async def startup():
            entered.set()
            await release.wait()

        with patch.object(self.executor, "start", startup):
            self.submit(0, hold_forever)
            await asyncio.wait_for(entered.wait(), 2)
            fn = importlib.import_module(self.module).echo
            pending = self.executor.submit(1, time.monotonic() + 0.02, fn, 1)
            try:
                with self.assertRaises(TimeoutError):
                    await asyncio.wait_for(asyncio.shield(pending), 0.3)
                self.assertTrue(pending.done())
                self.assertEqual(self.executor.pending_count, 0)
            finally:
                release.set()

    async def test_deadline_kills_stalled_native_work_and_restarts(self):
        await self.executor.start()
        fn = importlib.import_module(self.module).hold_forever
        with self.assertRaises(TimeoutError):
            await self.executor.run("turn", time.monotonic() + 0.2, fn)
        self.assertEqual((await self.submit(1, echo, 1))[0], 1)

    @unittest.skipUnless(os.name == "posix", "named pipe admission barrier requires POSIX")
    async def test_sql_progress_interrupt_keeps_worker_warm(self):
        from benchmarks.voice_rag.cancellation import barrier

        with barrier() as (path, entered):
            first = self.submit(0, long_sql_scan, path)
            await asyncio.wait_for(entered.get(), 5)
        pid = self.executor.pid
        self.executor.revoke()
        self.assertTrue(first.cancelled())
        self.assertEqual(await self.submit(1, echo, 1), [1, pid])

    async def test_host_revocation_leaves_authorized_durable_job_running(self):
        from integrations.me4 import backend

        entered, release = asyncio.Event(), asyncio.Event()

        class Job:
            async def run(self, prompt, workspace):
                entered.set()
                await release.wait()
                return "Completed synthetic draft."

        with TemporaryDirectory() as folder:
            with patch.object(backend, "worker", return_value=Job()):
                host = backend.Host({"ME4_STATE_DIR": folder})
            try:
                jobs = host.open_jobs()
                job_id = jobs.submit("Prepare the synthetic draft.")["id"]
                await asyncio.wait_for(entered.wait(), 2)
                phase = importlib.import_module(self.module).hold_forever
                host.pending = asyncio.create_task(host.rag.run(
                    "turn", time.monotonic() + 5, phase))
                await asyncio.wait_for(host.rag.started.wait(), 3)
                await host.dispatch({"op": "revoke"})
                self.assertEqual(jobs.get(job_id)["status"], "running")
                release.set()
                await asyncio.wait_for(host.supervisor.wait(job_id), 2)
                self.assertEqual(jobs.get(job_id)["status"], "completed")
            finally:
                await host.close()

    async def test_background_process_obeys_active_voice_and_foreground_priority(self):
        from integrations.me4.rag_execution import IntakePriority

        priority = IntakePriority()
        priority.attach(self.executor)
        priority.set_voice(True)
        with priority.foreground():
            first = self.submit(0, echo, "page")
            await asyncio.wait_for(self.executor.started.wait(), 5)
            self.assertFalse(first.done())
            priority.set_voice(False)
            self.assertFalse(first.done())
        self.assertEqual((await first)[0], "page")

    async def test_only_local_phases_consume_budget(self):
        from integrations.me4.rag_execution import RetrievalBudget

        budget = RetrievalBudget(milliseconds=250)
        with patch("integrations.me4.rag_execution.time.monotonic",
                   side_effect=[1., 1.125, 20., 20.13]):
            with budget.phase() as first:
                self.assertEqual(first, 1.25)
            with self.assertRaises(TimeoutError):
                with budget.phase() as second:
                    self.assertEqual(second, 20.125)
