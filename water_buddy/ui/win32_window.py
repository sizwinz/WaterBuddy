"""Win32 helpers for native DWM title-bar theming and taskbar app icon handling."""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path
from typing import Any

from water_buddy.graphics.character import hex_to_rgb

APP_USER_MODEL_ID = "WaterBuddy.Desktop.App"

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_USE_IMMERSIVE_DARK_MODE_LEGACY = 19
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36

IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
WM_SETICON = 0x0080
ICON_SMALL = 0
ICON_BIG = 1


def _hex_to_colorref(hex_color: str) -> int:
    r, g, b = hex_to_rgb(hex_color)
    return (b << 16) | (g << 8) | r


def set_app_user_model_id(app_id: str = APP_USER_MODEL_ID) -> None:
    """Assign an explicit AppUserModelID so Windows uses our icon instead of python.exe's."""
    if sys.platform != "win32":
        return
    try:
        shell32 = ctypes.windll.shell32
        shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [ctypes.c_wchar_p]
        shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long
        shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def apply_window_titlebar_theme(
    window: Any,
    caption_hex: str,
    text_hex: str,
    border_hex: str,
    is_dark: bool,
) -> None:
    """Sync the native Windows 10/11 title bar color and text with the active app theme."""
    if sys.platform != "win32":
        return
    try:
        from ctypes import wintypes

        hwnd = wintypes.HWND(int(window.winId()))
        dwmapi = ctypes.windll.dwmapi
        dwmapi.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long

        dark_val = ctypes.c_int(1 if is_dark else 0)
        hr = dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(dark_val),
            ctypes.sizeof(dark_val),
        )
        if hr != 0:
            dwmapi.DwmSetWindowAttribute(
                hwnd,
                DWMWA_USE_IMMERSIVE_DARK_MODE_LEGACY,
                ctypes.byref(dark_val),
                ctypes.sizeof(dark_val),
            )

        for attr, hex_col in (
            (DWMWA_CAPTION_COLOR, caption_hex),
            (DWMWA_TEXT_COLOR, text_hex),
            (DWMWA_BORDER_COLOR, border_hex),
        ):
            colorref = wintypes.DWORD(_hex_to_colorref(hex_col))
            dwmapi.DwmSetWindowAttribute(
                hwnd,
                attr,
                ctypes.byref(colorref),
                ctypes.sizeof(colorref),
            )
    except Exception:
        pass


def apply_window_icon_win32(window: Any, ico_path: Path | str | None) -> None:
    """Set WM_SETICON ICON_BIG/ICON_SMALL from an .ico file so Windows taskbar displays it crisply."""
    if sys.platform != "win32" or ico_path is None:
        return
    path = Path(ico_path)
    if not path.exists():
        return
    try:
        from ctypes import wintypes

        resolved = str(path.resolve())
        cached = getattr(window, "_win32_icon_cache", None)
        if cached and cached[0] == resolved:
            h_small, h_big = cached[1], cached[2]
        else:
            user32 = ctypes.windll.user32
            user32.LoadImageW.argtypes = [
                wintypes.HINSTANCE,
                wintypes.LPCWSTR,
                wintypes.UINT,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.UINT,
            ]
            user32.LoadImageW.restype = wintypes.HANDLE
            user32.DestroyIcon.argtypes = [wintypes.HANDLE]
            user32.DestroyIcon.restype = wintypes.BOOL

            sm_cx = user32.GetSystemMetrics(11) or 32
            sm_cy = user32.GetSystemMetrics(12) or 32
            sm_cxsm = user32.GetSystemMetrics(49) or 16
            sm_cysm = user32.GetSystemMetrics(50) or 16

            h_small = user32.LoadImageW(None, resolved, IMAGE_ICON, sm_cxsm, sm_cysm, LR_LOADFROMFILE)
            h_big = user32.LoadImageW(None, resolved, IMAGE_ICON, sm_cx, sm_cy, LR_LOADFROMFILE)

            if cached:
                for old in (cached[1], cached[2]):
                    if old:
                        user32.DestroyIcon(old)
            window._win32_icon_cache = (resolved, h_small, h_big)

        hwnd = wintypes.HWND(int(window.winId()))
        user32 = ctypes.windll.user32
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
        user32.SendMessageW.restype = ctypes.c_ssize_t
        if h_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, int(h_small))
        if h_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, int(h_big))
    except Exception:
        pass
