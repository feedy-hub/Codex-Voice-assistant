from __future__ import annotations

import ctypes
import os
import re
from ctypes import wintypes
from typing import Callable, Iterable, List, Optional, Tuple


KeyEvent = Tuple[int, bool]
EventSender = Callable[[Iterable[KeyEvent]], None]
ULONG_PTR = wintypes.WPARAM


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("union",)
    _fields_ = [("type", wintypes.DWORD), ("union", INPUTUNION)]

_MODIFIERS = {
    "ctrl": 0x11,
    "control": 0x11,
    "shift": 0x10,
    "alt": 0x12,
    "win": 0x5B,
    "windows": 0x5B,
}
_MAIN_KEYS = {
    "space": 0x20,
    "enter": 0x0D,
    "return": 0x0D,
    "tab": 0x09,
    "escape": 0x1B,
    "esc": 0x1B,
}


def _main_key(token: str) -> Optional[int]:
    if token in _MAIN_KEYS:
        return _MAIN_KEYS[token]
    if len(token) == 1 and token.isascii() and token.isalnum():
        return ord(token.upper())
    match = re.fullmatch(r"f([1-9]|1[0-2])", token)
    if match:
        return 0x70 + int(match.group(1)) - 1
    return None


def parse_hotkey(text: str) -> List[int]:
    tokens = [part.strip().lower() for part in str(text).split("+") if part.strip()]
    if not tokens:
        raise ValueError("快捷键不能为空")

    modifiers: List[int] = []
    main_keys: List[int] = []
    seen = set()
    for token in tokens:
        if token in seen:
            raise ValueError(f"快捷键包含重复按键：{token}")
        seen.add(token)
        if token in _MODIFIERS:
            modifiers.append(_MODIFIERS[token])
            continue
        key = _main_key(token)
        if key is None:
            raise ValueError(f"不支持的快捷键：{token}")
        main_keys.append(key)

    if len(main_keys) != 1:
        raise ValueError("快捷键必须包含且仅包含一个主键")
    return modifiers + main_keys


def build_key_events(keys: List[int]) -> List[KeyEvent]:
    return [(key, False) for key in keys] + [(key, True) for key in reversed(keys)]


def input_structure_size() -> int:
    return ctypes.sizeof(INPUT)


def _send_input(events: Iterable[KeyEvent]) -> None:
    if os.name != "nt":
        raise OSError("全局听写快捷键目前仅支持 Windows")

    values = list(events)
    inputs = (INPUT * len(values))()
    for index, (virtual_key, is_key_up) in enumerate(values):
        inputs[index].type = 1
        inputs[index].ki = KEYBDINPUT(virtual_key, 0, 0x0002 if is_key_up else 0, 0, 0)

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    send_input = user32.SendInput
    send_input.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    send_input.restype = wintypes.UINT
    ctypes.set_last_error(0)
    sent = send_input(len(inputs), inputs, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise ctypes.WinError(ctypes.get_last_error())


def send_hotkey(text: str, sender: Optional[EventSender] = None) -> None:
    events = build_key_events(parse_hotkey(text))
    (sender or _send_input)(events)
