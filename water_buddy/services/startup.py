"""Registers/unregisters Water Buddy to auto-launch with Windows via the
HKEY_CURRENT_USER Run key (no admin rights needed, no extra dependencies).
No-ops on non-Windows platforms.
"""
import os
import sys

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "WaterBuddy"


def enable_startup(main_script_path):
    if sys.platform != "win32":
        return
    import winreg
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pythonw):
        pythonw = sys.executable  # fall back to python.exe if pythonw isn't found
    command = f'"{pythonw}" "{main_script_path}"'
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        winreg.CloseKey(key)
    except OSError:
        pass


def disable_startup():
    if sys.platform != "win32":
        return
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, APP_NAME)
        winreg.CloseKey(key)
    except OSError:
        pass
