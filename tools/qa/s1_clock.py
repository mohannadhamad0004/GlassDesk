"""Launch the archived Win32 spike with its controlled S1-only DPI adapter."""

import os
from pathlib import Path
import sys


worktree = Path(sys.argv[1])
percent = int(sys.argv[2])
settings = sys.argv[3]
sys.path.insert(0, str(worktree / "src"))
os.environ["GLASSDESK_SPIKE_CLOCK"] = "1"

import v08
import v08_native
import v09
import v09_settings


if percent == 200:
    native_desktop = v08_native.desktop

    def app2x(*args, **kwargs):
        area, _ = native_desktop(*args, **kwargs)
        return area, 2.0

    v08_native.desktop = app2x

native_load = v09_settings.load


def clock_only(path):
    values = native_load(path)
    # Profile normalization normally enables the island when both bars are disabled.
    values.update(dock=False, notch=False)
    return values


v09_settings.load = clock_only
sys.argv = ["v11.py", "--settings", settings]
sys.exit(v09.main("1.1"))
