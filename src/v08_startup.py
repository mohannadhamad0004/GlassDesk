"""Manage only the optional GlassDesk shortcut in the user's Startup folder."""

import json
import os
from pathlib import Path
import subprocess
import sys


def shortcut(mode, directory=None):
    executable = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    start = directory or Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"
    data = {
        "directory": str(start),
        "python": str(Path(sys.executable).with_name("pythonw.exe")),
        "script": str(Path(__file__).with_name("v08.py")),
    }
    result = subprocess.run([str(executable), "-NoProfile", "-NonInteractive", "-File",
                             str(Path(__file__).with_suffix(".ps1")), mode],
                            input=json.dumps(data), encoding="utf-8", errors="replace",
                            capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise OSError("GlassDesk could not update its Windows startup shortcut.")
    return result.stdout.strip().casefold() == "true"
