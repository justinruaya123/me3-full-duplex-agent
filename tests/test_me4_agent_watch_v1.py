import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from integrations.me4 import backend


class StreamingWorker:
    on_text_delta = None

    def __init__(self):
        self.started = asyncio.Event()
        self.finish = asyncio.Event()

    async def run(self, _prompt, workspace):
        if self.on_text_delta:
            self.on_text_delta(workspace, "Pi worker is drafting.")
        self.started.set()
        await self.finish.wait()
        return "Verified result."


class AgentsWatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_only_watch_does_not_create_a_supervisor(self):
        with TemporaryDirectory() as directory, patch.object(backend, "worker", return_value=object()):
            state = Path(directory) / "state"
            host = backend.Host({"ME4_STATE_DIR": str(state)})
            self.addAsyncCleanup(host.close)
            with patch.object(backend, "emit") as emit:
                await host.dispatch({"op": "jobs", "watch": True})
            self.assertFalse(state.exists())
            self.assertEqual(emit.call_args.args[0], {"kind": "jobs", "jobs": [], "watch": True})

    async def test_agents_receive_live_worker_output_and_the_completed_result(self):
        with TemporaryDirectory() as directory:
            worker = StreamingWorker()
            with patch.object(backend, "worker", return_value=worker):
                host = backend.Host({"ME4_STATE_DIR": directory, "ME3_PI_OWNER": "alice"})
                other = backend.Host({"ME4_STATE_DIR": directory, "ME3_PI_OWNER": "bob"})
                observer = backend.Host({"ME4_STATE_DIR": directory, "ME3_PI_OWNER": "alice"})
            try:
                with patch.object(backend, "emit") as emit:
                    await host.dispatch({"op": "task", "text": "Draft a test", "request_id": "r"})
                    await asyncio.wait_for(worker.started.wait(), 1)
                    await host.dispatch({"op": "jobs", "watch": True})
                    job, = emit.call_args.args[0]["jobs"]
                    self.assertEqual(job["status"], "running")
                    self.assertEqual(job["text"], "Pi worker is drafting.")

                    await other.dispatch({"op": "jobs", "watch": True})
                    self.assertEqual(emit.call_args.args[0]["jobs"], [])
                    await observer.dispatch({"op": "jobs", "watch": True})
                    self.assertEqual(emit.call_args.args[0]["jobs"][0]["status"], "running")
                    self.assertIsNone(observer.supervisor)

                    worker.finish.set()
                    await asyncio.wait_for(host.supervisor.wait(job["id"]), 1)
                    await observer.dispatch({"op": "jobs", "watch": True})
                    completed, = emit.call_args.args[0]["jobs"]
                    self.assertEqual(completed["status"], "completed")
                    self.assertEqual(completed["text"], "Verified result.")
            finally:
                worker.finish.set()
                await host.close()
