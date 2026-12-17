"""Manage the current user's logon task through the portable launcher."""

from pathlib import Path
import subprocess


def shortcut(mode, directory=None, edition="08"):
    if mode not in ("read", "enable", "disable"):
        raise ValueError("Unknown sign-in operation.")
    launcher = Path(__file__).resolve().parents[1] / "GlassDesk.exe"
    if not launcher.is_file():
        if mode == "read":
            return False
        raise OSError("Open Settings from the extracted GlassDesk.exe to manage sign-in.")
    result = subprocess.run([str(launcher), "--signin", mode], capture_output=True,
                            text=True, errors="replace", timeout=15,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode not in (0, 10):
        raise OSError(result.stderr.strip() or "Task Scheduler could not update GlassDesk startup.")
    return result.returncode == 10
