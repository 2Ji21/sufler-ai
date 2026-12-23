"""Verify an isolated VB-CABLE loop with a synthetic alternating tone."""
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import wave

from app import ROOT
from audio_cable import play_to_cable
import numpy as np
import pyaudiowpatch as pyaudio


def main():
    with pyaudio.PyAudio() as audio, TemporaryDirectory() as folder:
        devices = [audio.get_device_info_by_index(index) for index in range(audio.get_device_count())]
        inputs = [device for device in devices if device["name"].startswith("CABLE Output")
                  and device["maxInputChannels"] and
                  audio.get_host_api_info_by_index(device["hostApi"])["type"] == pyaudio.paWASAPI]
        if len(inputs) != 1:
            raise RuntimeError("Нужен один вход CABLE Output через WASAPI.")
        endpoint = inputs[0]
        rate = round(endpoint["defaultSampleRate"])
        channels = endpoint["maxInputChannels"]
        path = Path(folder) / "fictional-test.wav"
        def segment(frequency):
            return (5000 * np.sin(2 * math.pi * frequency * np.arange(rate // 2) / rate)).astype("<i2")

        with wave.open(str(path), "wb") as stream:
            stream.setparams((2, 2, rate, 0, "NONE", ""))
            stream.writeframes(np.repeat(np.concatenate([segment(941), segment(1373)]), 2).tobytes())
        errors = []

        def play():
            try:
                if not play_to_cable(path):
                    raise RuntimeError("Воспроизведение прервано.")
            except Exception as exc:
                errors.append(exc)

        size = rate // 10
        with audio.open(format=pyaudio.paInt16, channels=channels, rate=rate,
                        input=True, input_device_index=endpoint["index"],
                        frames_per_buffer=size) as stream:
            worker = Thread(target=play)
            worker.start()
            blocks = [stream.read(size, exception_on_overflow=False) for _ in range(25)]
            worker.join()
        if errors:
            raise errors[0]
        dominant = []
        for block in blocks:
            samples = np.frombuffer(block, "<i2").reshape(-1, channels).mean(axis=1)
            if np.max(np.abs(samples)) > 250:
                spectrum = np.abs(np.fft.rfft(samples * np.hanning(size)))
                dominant.append(int(np.argmax(spectrum) * rate / size))
        first = [i for i, frequency in enumerate(dominant) if abs(frequency - 941) <= 15]
        second = [i for i, frequency in enumerate(dominant) if abs(frequency - 1373) <= 15]
        if len(first) < 2 or len(second) < 2 or first[0] >= second[0]:
            raise AssertionError(f"Контрольный сигнал не подтверждён: {dominant}")
        print(f"VB-CABLE real loop passed: {rate} Hz, {len(first)} + {len(second)} matching blocks")


if __name__ == "__main__":
    main()
