"""Windows WASAPI loopback → speech chunks → local Whisper."""
from queue import Full
from threading import Event, Thread
from pathlib import Path


class Ear(Thread):
    def __init__(self, events, model_path):
        super().__init__(daemon=True)
        self.events = events
        self.model_path = Path(model_path)
        self.stop_event = Event()
        self.paused = Event()
        self.level = 0.0

    def run(self):
        try:
            self.listen()
        except Exception as exc:
            self.events.put(("status", f"Распознавание остановлено: {exc}"))
        finally:
            self.events.put(("done", ""))

    def listen(self):
        import numpy as np
        import pyaudiowpatch as pyaudio
        from faster_whisper import WhisperModel
        from queue import Empty, Queue

        model = WhisperModel(str(self.model_path.resolve()), device="cpu",
                             compute_type="int8", local_files_only=True)
        chunks = Queue(maxsize=8)

        def capture():
            try:
                with pyaudio.PyAudio() as audio:
                    device = audio.get_default_wasapi_loopback()
                    rate = int(device["defaultSampleRate"])
                    channels = int(device["maxInputChannels"])
                    size = max(1024, rate // 10)
                    with audio.open(format=pyaudio.paInt16, channels=channels, rate=rate,
                                    input=True, input_device_index=device["index"],
                                    frames_per_buffer=size) as stream:
                        self.events.put(("status", "Слушаю звук Windows"))
                        parts, quiet = [], 0
                        while not self.stop_event.is_set():
                            raw = stream.read(size, exception_on_overflow=False)
                            if self.paused.is_set():
                                parts, quiet = [], 0
                                continue
                            mono = np.frombuffer(raw, np.int16).reshape(-1, channels).mean(axis=1) / 32768
                            self.level = float(np.sqrt(np.mean(mono ** 2)))
                            voiced = self.level >= 0.015
                            if voiced or parts:
                                parts.append(mono)
                                quiet = 0 if voiced else quiet + size
                            if parts and (quiet >= rate * .7 or len(parts) * size >= rate * 12):
                                signal = np.concatenate(parts)
                                parts = []
                                if len(signal) >= rate * .4:
                                    samples = np.interp(np.arange(round(len(signal) * 16000 / rate)) * rate / 16000,
                                                        np.arange(len(signal)), signal).astype(np.float32)
                                    try:
                                        chunks.put_nowait(samples)
                                    except Full:
                                        self.events.put(("status", "Распознавание отстаёт от звука"))
            except Exception as exc:
                self.events.put(("status", f"Ошибка аудио: {exc}"))
                self.stop_event.set()

        worker = Thread(target=capture, daemon=True)
        worker.start()
        try:
            while not self.stop_event.is_set():
                try:
                    samples = chunks.get(timeout=.2)
                except Empty:
                    continue
                if self.paused.is_set():
                    continue
                segments, _ = model.transcribe(samples, language="ru", beam_size=1,
                                                vad_filter=True, condition_on_previous_text=False)
                text = " ".join(s.text.strip() for s in segments).strip()
                if len(text) >= 4 and not self.paused.is_set() and not self.stop_event.is_set():
                    if not any(x in text.lower() for x in ("субтит", "спасибо за просмотр", "продолжение следует")):
                        self.events.put(("heard", text))
        finally:
            self.stop_event.set()
            worker.join(timeout=2)
