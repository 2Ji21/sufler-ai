"""Перечисление звуковых устройств Windows для проверки маршрутизации."""
import ctypes
from ctypes import wintypes


class WaveInCaps(ctypes.Structure):
    _fields_ = [('manufacturer', wintypes.WORD), ('product', wintypes.WORD),
                ('version', wintypes.DWORD), ('name', wintypes.WCHAR * 32),
                ('formats', wintypes.DWORD), ('channels', wintypes.WORD),
                ('reserved', wintypes.WORD)]


class WaveOutCaps(ctypes.Structure):
    _fields_ = WaveInCaps._fields_ + [('support', wintypes.DWORD)]


def devices(direction):
    api = ctypes.windll.winmm
    count = api.waveInGetNumDevs() if direction == 'input' else api.waveOutGetNumDevs()
    function = api.waveInGetDevCapsW if direction == 'input' else api.waveOutGetDevCapsW
    structure = WaveInCaps if direction == 'input' else WaveOutCaps
    result = []
    for index in range(count):
        caps = structure()
        if function(index, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            result.append((index, caps.name))
    return result


if __name__ == '__main__':
    for direction in ('input', 'output'):
        print(direction + ':')
        for index, name in devices(direction):
            print(f'  {index}: {name}')
