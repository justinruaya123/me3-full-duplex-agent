"""Ownership is explicit evidence, never inferred from wake or VAD."""

import asyncio
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

from test_duplex_v1 import Backend, Jobs

from me3.duplex import DuplexController
from me3.incremental import TranscriptRevision


class OwnershipTests(unittest.TestCase):
    def test_wake_is_not_identity_and_enrollment_is_deliberate(self):
        from me3.ownership import OwnershipGate, VoiceEvidence

        gate = OwnershipGate("session", "hello agent")
        self.assertTrue(gate.wake("hello agent", bytes(64000)))
        evidence = VoiceEvidence("alice", True, True, False)
        self.assertFalse(gate.authorize(evidence))
        with self.assertRaises(RuntimeError):
            gate.enroll(
                "alice",
                duration=3,
                clean=True,
                wake_evidence=VoiceEvidence("alice", True, True, False),
            )
        gate.begin_enrollment()
        with self.assertRaises(ValueError):
            gate.enroll(
                "alice",
                duration=0.3,
                clean=True,
                wake_evidence=VoiceEvidence("alice", True, True, False),
            )
        gate.enroll(
            "alice",
            duration=3,
            clean=True,
            wake_evidence=VoiceEvidence("alice", True, True, False),
        )
        self.assertTrue(gate.authorize(evidence))
        self.assertFalse(gate.wake("hello agent", bytes(64000)))
        self.assertEqual(gate.owner, "alice")

    def test_unknown_mixed_nonowner_and_side_talk_cannot_authorize(self):
        from me3.ownership import OwnershipGate, VoiceEvidence

        gate = OwnershipGate("session", "hello agent")
        gate.wake("hello agent", bytes(64000))
        gate.begin_enrollment()
        gate.enroll(
            "alice",
            duration=3,
            clean=True,
            wake_evidence=VoiceEvidence("alice", True, True, False),
        )
        for evidence in (
            VoiceEvidence("bob", True, True, False),
            VoiceEvidence("alice", False, True, False),
            VoiceEvidence("alice", True, None, False),
            VoiceEvidence("alice", True, False, False),
            VoiceEvidence("alice", True, True, True),
            VoiceEvidence("alice", True, True, None),
        ):
            self.assertFalse(gate.authorize(evidence))
        gate.close()
        self.assertIsNone(gate.owner)
        self.assertFalse(gate.authorize(VoiceEvidence("alice", True, True, False)))

    def test_timeout_and_mute_revoke_authority(self):
        from me3.ownership import OwnershipGate, VoiceEvidence

        now = [0.0]
        gate = OwnershipGate("session", "wake", clock=lambda: now[0], timeout=10)
        gate.wake("wake", bytes(64000))
        gate.begin_enrollment()
        gate.enroll(
            "alice",
            duration=3,
            clean=True,
            wake_evidence=VoiceEvidence("alice", True, True, False),
        )
        now[0] = 11
        self.assertFalse(gate.authorize(VoiceEvidence("alice", True, True, False)))
        self.assertIsNone(gate.owner)


class IngressTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_verified_wake_caller_can_finish_enrollment(self):
        from me3.ownership import (
            HTTPVoiceVerifier,
            OwnershipGate,
            capture_wake,
            enroll_reference,
        )

        wake_audio = b"wa" * 32000
        enrollment_audio = b"en" * 32000
        wake = TranscriptRevision("s", "1", 1, "hello agent", 0, 2, True)
        clean = {"clean": True, "mixed": False}
        for match, mixed, addressed, accepted in (
            (False, False, True, False),
            (None, False, True, False),
            (True, True, True, False),
            (True, None, True, False),
            (True, False, None, False),
            (True, False, True, True),
        ):
            with self.subTest(match=match, mixed=mixed, addressed=addressed):
                gate = OwnershipGate("s", "hello agent")
                verifier = HTTPVoiceVerifier("http://localhost", "test")
                verifier._post = AsyncMock(
                    side_effect=[
                        clean,
                        clean,
                        {"match": match, "mixed": mixed, "addressed": addressed},
                    ]
                )
                self.assertTrue(
                    await capture_wake(gate, verifier, wake, wake_audio, lambda: True)
                )
                gate.begin_enrollment()
                self.assertFalse(
                    await capture_wake(
                        gate, verifier, wake, enrollment_audio, lambda: True
                    )
                )
                self.assertEqual(
                    await enroll_reference(
                        gate,
                        verifier,
                        "alice",
                        enrollment_audio,
                        lambda: True,
                    ),
                    accepted,
                )
                action, request = verifier._post.call_args.args
                self.assertEqual(action, "verify")
                self.assertEqual(
                    base64.b64decode(request["query_pcm16_16000"]), wake_audio
                )
                self.assertEqual(
                    base64.b64decode(request["reference_pcm16_16000"]), enrollment_audio
                )
                self.assertEqual(gate.owner, "alice" if accepted else None)
                self.assertEqual(
                    verifier.reference, enrollment_audio if accepted else None
                )
                self.assertFalse(gate.candidate)
                with self.assertRaises(RuntimeError):
                    gate.begin_enrollment()

    async def test_partial_short_noisy_and_late_wakes_cannot_arm_enrollment(self):
        from me3.ownership import HTTPVoiceVerifier, OwnershipGate, capture_wake

        for committed, size, clean, mixed, current in (
            (False, 64000, True, False, True),
            (True, 32000, True, False, True),
            (True, 64000, False, False, True),
            (True, 64000, True, True, True),
            (True, 64000, True, None, True),
            (True, 64000, True, False, False),
        ):
            with self.subTest(
                committed=committed,
                size=size,
                clean=clean,
                mixed=mixed,
                current=current,
            ):
                gate = OwnershipGate("s", "wake")
                verifier = HTTPVoiceVerifier("http://localhost", "test")
                verifier._post = AsyncMock(
                    return_value={"clean": clean, "mixed": mixed}
                )
                event = TranscriptRevision("s", "1", 1, "wake", 0, 2, committed)
                self.assertFalse(
                    await capture_wake(
                        gate,
                        verifier,
                        event,
                        bytes(size),
                        lambda current=current: current,
                    )
                )
                with self.assertRaises(RuntimeError):
                    gate.begin_enrollment()
                self.assertIsNone(verifier.reference)

    async def test_late_or_failed_comparison_erases_both_samples_and_allows_new_wake(
        self,
    ):
        from me3.ownership import HTTPVoiceVerifier, OwnershipGate, enroll_reference

        async def exercise(outcome):
            now, current = 0, True
            gate = OwnershipGate("s", "wake", clock=lambda: now, timeout=10)
            gate.wake("wake", b"wa" * 32000)
            gate.begin_enrollment()
            started, release = asyncio.Event(), asyncio.Event()

            async def post(action, payload):
                if action == "enroll":
                    return {"clean": True, "mixed": False}
                started.set()
                await release.wait()
                if outcome == "provider_error":
                    raise RuntimeError("offline")
                return {"match": True, "addressed": True, "mixed": False}

            verifier = HTTPVoiceVerifier("http://localhost", "test")
            verifier._post = post
            task = asyncio.create_task(
                enroll_reference(
                    gate,
                    verifier,
                    "alice",
                    b"en" * 32000,
                    lambda: current,
                )
            )
            await asyncio.wait_for(started.wait(), 1)
            if outcome == "expiry":
                now = 11
            elif outcome == "mute":
                gate.close()
            elif outcome == "stale":
                current = False
            release.set()
            if outcome == "provider_error":
                with self.assertRaisesRegex(RuntimeError, "offline"):
                    await task
            else:
                self.assertFalse(await task)
            self.assertIsNone(gate.owner)
            self.assertIsNone(gate.candidate)
            self.assertIsNone(verifier.reference)
            self.assertEqual(gate.wake("wake", bytes(64000)), outcome != "mute")

        for outcome in ("expiry", "mute", "stale", "provider_error"):
            with self.subTest(outcome=outcome):
                await exercise(outcome)

    async def test_wrong_session_or_unverified_commit_cannot_delegate(self):
        from me3.ownership import OwnershipGate, SessionIngress, VoiceEvidence

        with tempfile.TemporaryDirectory() as directory:
            jobs = Jobs(Path(directory))
            spoken = []

            async def speak(text):
                spoken.append(text)
                return True

            async def stop():
                pass

            controller = DuplexController(jobs, Backend(), speak, stop)
            gate = OwnershipGate("new-session", "wake")
            ingress = SessionIngress(controller, gate)
            try:
                event = TranscriptRevision(
                    "new-session",
                    "turn",
                    1,
                    "background task build site",
                    0,
                    1,
                    True,
                )
                self.assertEqual(
                    await ingress.accept(
                        event, VoiceEvidence("alice", True, True, False)
                    ),
                    "unverified",
                )
                gate.wake("wake", bytes(64000))
                gate.begin_enrollment()
                gate.enroll(
                    "alice",
                    duration=3,
                    clean=True,
                    wake_evidence=VoiceEvidence("alice", True, True, False),
                )
                old = TranscriptRevision(
                    "old-session",
                    "turn",
                    2,
                    "background task build site",
                    0,
                    2,
                    True,
                )
                self.assertEqual(
                    await ingress.accept(
                        old, VoiceEvidence("alice", True, True, False)
                    ),
                    "stale",
                )
                self.assertFalse(jobs.list())
                self.assertFalse(controller.history)
            finally:
                await controller.close()

    async def test_answer_to_pending_question_is_not_a_backchannel(self):
        with tempfile.TemporaryDirectory() as directory:

            async def speak(text):
                return True

            async def stop():
                pass

            controller = DuplexController(
                Jobs(Path(directory)),
                Backend(),
                speak,
                stop,
                is_playing=lambda: True,
            )
            try:
                controller.pending_question = True
                self.assertEqual(await controller.accept("yes"), "turn")
            finally:
                await controller.close()
