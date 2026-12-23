"""Windows startup registration and status inspection for Water Buddy."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass


APP_NAME = "WaterBuddy"
RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


@dataclass(frozen=True)
class StartupStatus:
    enabled: bool
    state: str
    message: str
    command: str | None = None


def build_startup_command(main_script_path: str) -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable
    return f'"{pythonw}" "{main_script_path}"'


def get_startup_status() -> StartupStatus:
    """Inspect current startup registration without modifying it."""
    if sys.platform != "win32":
        return StartupStatus(False, "unsupported", "Startup registration is only supported on Windows.")
    import winreg

    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ)
        try:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
            return StartupStatus(True, "enabled", "Startup registration is enabled.", str(value))
        except FileNotFoundError:
            return StartupStatus(False, "disabled", "Startup registration is disabled.")
        finally:
            winreg.CloseKey(key)
    except OSError as exc:
        return StartupStatus(False, "error", f"Could not inspect startup status: {exc}")


def enable_startup(main_script_path: str) -> StartupStatus:
    if sys.platform != "win32":
        return StartupStatus(False, "unsupported", "Startup registration is only supported on Windows.")
    import winreg

    command = build_startup_command(main_script_path)
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE)
        try:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        finally:
            winreg.CloseKey(key)
        return StartupStatus(True, "enabled", "Startup registration is enabled.", command)
    except OSError as exc:
        return StartupStatus(False, "error", f"Could not enable startup: {exc}", command)


def disable_startup() -> StartupStatus:
    if sys.platform != "win32":
        return StartupStatus(False, "unsupported", "Startup registration is only supported on Windows.")
    import winreg

    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE)
        try:
            winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass
        finally:
            winreg.CloseKey(key)
        return StartupStatus(False, "disabled", "Startup registration is disabled.")
    except OSError as exc:
        return StartupStatus(False, "error", f"Could not disable startup: {exc}")
