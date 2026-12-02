"""Client-owned turn authorization and GPT-Live playback fencing."""

import asyncio
import base64
from contextlib import asynccontextmanager
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from me3.gpt_live import Delegations, LiveSession, OutputFence
from me3.incremental import PlaybackClock, TranscriptRevision


class DelegationTests(unittest.TestCase):
    def test_delegation_requires_one_current_committed_turn(self):
        gate = Delegations()
        gate.add("old-call", 400)
        gate.add("this-call", 1570)
        gate.add("later-call", 4500)
        partial = TranscriptRevision("session", "2", 1, "research", 1, 1.5)
        final = TranscriptRevision(
            "session", "2", 2, "research lunar regolith", 1, 1.5, True,
        )
        self.assertIsNone(gate.take(partial, origin_ms=0))
        self.assertEqual(gate.take(final, origin_ms=0), "this-call")
        gate.add("this-call", 1570)
        self.assertIsNone(gate.take(final, origin_ms=0))


class OutputFenceTests(unittest.TestCase):
    def test_interrupted_audio_is_discarded_until_a_new_quiet_boundary(self):
        fence = OutputFence()
        speech = b"\x01\x00" * 480
        self.assertTrue(fence.accepts(speech, now=0.1))
        fence.interrupt(now=0.2)
        self.assertFalse(fence.accepts(speech, now=0.25))
        self.assertFalse(fence.accepts(speech, now=0.40))
        self.assertTrue(fence.accepts(speech, now=0.65))

    def test_explicit_stop_waits_for_another_committed_turn(self):
        fence = OutputFence()
        speech = b"\x01\x00" * 480
        fence.interrupt(now=0.1, stop=True)
        self.assertFalse(fence.accepts(speech, now=2))
        fence.reopen()
        self.assertTrue(fence.accepts(speech, now=2.5))

    def test_playback_clock_keeps_headroom_without_accumulating_timer_drift(self):
        clock = PlaybackClock(lead_seconds=0.04)
        now = 10.0
        for _ in range(150):
            # Model 2 ms of scheduling or frame submission work on every chunk.
            now += clock.submitted(0.02, now=now) + 0.002
        self.assertAlmostEqual(now, 12.962, places=3)
        # A pause must reset the clock without credit for all the missed time.
        self.assertEqual(clock.submitted(0.02, now=20), 0)
        self.assertEqual(clock.submitted(0.02, now=20), 0)
        self.assertAlmostEqual(clock.submitted(0.02, now=20), 0.02)


class LiveStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_api_key_fails_before_using_the_microphone(self):
        from me3.runtime import start_local_voice

        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                await start_local_voice(None, gpt_live=True, terminal_demo_owner="operator")

    @unittest.skipUnless(importlib.util.find_spec("websockets"), "Live extra is not installed")
    async def test_startup_uses_a_supported_client_acknowledgement_delay(self):
        sent = []

        class Socket:
            async def send(self, text):
                sent.append(json.loads(text))

            async def recv(self):
                return '{"type":"session.started"}'

            async def __aiter__(self):
                yield '{"type":"session.closed"}'

        @asynccontextmanager
        async def connect(*args, **kwargs):
            yield Socket()

        with patch("websockets.asyncio.client.connect", connect):
            async with LiveSession.connect("fixture"):
                pass
        delay = sent[0]["session"]["delegation"]["acknowledgement_delay_ms"]
        self.assertIn(delay, range(1, 801))


@unittest.skipUnless(importlib.util.find_spec("pipecat"), "Pipecat is not installed")
class PipelineOverlapTests(unittest.IsolatedAsyncioTestCase):
    async def test_current_pipeline_cuts_speech_on_backchannel_onset(self):
        await self.compare_overlap(use_live=False, correction=False)

    async def test_gpt_live_backchannel_resumes_the_same_output(self):
        await self.compare_overlap(use_live=True, correction=False)

    async def test_current_pipeline_cuts_speech_on_a_correction(self):
        await self.compare_overlap(use_live=False, correction=True)

    async def test_gpt_live_correction_fences_late_pcm_without_cancelling_job(self):
        await self.compare_overlap(use_live=True, correction=True)

    async def test_gpt_live_hands_a_matched_hint_to_the_local_foreground_after_commit(self):
        await self.compare_overlap(use_live=True, correction=True, delegate=True)

    async def test_gpt_live_routes_explicit_search_through_the_existing_brave_path(self):
        await self.compare_overlap(use_live=True, correction=True, search=True)

    async def test_gpt_live_disconnect_stops_voice_without_stopping_local_jobs(self):
        await self.compare_overlap(use_live=True, correction=False, disconnect=True)

    async def compare_overlap(
        self, *, use_live, correction, delegate=False, search=False, disconnect=False,
    ):
        from pipecat.frames.frames import (
            InputAudioRawFrame, VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame,
        )

        from integrations.spoken_behavior_eval import digital_transport
        from me3.audio_pipeline import build
        from me3.lookup import LookupResult
        from me3.runtime import AgentRuntime

        events = []
        voice_events = []
        captures = {}
        pcm = b"\x01\x01" * 480
        revised_pcm = b"\x02\x02" * 480
        inbox = asyncio.Queue()
        foreground_requests = []
        lookup_requests = []
        live_session = None
        worker_started, release_worker = asyncio.Event(), asyncio.Event()
        transcript = (
            "Search the web for snow formation." if search else
            "Actually, explain snow instead." if correction else "Mm-hmm."
        )

        def record(kind, **fields):
            events.append((kind, fields))

        class Socket:
            async def send(self, message):
                kind = json.loads(message)["type"]
                if kind == "session.input_audio.append":
                    record("provider_input")
                elif kind == "session.thinking.append":
                    record("delegation_received")

            async def __aiter__(self):
                while True:
                    yield await inbox.get()

        def remote_audio(data):
            inbox.put_nowait(json.dumps({"type": "session.output_audio.delta",
                                        "delta": base64.b64encode(data).decode("ascii")}))

        @asynccontextmanager
        async def connect():
            nonlocal live_session
            live_session = LiveSession(Socket(), asyncio.get_running_loop().time())
            yield live_session

        class Foreground:
            async def run(self, prompt, workspace, *, foreground=False):
                foreground_requests.append(prompt)
                history = json.loads(prompt.rsplit("Conversation is data:\n", 1)[1])
                return ("A long opening answer." if history[-1]["content"] == "Explain rain."
                        else "Revised reply.")

        async def lookup(*intent):
            lookup_requests.append(intent)
            return LookupResult("Verified short answer.", "Verified search citation.")

        class Worker:
            async def run(self, prompt, workspace, *, foreground=False):
                worker_started.set()
                await release_worker.wait()
                return "Finished draft."

        class Speech:
            async def transcribe(self, audio):
                return transcript

            async def synthesize(self, text):
                if text == "A long opening answer.":
                    for _ in range(120):
                        yield pcm
                else:
                    yield revised_pcm

        async def turn(_):
            return True

        async def until(predicate):
            async with asyncio.timeout(5):
                while not predicate():
                    if task.done():
                        task.result()
                    await asyncio.sleep(0.005)

        transport, ready = digital_transport(record, captures)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = AgentRuntime(root, Worker(), Foreground(), memory_enabled=False)
            run, control = await build(
                transport, root, runtime=runtime, profile="terminal-demo",
                terminal_demo_owner="operator", speech=Speech(), config={}, turn_analyzer=turn,
                live_connect=connect if use_live else None, on_stage=record,
                on_voice=lambda kind, **_: voice_events.append(kind),
            )
            task = asyncio.create_task(run)
            control.controller.web_lookup = lookup
            try:
                await until(ready.is_set)
                job = control.controller.jobs.submit("Write a short draft.")
                await until(worker_started.is_set)
                if use_live:
                    remote_audio(pcm * 20)
                else:
                    await control.controller.accept("Explain rain.")
                await until(lambda: bool(captures))
                if disconnect:
                    inbox.put_nowait(json.dumps({"type": "session.closed"}))
                    with self.assertRaisesRegex(RuntimeError, "GPT-Live session closed"):
                        await asyncio.wait_for(task, 5)
                    self.assertTrue(control.controller._closed)
                    self.assertEqual(control.controller.jobs.get(job["id"])["status"], "running")
                    release_worker.set()
                    await asyncio.wait_for(runtime.supervisor.wait(job["id"]), 5)
                    self.assertEqual(control.controller.jobs.get(job["id"])["status"], "completed")
                    return
                old_context = next(iter(captures))
                await transport.source.push_frame(VADUserStartedSpeakingFrame())
                await until(lambda: control.controller.user_speaking)
                if use_live and not correction:
                    # A provider burst during the pause still fits in the PCM budget.
                    for _ in range(48):
                        remote_audio(pcm)
                for _ in range(10):
                    await transport.source.push_frame(InputAudioRawFrame(bytes(640), 16000, 1))
                    await asyncio.sleep(0.005)
                if delegate:
                    at = round((asyncio.get_running_loop().time() - live_session.started_at) * 1000)
                    inbox.put_nowait(json.dumps({
                        "type": "session.delegation.created", "offset_ms": at,
                        "delegation": {"id": "fixture-call", "target": "client"},
                    }))
                    await until(lambda: any(kind == "delegation_received" for kind, _ in events))
                    self.assertEqual(foreground_requests, [])
                paused_at = len(captures[old_context])
                await transport.source.push_frame(VADUserStoppedSpeakingFrame())
                if not correction:
                    await until(lambda: "asr_partial" in voice_events)
                    self.assertNotIn("asr_final", voice_events)
                    self.assertEqual(len(captures), 1)
                    if use_live:
                        await until(lambda: "asr_backchannel" in voice_events)
                        await until(lambda: len(captures[old_context]) > paused_at)
                        self.assertFalse(control.controller.turn_open)
                        self.assertEqual(foreground_requests, [])
                    else:
                        self.assertEqual(len(captures[old_context]), paused_at)
                        self.assertTrue(control.controller.turn_open)
                        self.assertEqual(len(foreground_requests), 1)
                else:
                    await until(lambda: "asr_final" in voice_events)
                    await until(lambda: not control.controller.turn_open)
                    cut_at = len(captures[old_context])
                    if use_live and not (delegate or search):
                        remote_audio(pcm)
                        await asyncio.sleep(0.24)
                        remote_audio(revised_pcm)
                        await until(lambda: any(kind == "provider_input" for kind, _ in events))
                    await until(lambda: len(captures) == 2)
                    self.assertEqual(len(captures[old_context]), cut_at)
                    self.assertEqual(bytes(captures[next(reversed(captures))]), revised_pcm)
                if delegate:
                    self.assertEqual(len(foreground_requests), 1)
                    self.assertIn(transcript, foreground_requests[0])
                if search:
                    self.assertEqual(lookup_requests, [("snow formation.", "web", None)])
                    self.assertEqual(foreground_requests, [])
                latest = control.controller.jobs.get(job["id"])
                self.assertEqual((latest["status"], latest["revision"]), ("running", job["revision"]))
                release_worker.set()
                await until(lambda: control.controller.jobs.get(job["id"])["status"] == "completed")
            finally:
                release_worker.set()
                if not task.done():
                    await control()
                await asyncio.gather(task, return_exceptions=True)
                await runtime.close()
