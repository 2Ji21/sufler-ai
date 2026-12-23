"""Play a PCM WAV to the VB-CABLE playback endpoint on Windows."""
import ctypes
import threading
import time
import wave
from ctypes import wintypes
from audio_devices import devices

DWORD_PTR = ctypes.c_size_t
class WaveFormat(ctypes.Structure):
    _pack_ = 2
    _fields_ = [('tag', wintypes.WORD), ('channels', wintypes.WORD), ('rate', wintypes.DWORD),
                ('avg', wintypes.DWORD), ('align', wintypes.WORD), ('bits', wintypes.WORD), ('extra', wintypes.WORD)]

class WaveHeader(ctypes.Structure):
    _fields_ = [('data', ctypes.c_void_p), ('length', wintypes.DWORD), ('recorded', wintypes.DWORD),
                ('user', DWORD_PTR), ('flags', wintypes.DWORD), ('loops', wintypes.DWORD),
                ('next', ctypes.c_void_p), ('reserved', DWORD_PTR)]

def play_to_cable(filename, stop_event: threading.Event | None = None):
    matches = [(i, name) for i, name in devices('output') if name.casefold().startswith('cable input')]
    if len(matches) != 1:
        raise RuntimeError('CABLE Input не найден или найдено несколько устройств.')
    with wave.open(str(filename), 'rb') as f:
        channels, width, rate = f.getnchannels(), f.getsampwidth(), f.getframerate()
        if f.getcomptype() != 'NONE' or width not in (1, 2, 3, 4):
            raise ValueError('Нужен несжатый PCM WAV.')
        pcm = f.readframes(f.getnframes())
    if not pcm:
        raise ValueError('Аудиофайл пуст.')
    api = ctypes.windll.winmm
    api.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.UINT, ctypes.POINTER(WaveFormat), DWORD_PTR, DWORD_PTR, wintypes.DWORD]
    for name in ('waveOutPrepareHeader', 'waveOutWrite', 'waveOutUnprepareHeader'):
        getattr(api, name).argtypes = [ctypes.c_void_p, ctypes.POINTER(WaveHeader), wintypes.UINT]
    api.waveOutReset.argtypes = [ctypes.c_void_p]
    api.waveOutClose.argtypes = [ctypes.c_void_p]
    fmt = WaveFormat(1, channels, rate, rate * channels * width, channels * width, width * 8, 0)
    handle = ctypes.c_void_p()
    code = api.waveOutOpen(ctypes.byref(handle), matches[0][0], ctypes.byref(fmt), 0, 0, 0)
    if code:
        raise OSError(f'Не удалось открыть CABLE Input (код Windows {code}).')
    data = ctypes.create_string_buffer(pcm)
    header = WaveHeader(ctypes.cast(data, ctypes.c_void_p), len(pcm), 0, 0, 0, 0, None, 0)
    prepared = False
    try:
        code = api.waveOutPrepareHeader(handle, ctypes.byref(header), ctypes.sizeof(header))
        if code: raise OSError(f'Не удалось подготовить звук (код Windows {code}).')
        prepared = True
        code = api.waveOutWrite(handle, ctypes.byref(header), ctypes.sizeof(header))
        if code: raise OSError(f'Не удалось отправить звук (код Windows {code}).')
        deadline = time.monotonic() + len(pcm) / (rate * channels * width) + 10
        while not header.flags & 1:
            if stop_event and stop_event.is_set():
                api.waveOutReset(handle)
                return False
            if time.monotonic() > deadline:
                api.waveOutReset(handle)
                raise TimeoutError('Воспроизведение не завершилось вовремя.')
            time.sleep(0.05)
        return True
    finally:
        if prepared: api.waveOutUnprepareHeader(handle, ctypes.byref(header), ctypes.sizeof(header))
        api.waveOutClose(handle)
