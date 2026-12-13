"""Windows per-user login registration. The registry is the source of truth."""
from pathlib import Path
from subprocess import list2cmdline
import sys

if sys.platform == "win32":
    import winreg

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "HolidayCountdown"


def command():
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        args = [exe]
    else:
        pythonw = exe.with_name("pythonw.exe")
        args = [pythonw if pythonw.exists() else exe, Path(__file__).resolve().parents[1] / "main.py"]
    return list2cmdline([*map(str, args), "--autostart"])


def enabled():
    if sys.platform != "win32":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return winreg.QueryValueEx(key, NAME)[0] == command()
    except OSError:
        return False


def set_enabled(enable):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
        if enable:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass
