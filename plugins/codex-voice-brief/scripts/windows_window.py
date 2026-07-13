from __future__ import annotations

import ctypes
import os
from typing import Callable, Optional


WS_EX_NOACTIVATE = 0x08000000
GWL_EXSTYLE = -20
GA_ROOT = 2


def set_window_no_activate(
    window_handle: int,
    *,
    get_root: Optional[Callable[[int], int]] = None,
    get_style: Optional[Callable[[int], int]] = None,
    set_style: Optional[Callable[[int, int], object]] = None,
) -> int:
    if get_root is None or get_style is None or set_style is None:
        if os.name != "nt":
            raise OSError("窗口免激活样式目前仅支持 Windows")
        user32 = ctypes.windll.user32
        get_root = lambda handle: int(user32.GetAncestor(handle, GA_ROOT))
        get_style = lambda handle: int(user32.GetWindowLongW(handle, GWL_EXSTYLE))
        set_style = lambda handle, style: user32.SetWindowLongW(handle, GWL_EXSTYLE, style)

    root_handle = int(get_root(int(window_handle))) or int(window_handle)
    current_style = int(get_style(root_handle))
    set_style(root_handle, current_style | WS_EX_NOACTIVATE)
    return root_handle
