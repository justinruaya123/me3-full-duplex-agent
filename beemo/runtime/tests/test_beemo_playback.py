import asyncio
import os
import unittest
from unittest.mock import AsyncMock, Mock, patch

from me3.bmo import ROOT
from me3.local_tts import LocalBmo


class BeemoPlaybackTests(unittest.IsolatedAsyncioTestCase):
    def test_beemo_removes_only_initial_padding_and_keeps_soft_attack(self):
        from me3 import local_tts
        from array import array
        quiet = array("h", [0] * 12000)
        onset = array("h", [18] * 720 + [-129, 400, 800] + [0] * 700)
        data = (quiet + onset).tobytes()
        trimmed = local_tts.trim_synthesis_lead(data)
        self.assertTrue(trimmed.endswith(onset.tobytes()))
        self.assertLess(len(trimmed), len(data) // 2)
        self.assertEqual(local_tts.trim_synthesis_lead(onset.tobytes()), onset.tobytes())

    async def test_late_vad_onset_preserves_contiguous_audio_and_fences_older_sound(self):
        import time
        from types import SimpleNamespace
        from pipecat.audio.vad.vad_analyzer import VADState
        from me3 import parakeet_voice as media

        older = bytes([16, 2]) * 320
        silence = bytes(640)
        onset = bytes([32, 4]) * 320
        audio = [older] * 14 + [silence] * 22 + [onset] * 50
        for own_output in (False, True):
            with self.subTest(own_output=own_output):
                u = SimpleNamespace(id="one")
                stream = Mock(current=None, begin=AsyncMock(return_value=u), audio=AsyncMock(),
                              pace_audio=False)
                vad = Mock(analyze_audio=AsyncMock(side_effect=[VADState.QUIET] * (len(audio) - 1)
                                                   + [VADState.SPEAKING]))
                now = time.monotonic()
                pb = Mock(task=None, allow_cue=False, device=Mock(capture_time=now,
                          last_audible=now - .3 if own_output else 0.))
                async def frames():
                    for frame in audio:
                        yield frame
                with patch.dict(os.environ, ME4_BEEMO_RUNTIME="fixture"), patch.object(media, "emit"):
                    await media.local_turns(stream, frames(), vad, AsyncMock(), pb)
                sent = [call.args[0] for call in stream.audio.await_args_list]
                self.assertNotIn(older, sent)
                self.assertEqual(sent.count(onset), 12 if own_output else 50)

    async def test_native_asr_endpoint_and_listening_cue_use_independent_evidence(self):
        from types import SimpleNamespace
        from pipecat.audio.vad.vad_analyzer import VADState
        from me3 import parakeet_voice as media

        sentence = "We finished the rehearsal already."
        for partial, final, settled_opening, expect_cue, complete in (
            ("We finished the rehearsal,", sentence, None, False, False),
            ("We finished the rehearsal,", "We finished the rehearsal, but", None, False, False),
            ("Could you tell me the", sentence, None, False, False),
            ("Could you tell me the", sentence, 76, False, False),
            ("We finished the rehearsal and", sentence, 105, True, False),
            ("Where can we rehearse?", "Where can we rehearse?", None, False, True),
            ("Where can we rehearse", "Where can we rehearse", None, False, True),
        ):
            with self.subTest(partial=partial, final=final):
                u = SimpleNamespace(id="u", frames=0, text=partial, revision=1,
                                    settled_text="", finalized_frames=0, endpoint_frames=0)
                stream = Mock(current=None)
                async def begin():
                    stream.current = u
                    return u
                async def audio(frame):
                    u.frames += 1
                    if u.frames == 109 and settled_opening is not None:
                        u.settled_text = partial
                        u.finalized_frames = settled_opening
                    if u.frames == 124:
                        u.text = u.settled_text = partial if complete else sentence
                        u.finalized_frames = u.endpoint_frames = 109
                async def finish():
                    stream.current = None
                    return final
                stream.begin, stream.audio, stream.finish = begin, audio, finish
                vad = Mock(analyze_audio=AsyncMock(side_effect=[
                    VADState.SPEAKING] * 105 + [VADState.QUIET] * 39))
                pb = Mock(task=None, allow_cue=True, awaiting_answer=False, overlap=False,
                          epoch=1, last_reply_end=float("-inf"), device=Mock(last_audible=0.))
                pb.cut = AsyncMock()
                async def frames():
                    for _ in range(144):
                        await asyncio.sleep(0)
                        yield bytes(640)
                with (patch.dict(os.environ, ME4_BEEMO_RUNTIME="fixture"),
                      patch.object(media, "emit") as emit):
                    await media.local_turns(stream, frames(), vad, AsyncMock(return_value=complete), pb)
                self.assertEqual(pb.acknowledge.called, expect_cue)
                kinds = [call.args[0] for call in emit.call_args_list]
                accepted = final == sentence or complete
                self.assertIn("commit" if accepted else "discard", kinds)
                self.assertEqual(pb.cut.await_count, int(accepted))
                if complete:
                    self.assertEqual(u.frames, 124)

    async def test_me4_loads_piper_before_media_ready(self):
        from me3 import deepgram, parakeet_voice as media

        order = []
        engine = Mock(voice="bmo", start=AsyncMock(side_effect=lambda: order.append("load")),
                      close=AsyncMock())
        stream = Mock(connect=AsyncMock(), close=AsyncMock(),
                      fault=asyncio.get_running_loop().create_future())
        def emit(kind, **fields):
            order.append(kind)
        with (patch.dict(os.environ, {"ME3_VOICE_TTS": "bmo", "ME3_ASR_BACKEND": "deepgram",
                                      "ME3_FDBENCH_URL": "", "ME4_BEEMO_RUNTIME": "fixture"}),
              patch.object(deepgram, "configured_key", return_value="fixture"),
              patch.object(deepgram, "DeepgramStream", return_value=stream),
              patch.object(media, "LocalBmo", return_value=engine),
              patch.object(media, "SmartTurn", return_value=Mock(close=AsyncMock())),
              patch("pipecat.audio.vad.silero.SileroVADAnalyzer", return_value=Mock(cleanup=AsyncMock())),
              patch.object(media, "emit", side_effect=emit),
              patch.object(media, "local_turns", new=AsyncMock()),
              patch.object(media, "commands", new=AsyncMock())):
            await media.run(fixture=True)
        self.assertEqual(order, ["load", "ready"])
        engine.synthesize.assert_not_called()
        engine.close.assert_awaited_once()

    async def test_native_worker_synthesizes_a_mic_check(self):
        from pathlib import Path
        from me3.bmo import PINS, verify
        root = Path(os.environ.get("ME3_BMO_DIR", ROOT))
        for name in PINS:
            self.assertTrue(verify(root / name), name)
        voice = LocalBmo(root)
        try:
            pcm = b"".join([chunk async for chunk in voice.synthesize("Yes, I can hear you.")])
            self.assertTrue(pcm and any(pcm))
        finally:
            await voice.close()


class AddressedTurnTests(unittest.TestCase):
    def test_uncertain_household_address_requires_a_shared_status_and_elliptical_followup(self):
        from me3.addressee import discard_reason

        heard = ("roomy", .55)
        status = "Roomy dryer is broken again. Laundry?"
        self.assertIsNotNone(discard_reason(status, [], opening_word=heard))
        for text, opening, invited in (
            (status, None, False), (status, ("roomy", .96), False), (status, heard, True),
            ("Beemo, " + status, heard, False), (status, ("dryer", .42), False),
            ("Roomy apartments have more space. Thoughts?", heard, False),
            ("Roomy washer is broken again. Suggestions?", heard, False),
            ("Roomy dryer is broken again. Can you book a repair?", heard, False),
            ("Find a roomy dryer for me.", heard, False),
        ):
            with self.subTest(text=text, opening=opening):
                self.assertIsNone(discard_reason(text, [], opening_word=opening, invited=invited))

    def test_vocative_can_introduce_an_observation_or_question(self):
        from me3.addressee import discard_reason

        for text in ("Hey Evelyn, you left your notebook here.",
                     "carlos, this train is packed!", "Roommate, dinner is ready.",
                     "Nadia, your alarm is ringing."):
            with self.subTest(text=text):
                self.assertEqual(discard_reason(text, []), "other addressee")
        for text in ("Did Evelyn leave her notebook?", "Nadia, is she the author?",
                     "Evelyn, how do you pronounce that name?", "Well, this train is packed.",
                     "Hey Beemo, your alarm is ringing.", "Tell Carlos, dinner is ready."):
            with self.subTest(text=text):
                self.assertIsNone(discard_reason(text, []))
        self.assertIsNone(discard_reason("Evelyn, dinner is ready.", [], wake="Evelyn"))

    def test_asr_boundaries_and_topic_lists(self):
        from me3.addressee import discard_reason
        for text in ("Hey, Evelyn. Your phone is ringing.", "Tomas you left your keys.",
                     "Elena cat's eating your breakfast.", "Mateo supper's ready. Bring chairs."):
            with self.subTest(text=text):
                self.assertEqual(discard_reason(text, []), "other addressee")
        for text in ("Violet, amber or jade: which would you choose?",
                     "June, July, and August are available.", "Rosa wrote you a letter.",
                     "Hey Beemo. Your phone is ringing.", "Hope you are doing well.",
                     "Maya Street's closed. Find another way home."):
            with self.subTest(text=text):
                self.assertIsNone(discard_reason(text, []))

    def test_similar_vowel_pitch_across_pauses_is_not_a_continuous_background_tone(self):
        import numpy as np
        from me3.addressee import discard_reason

        rng = np.random.default_rng(43)
        t = np.arange(640) / 16000
        blocks = []
        for i in range(50):
            amplitude = 110 if i % 4 else 700
            blocks.append(amplitude * np.sin(2 * np.pi * 250 * t + rng.uniform(-np.pi, np.pi)))
        frames = [np.concatenate(blocks).astype("<i2").tobytes()]
        self.assertIsNone(discard_reason("Could you find the next departure?", frames))

    def test_quiet_command_requires_independent_reflection_evidence(self):
        import numpy as np
        from me3.addressee import discard_reason

        rate = 16000
        rng = np.random.default_rng(72)
        t = np.arange(rate * 2) / rate
        speech = rng.normal(0, 430, t.size) * (.55 + .4 * np.sin(2 * np.pi * 3 * t))
        cmd = "Open the calendar."
        self.assertIsNone(discard_reason(cmd, [speech.astype("<i2").tobytes()]))
        for delay_ms in (37, 141):
            delay = rate * delay_ms // 1000
            echo = speech.copy()
            echo[delay:] += .4 * speech[:-delay]
            frames = [echo.astype("<i2").tobytes()]
            self.assertIsNotNone(discard_reason(cmd, frames))
            self.assertIsNone(discard_reason("Hey Beemo, " + cmd, frames))
            self.assertIsNone(discard_reason(cmd, frames, invited=True))

    def test_another_addressee_and_weak_audio_need_corroboration(self):
        import numpy as np
        from me3.addressee import discard_reason

        rng = np.random.default_rng(42)
        rate = 16000
        t = np.arange(rate * 2) / rate
        burst = np.where((t % .4) < .22, 1, .02)
        quiet_speech = rng.normal(0, 600, t.size) * burst
        program = 130 * np.sin(2 * np.pi * 250 * t)
        def check(text, samples, **options):
            wire = np.asarray(samples, dtype="<i2").tobytes()
            return discard_reason(text, [wire], **options)

        self.assertIsNotNone(check("Hey grandma, could you open the window?", quiet_speech * 8))
        self.assertIsNone(check("Tell grandma, could you open the window?", quiet_speech * 8))
        self.assertIsNone(check("I would like to learn Japanese.", quiet_speech))
        self.assertIsNone(check("Can you explain this again?", quiet_speech))
        self.assertIsNotNone(check("Could you explain tomorrow's forecast?", quiet_speech + program))
        self.assertIsNone(check("Hey Beemo, could you explain it?", quiet_speech + program))
        self.assertIsNone(check("Could you explain tomorrow's forecast?", quiet_speech + program, invited=True))
        self.assertIsNotNone(check("I'm going to wash up.", quiet_speech))
        self.assertIsNone(check("I'm going to need help with my bike.", quiet_speech))
        self.assertIsNone(check("I'm going to wash up.", quiet_speech * 8))


if __name__ == "__main__":
    unittest.main()
