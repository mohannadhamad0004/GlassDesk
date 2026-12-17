"""Desktop taskbar methods."""

import subprocess
from tkinter import messagebox

import v09_taskbar


class TaskbarMixin:
    def taskbar_notice(self, reason):
        self.status = reason
        self.root.after_idle(lambda: messagebox.showwarning("GlassDesk taskbar", reason, parent=self.root))

    def handle_taskbar_event(self, event):
        if event in ("active", "resumed"):
            self.display_changed()
            if event == "active":
                return
        if event.startswith("waiting:"):
            self.status = event.partition(":")[2]
            return
        if event == "resumed":
            self.status = "Explorer is available again. GlassDesk Only is active."
            return
        if event.startswith("busy:"):
            self.taskbar_notice(event.partition(":")[2])
            return  # The other instance owns the shared taskbar preference.
        if event == "emergency":
            reason = "Windows taskbar restored by a recovery request."
        elif event.startswith(("exit:", "error:")):
            reason = event.partition(":")[2]
        else:
            return
        try:
            self.taskbar.stop()
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            self.taskbar_notice(f"{reason} Taskbar recovery: {error}")
            return
        if self.cfg["taskbar_mode"] != v09_taskbar.DEFAULT:
            self.change("taskbar_mode", v09_taskbar.DEFAULT, apply=False)
        self.taskbar_notice(reason)

    def apply_taskbar(self):
        mode = self.cfg["taskbar_mode"]
        try:
            if mode == v09_taskbar.DEFAULT:
                self.taskbar.stop()
            elif self.taskbar_allowed and self.emergency_registered:
                self.taskbar.start(mode)
            elif self.taskbar_allowed and v09_taskbar.watchdog_running():
                reason = "Another GlassDesk instance is already managing the Windows taskbar."
                v09_taskbar.log_event("busy", reason=reason)
                self.taskbar_notice(reason)
                return True  # The selected mode is managed by the first instance.
            elif self.taskbar_allowed and self.tray_available:
                self.status = "Recovery hotkey unavailable. Use Restore Windows taskbar in the tray or the recovery launcher."
                v09_taskbar.log_event("tray-recovery", reason=self.status)
                self.taskbar.start(mode)
            elif self.taskbar_allowed:
                raise OSError("Windows could not register the recovery hotkey or tray icon.")
            else:
                raise OSError("Taskbar modes require the standard v0.9 profile and an available recovery shortcut.")
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            v09_taskbar.log_event("apply-error", reason=str(error))
            self.taskbar_notice(str(error))
            return False
        return True

    def restore_taskbar(self):
        try:
            self.taskbar.stop()
            v09_taskbar.restore_now()
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            self.taskbar_notice(f"Taskbar recovery: {error}")
            return
        self.change("taskbar_mode", v09_taskbar.DEFAULT, apply=False)
