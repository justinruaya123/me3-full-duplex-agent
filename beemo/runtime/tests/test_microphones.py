import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from me3 import microphones
from me3 import deepgram


class DeviceList:
    def __init__(self, names):
        self.names = names

    def get_default_output_device_info(self):
        return {"index": 20, "hostApi": 0}

    def get_device_count(self):
        return len(self.names)

    def get_device_info_by_index(self, index):
        return {"name": self.names[index], "hostApi": 0, "maxInputChannels": 1}

    def get_host_api_info_by_index(self, index):
        return {"name": "Windows audio"}

    def is_format_supported(self, rate, **configuration):
        return True


class MicrophoneTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.dict("os.environ", {"ME3_SPEAKER_DEVICE_INDEX": ""})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_saved_choice_resolves_same_microphone_after_renumbering(self):
        before = microphones.list_devices(DeviceList(["Headset", "Webcam"]))
        after = microphones.list_devices(DeviceList(["Webcam", "Headset"]))
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "mic.json"
            microphones.save_choice(path, before[0].key)
            key = microphones.read_choice(path)
            self.assertEqual(microphones.resolve_choice(key, after), 1)
            with self.assertRaisesRegex(ValueError, "unavailable"):
                microphones.resolve_choice(key, microphones.list_devices(DeviceList(["Webcam"])))

    def test_duplicate_labels_are_not_selectable_as_a_single_device(self):
        devices = microphones.list_devices(DeviceList(["Identical", "Headset", "Identical"]))
        self.assertEqual([device.label for device in devices], ["Headset"])

    def test_forgetting_a_microphone_clears_the_saved_preselection(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "mic.json"
            microphones.save_choice(path, "key")
            microphones.save_choice(path, None)
            self.assertIsNone(microphones.read_choice(path))


class DeepgramConfigurationTests(unittest.TestCase):
    def test_added_key_is_visible_without_restarting_beemo(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(
            "os.environ", {"ME3_CLIENT_HOME": root, "DEEPGRAM_API_KEY": ""},
        ):
            env = Path(root) / ".env"
            self.assertEqual(deepgram.configured_key(), "")
            env.write_text("DEEPGRAM_API_KEY=unit-test-value\n", encoding="utf-8")
            self.assertEqual(deepgram.configured_key(), "unit-test-value")
            env.write_text("DEEPGRAM_API_KEY=\n", encoding="utf-8")
            self.assertEqual(deepgram.configured_key(), "")


if __name__ == "__main__":
    unittest.main()
