import unittest
from unittest.mock import patch

from integrations.me4.project_context import managed_evidence_requests


class RequestedScope(unittest.TestCase):
    @patch("integrations.me4.project_context._courses", return_value={"ee22": ("EE 22", "courses/EE 22")})
    def test_unknown_course_cannot_fall_back_to_default_or_named_peer(self, _):
        for question in ("Compare EE 22 with CS 99 materials", "According to CS99 slides"):
            with self.subTest(question=question), self.assertRaisesRegex(ValueError, "scope_unavailable"):
                managed_evidence_requests(None, question)


class PlaybackAccounting(unittest.IsolatedAsyncioTestCase):
    async def test_adapter_counts_submitted_pcm_separately_from_callback_frames(self):
        import threading
        from types import SimpleNamespace
        from me3 import parakeet_voice

        async def chunks(*_):
            yield bytes(8)
            yield bytes(8)

        device = SimpleNamespace(lock=threading.Lock(), playing=bytearray(), delivered=0,
                                 signal_frames=0, first_reply_signal=None)

        async def partial(_):
            device.delivered += 4
            device.signal_frames += 2

        device.enqueue = partial
        playback = SimpleNamespace(device=device, audio=chunks, observe_output=lambda: None)
        events = []
        with patch.object(parakeet_voice, "emit", side_effect=lambda kind, **fields: events.append((kind, fields))), patch.dict(
            "os.environ", {"ME4_RAG_TRACE": "1"}
        ):
            await parakeet_voice.Playback.speak(playback, "Synthetic speech", receipt="1/first")
        self.assertEqual(events[-1][0], "played")
        self.assertEqual(events[-1][1]["expected_frames"], 8)
        self.assertEqual(events[-1][1]["frames"], 4)
        self.assertIn(("tts_first_pcm", {"receipt":"1/first"}), events)
