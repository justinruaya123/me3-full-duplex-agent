"""Resolve Windows microphone choices without persisting PortAudio indices."""

import hashlib
import json
import os
from collections import Counter
from dataclasses import dataclass

from .pi_audio_device import RATE


@dataclass(frozen=True)
class Microphone:
    key: str
    label: str
    index: int


def list_devices(audio=None):
    import pyaudio

    owns_audio = audio is None
    if owns_audio:
        audio = pyaudio.PyAudio()
    try:
        choice = os.environ.get("ME3_SPEAKER_DEVICE_INDEX")
        speaker = (audio.get_device_info_by_index(int(choice)) if choice
                   else audio.get_default_output_device_info())
        host = audio.get_host_api_info_by_index(speaker["hostApi"])["name"]
        devices = []
        for index in range(audio.get_device_count()):
            info = audio.get_device_info_by_index(index)
            if info["hostApi"] != speaker["hostApi"] or not info["maxInputChannels"]:
                continue
            try:
                supported = audio.is_format_supported(
                    RATE, input_device=index, input_channels=1,
                    input_format=pyaudio.paInt16, output_device=speaker["index"],
                    output_channels=1, output_format=pyaudio.paInt16,
                )
            except (OSError, ValueError):
                continue
            if supported:
                name = info["name"]
                key = hashlib.sha256(f"{host}\0{name}".encode()).hexdigest()
                devices.append(Microphone(key, name, index))
        counts = Counter(device.key for device in devices)
        return [device for device in devices if counts[device.key] == 1]
    finally:
        if owns_audio:
            audio.terminate()


def resolve_choice(key, devices):
    if key is None:
        raise ValueError("Choose a microphone in Beemo's Settings first.")
    for device in devices:
        if device.key == key:
            return device.index
    raise ValueError("The selected microphone is unavailable. Choose it again in Settings.")


def read_choice(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, str) else None


def save_choice(path, key):
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(key), encoding="utf-8")
    scratch.replace(path)
