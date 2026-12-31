from __future__ import annotations

import ctypes
import os
from dataclasses import dataclass
from math import isfinite

MINIMUM = (720, 520)


def enable_monitor_dpi():
    if os.name == "nt":
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except AttributeError:
            ctypes.windll.user32.SetProcessDPIAware()


def display_scale(monitor):
    x = ctypes.c_uint()
    y = ctypes.c_uint()
    try:
        code = ctypes.windll.shcore.GetDpiForMonitor(
            ctypes.c_void_p(int(monitor)), 0, ctypes.byref(x), ctypes.byref(y)
        )
        if code == 0 and x.value:
            return x.value / 96
    except (OSError, AttributeError):
        pass
    return 1.0


@dataclass(frozen=True)
class Display:
    name: str
    work: tuple[int, int, int, int]
    scale: float

    @property
    def minimum(self):
        left, top, right, bottom = self.work
        return min(right - left, round(MINIMUM[0] * self.scale)), min(
            bottom - top, round(MINIMUM[1] * self.scale)
        )

    def restore(self, saved):
        left, top, right, bottom = self.work
        avail_w, avail_h = right - left, bottom - top
        min_w, min_h = self.minimum
        custom = isinstance(saved, dict) and saved.get("screen") == self.name
        box = saved.get("bounds") if custom else None
        if (
            isinstance(box, (tuple, list))
            and len(box) == 4
            and all(type(v) in (int, float) and -100000 < v < 100000 and isfinite(v) for v in box)
            and box[2] > 0
            and box[3] > 0
        ):
            dx, dy, width, height = (round(v * self.scale) for v in box)
        else:
            width = min(avail_w, max(min_w, round(avail_w * (0.78 if avail_w >= avail_h else 0.94))))
            height = min(avail_h, max(min_h, round(avail_h * 0.84)))
            dx, dy = (avail_w - width) // 2, (avail_h - height) // 2
        width = min(avail_w, max(min_w, width))
        height = min(avail_h, max(min_h, height))
        return left + max(0, min(avail_w - width, dx)), top + max(0, min(avail_h - height, dy)), width, height

    def remember(self, rect, maximized):
        x, y, width, height = rect
        left, top, *_ = self.work
        return dict(
            screen=self.name,
            bounds=[round(value / self.scale, 4) for value in (x - left, y - top, width, height)],
            maximized=bool(maximized),
        )


def monitor_info(handle):
    import win32api

    info = win32api.GetMonitorInfo(handle)
    return Display(info["Device"], info["Work"], display_scale(handle))


def initial_monitor(saved):
    import win32api
    import win32con
    import win32gui

    if isinstance(saved, dict) and saved.get("screen"):
        for h, _, _ in win32api.EnumDisplayMonitors():
            item = monitor_info(h)
            if item.name == saved["screen"]:
                return item
    return monitor_info(win32api.MonitorFromPoint(win32gui.GetCursorPos(), win32con.MONITOR_DEFAULTTONEAREST))
