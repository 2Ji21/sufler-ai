"""Local voice synthesis and an interruptible output queue."""
from pathlib import Path
from base64 import b64encode
from queue import Empty, Queue
import os
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
import wave
import winsound


def synthesize(text, output, stop):
    script = Path(__file__).with_name("synthesize.ps1")
    command = b64encode(script.read_text(encoding="utf-8").encode("utf-16-le")).decode("ascii")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    with output.open("wb") as target, subprocess.Popen(
        [str(shell), "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
        stdin=subprocess.PIPE, stdout=target, stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ) as process:
        try:
            data = b"\xef\xbb\xbf" + text.encode("utf-8")
            for attempt in range(120):
                try:
                    _, error = process.communicate(data if not attempt else None, timeout=.25)
                    if process.returncode:
                        raise RuntimeError(error.decode("utf-8", errors="replace").strip())
                    return not stop.is_set()
                except subprocess.TimeoutExpired:
                    if stop.is_set():
                        return False
            raise TimeoutError("Синтез речи превысил 30 секунд.")
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


def play_default(path, stop):
    with wave.open(str(path), "rb") as audio:
        length = audio.getnframes() / audio.getframerate()
    if stop.is_set():
        return False
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    if stop.wait(length):
        winsound.PlaySound(None, 0)
        return False
    return True


def demo_sink(path, stop):
    with wave.open(str(path), "rb") as audio:
        if not audio.getnframes():
            raise ValueError("Учебный WAV пуст.")
    return not stop.is_set()


class VoiceQueue:
    def __init__(self, events, render=synthesize):
        self.events = events
        self.render = render
        self.jobs = Queue()
        self.closed = False
        self.stop = Event()
        self.worker = Thread(target=self._run, daemon=True)
        self.worker.start()

    def submit(self, token, text, output=play_default):
        if self.closed or not text.strip():
            return
        self.jobs.put((token, text, output, self.stop))

    def cancel(self):
        self.stop.set()
        self.stop = Event()
        while True:
            try:
                self.jobs.get_nowait()
            except Empty:
                return

    def close(self):
        self.closed = True
        self.cancel()
        self.jobs.put(None)

    def _run(self):
        while (job := self.jobs.get()) is not None:
            token, text, output, stop = job
            try:
                with TemporaryDirectory(prefix="sufler-voice-") as folder:
                    path = Path(folder) / "reply.wav"
                    done = not stop.is_set() and self.render(text, path, stop) and output(path, stop)
                self.events.put(("voice", (token, bool(done), "")))
            except Exception as exc:
                self.events.put(("voice", (token, False, str(exc))))
