import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


class QualificationTests(unittest.TestCase):
    def test_manifest_limits_to_declared_hardware_fields(self):
        from benchmarks.voice_rag.qualification import hardware_manifest

        with TemporaryDirectory() as directory:
            path = Path(directory) / "hardware.json"
            path.write_text(json.dumps({"power": "5 A fixture", "cooling": "fan"}))
            self.assertEqual(hardware_manifest(path)["cooling"], "fan")
            path.write_text(json.dumps({"api_key": "fixture"}))
            with self.assertRaises(ValueError):
                hardware_manifest(path)

    def test_p95_requires_one_hundred_successful_observations(self):
        from benchmarks.voice_rag.qualification import latency

        self.assertEqual(latency([1.] * 99)["p95_ms"], None)
        self.assertEqual(latency(range(1, 101))["p95_ms"], 95)

    def test_pcm_on_time_refills_do_not_create_underruns(self):
        from benchmarks.voice_rag.qualification import AudioProbe

        probe = AudioProbe()
        probe.start(0)
        for milliseconds in range(0, 400, 7):
            now = milliseconds / 1000
            if probe.buffer.size:
                probe.consume(now, True, True)
            probe.produce(now)
            probe.consume(now, True, True)
        self.assertEqual(probe.counts["digital_underrun_frames"], 0)

    def test_synthetic_pcm_clock_counts_starvation_and_late_frames(self):
        from benchmarks.voice_rag.qualification import AudioProbe, FRAME

        probe = AudioProbe()
        probe.start(0)
        probe.produce(0)
        probe.consume(0, True, True)
        self.assertEqual(probe.counts["overlap_frames"], 1)
        self.assertEqual(probe.counts["pcm_bytes"], len(FRAME))
        probe.consume(.16, True, True)
        self.assertGreater(probe.counts["digital_underrun_frames"], 0)
        self.assertGreater(probe.counts["late_callback_frames"], 0)
        probe.stop()
        self.assertEqual(probe.buffer.size, 0)
