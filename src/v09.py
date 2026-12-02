"""GlassDesk v0.9 entry point."""

import sys
from tkinter import Tk, messagebox

import v08
import v08_settings
import v09_settings
import v09_taskbar


def main(version="0.9"):
    if sys.argv[1:] == ["--restore-taskbar"]:
        try:
            v09_taskbar.restore_now()
            profile = v09_settings.path()
            if profile.is_file():
                values = v08_settings.read(profile)
                if isinstance(values, dict) and values.get("taskbar_mode") in (v09_taskbar.AUTOHIDE, v09_taskbar.ONLY):
                    values["taskbar_mode"] = v09_taskbar.DEFAULT
                    v08_settings.save_normalized(values, profile)
        except (OSError, ValueError) as error:
            root = Tk()
            root.withdraw()
            messagebox.showerror("GlassDesk taskbar recovery", str(error), parent=root)
            root.destroy()
            return 1
        return 0
    return v08.main(v09_settings, version)


if __name__ == "__main__":
    sys.exit(main())
