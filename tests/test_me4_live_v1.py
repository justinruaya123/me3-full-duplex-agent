import asyncio
from dataclasses import replace
import unittest
from unittest.mock import patch

from integrations.me4 import live
from me3.incremental import TranscriptRevision
from me3.ownership import MIN_REFERENCE_BYTES, OwnershipGate, VoiceEvidence


class Verifier:
    def __init__(self):
        self.evidence = VoiceEvidence("owner", True, True, False)

    async def clean_sample(self, pcm):
        return len(pcm) >= MIN_REFERENCE_BYTES

    async def enroll(self, pcm):
        return await self.clean_sample(pcm)

    async def verify(self, owner, pcm, text):
        return self.evidence


class LiveBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pcm = bytes(MIN_REFERENCE_BYTES)
        self.verifier = Verifier()
        self.gate = OwnershipGate("live", "hey beemo wake up")
        self.status = []
        self.router = live.DelegatedTurns(
            self.gate, self.verifier, "owner", self.status.append, hint_wait=0.01
        )
        self.turn = TranscriptRevision(
            "live", "ask", 1, "What is in my slides?", 6, 8,
            committed=True, capture_ended=True,
        )

    async def route(self, event, valid=lambda: True):
        return await self.router.route(event, self.pcm, origin_ms=100, valid=valid)

    async def enroll(self):
        await self.route(replace(self.turn, text="Hey, Beemo, wake up!", start=0, end=2))
        self.router.arm()
        await self.route(replace(self.turn, text="This is my enrollment sample.", start=3, end=5))

    async def test_verified_completed_turn_routes_once_with_local_text(self):
        await self.enroll()
        self.router.offer("hint", 8200)
        self.assertEqual(await self.route(self.turn), "hint")
        self.assertFalse(self.router.offer("hint", 8300))
        self.assertIsNone(await self.route(self.turn))

    async def test_hint_without_enrollment_or_stable_assigned_turn_cannot_route(self):
        self.router.offer("early", 200)
        self.assertIsNone(await self.route(replace(self.turn, start=0, end=0.3)))
        await self.enroll()
        self.router.offer("hint", 8200)
        self.assertIsNone(await self.route(replace(self.turn, committed=False)))
        self.assertIsNone(await self.route(replace(self.turn, session_id="previous")))
        self.assertIsNone(await self.route(replace(self.turn, capture_ended=False)))
        self.assertEqual(await self.route(self.turn), "hint")

    async def test_mixed_and_unknown_addressee_fail_closed(self):
        await self.enroll()
        self.router.offer("hint", 8200)
        self.verifier.evidence = VoiceEvidence("owner", True, True, True)
        self.assertIsNone(await self.route(self.turn))
        self.verifier.evidence = VoiceEvidence("owner", True, None, False)
        self.assertIsNone(await self.route(self.turn))
        self.assertIsNone(await self.route(replace(self.turn, start=10, end=12)))

    async def test_hint_can_arrive_after_local_commit(self):
        await self.enroll()
        waiting = asyncio.create_task(self.route(self.turn))
        await asyncio.sleep(0)
        self.assertFalse(waiting.done())
        self.router.offer("old", 300)
        self.router.offer("matched", 8200)
        self.assertEqual(await waiting, "matched")

    async def test_new_capture_supersedes_waiting_route(self):
        await self.enroll()
        current = True
        waiting = asyncio.create_task(self.route(self.turn, lambda: current))
        await asyncio.sleep(0)
        current = False
        self.router.offer("matched", 8200)
        self.assertIsNone(await waiting)

    async def test_acknowledgment_cannot_route(self):
        await self.enroll()
        self.router.offer("hint", 8200)
        self.assertIsNone(await self.route(replace(self.turn, text="Yeah.")))

    async def test_media_emits_commit_and_routes_reply_without_confirmation(self):
        await self.enroll()
        commands = asyncio.Queue()
        records = asyncio.Queue()
        messages = asyncio.Queue()

        class Session:
            @property
            async def socket(self):
                yield {"type": "session.delegation.created", "offset_ms": 8200,
                       "delegation": {"target": "client", "id": "hint"}}
                await asyncio.Future()

            @staticmethod
            def _event(record):
                return record

            async def send_audio(self):
                await asyncio.Future()

            async def send(self, message):
                messages.put_nowait(message)

        async def capture(_frames, _session, router, commit):
            ident = await router.route(self.turn, self.pcm, origin_ms=100, valid=lambda: True)
            if ident is not None:
                commit(ident, self.turn.text, 8100, vad_end=8.125)
            await asyncio.Future()

        def record(kind, **fields):
            records.put_nowait((kind, fields))

        with patch.object(live, "verified_capture", capture), patch.object(live, "emit", record):
            task = asyncio.create_task(live.media(Session(), None, commands, self.router))
            try:
                async with asyncio.timeout(2):
                    received = [await records.get() for _ in range(5)]
                    self.assertEqual([kind for kind, _ in received],
                                     ["ready", "revised", "onset", "final", "commit"])
                    commit = received[-1][1]
                    self.assertEqual(commit, {
                        "id": "1", "text": "What is in my slides?", "epoch": 1,
                        "user_audio_end_ns": 8_125_000_000,
                    })
                    commands.put_nowait({"op": "say", "text": "The slides cover CNNs.", "epoch": 1})
                    reply = await messages.get()
                    self.assertEqual(reply["delegation_id"], "hint")
                    self.assertEqual(reply["content"], "The local result is in the console.")
                    commands.put_nowait({"op": "close"})
                    await task
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_unconfigured_voice_rejects_hint_with_an_explicit_reply(self):
        commands = asyncio.Queue()
        messages = asyncio.Queue()

        class Session:
            @property
            async def socket(self):
                yield {"type": "session.delegation.created", "offset_ms": 8200,
                       "delegation": {"target": "client", "id": "blocked"}}
                await asyncio.Future()

            @staticmethod
            def _event(event):
                return event

            async def send_audio(self):
                await asyncio.Future()

            async def send(self, message):
                messages.put_nowait(message)

        with patch.object(live, "microphone_frames") as frames, patch.object(live, "emit") as emit:
            async def wait_for_close(*_args):
                await asyncio.Future()
                yield b""

            frames.side_effect = wait_for_close
            task = asyncio.create_task(live.media(Session(), None, commands))
            try:
                reply = await asyncio.wait_for(messages.get(), .5)
                self.assertEqual(reply["delegation_id"], "blocked")
                self.assertIn("speaker verification", reply["content"])
                self.assertFalse(any(call.args[0] == "commit" for call in emit.call_args_list))
            finally:
                commands.put_nowait({"op": "close"})
                await task

    async def test_observed_document_turn_quiets_unbound_native_audio_without_delegation(self):
        await self.document_audio_probe(strict=False, expected=["ordinary"])

    async def test_explicit_document_session_mutes_even_pretranscript_provider_audio(self):
        await self.document_audio_probe(strict=True, expected=[])

    async def document_audio_probe(self, *, strict, expected):
        from unittest.mock import Mock

        commands = asyncio.Queue()
        device = Mock()
        finished = asyncio.Event()
        class Session:
            @property
            async def socket(self):
                yield {"type":"session.output_audio.delta", "delta":"ordinary"}
                yield {"type":"session.input_transcript.delta", "delta":"According to my text"}
                yield {"type":"session.input_transcript.delta", "delta":"book, which value is correct?"}
                yield {"type":"session.output_audio.delta", "delta":"unsupported"}
                yield {"type":"session.output_transcript.delta", "delta":"invented source answer"}
                finished.set()
                await asyncio.Future()

            @staticmethod
            def _event(message):
                return message

            async def send_audio(self):
                await asyncio.Future()

        async def frames(*_):
            await asyncio.Future()
            yield b""

        with (patch.dict("os.environ", {"ME4_LIVE_DOCUMENT_MODE": "1" if strict else "0"}),
              patch.object(live, "microphone_frames", frames), patch.object(live, "emit") as emit):
            run = asyncio.create_task(live.media(Session(), device, commands))
            try:
                await asyncio.wait_for(finished.wait(), 2)
                self.assertEqual([c.args[0] for c in device.native_audio.call_args_list], expected)
                device.clear.assert_called_once()
                self.assertFalse(any(c.args[0] == "commit" for c in emit.call_args_list))
                self.assertFalse(any(c.kwargs.get("text") == "invented source answer" for c in emit.call_args_list))
                self.assertTrue(any(c.args[0] == "document_output_blocked" for c in emit.call_args_list))
            finally:
                commands.put_nowait({"op":"close"})
                await run
