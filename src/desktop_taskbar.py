"""Desktop taskbar methods."""

import subprocess

import v09_taskbar


class TaskbarMixin:
    def apply_taskbar(self):
        mode = self.cfg["taskbar_mode"]
        try:
            if mode == v09_taskbar.DEFAULT:
                self.taskbar.stop()
            elif self.taskbar_allowed and self.emergency_registered:
                self.taskbar.start(mode)
            else:
                raise OSError("Taskbar modes require the standard v0.9 profile and an available recovery shortcut.")
        except (OSError, subprocess.SubprocessError) as error:
            self.status = str(error)
            return False
        return True

    def restore_taskbar(self):
        try:
            self.taskbar.stop()
            v09_taskbar.restore_now()
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            self.status = f"Taskbar recovery: {error}"
        self.change("taskbar_mode", v09_taskbar.DEFAULT, apply=False)
