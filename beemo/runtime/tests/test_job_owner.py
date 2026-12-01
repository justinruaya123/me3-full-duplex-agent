"""A UI disconnect and a concurrent reconnect share a single local website owner."""
import asyncio
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from me3 import job_service
from me3.voicechat_jobs import VoiceJobs


class WebsiteOwnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_disconnected_client_and_duplicate_submit_preserve_build(self):
        entered, finish = asyncio.Event(), asyncio.Event()
        calls = []

        class WebsiteBackend:
            async def run(self, prompt, workspace, **kwargs):
                calls.append(prompt)
                entered.set()
                await finish.wait()
                return '{"files":{"index.html":"<meta name=viewport content=width=device-width><p>Ready</p>"}}'

        with tempfile.TemporaryDirectory() as temp:
            runtime = Path(temp)
            session = "owner-reconnect"
            directory = job_service.chat_dir(runtime, session)
            def create():
                return VoiceJobs(directory, WebsiteBackend(), lambda _: None)

            async def call(**record):
                return await job_service.request(runtime, session, record)

            with patch.object(job_service, "IDLE_SECONDS", .5):
                service = asyncio.create_task(job_service.serve(directory, create))
                try:
                    async with asyncio.timeout(10):
                        while not (directory / "endpoint.json").exists():
                            await asyncio.sleep(.01)
                        command = dict(op="submit", kind="website", brief="Build a local diagram.", key="one")
                        first = await call(**command)
                        await entered.wait()
                        again, read = await asyncio.gather(call(**command), call(op="status", job=first["id"]))
                        self.assertEqual((again["id"], read["status"]), (first["id"], "running"))
                        await asyncio.sleep(.8)
                        self.assertFalse(service.done())
                        await call(op="cancel", job=first["id"], revision=1)
                        self.assertEqual(len(calls), 1)
                        await service
                finally:
                    finish.set()
                    if not service.done():
                        service.cancel()
                    await asyncio.gather(service, return_exceptions=True)
