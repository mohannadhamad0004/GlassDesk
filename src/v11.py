"""GlassDesk v1.1. The v0.9 profile remains the source of preferences and pins."""

import ctypes
from ctypes import wintypes as W
import os
import sys
from threading import Thread

import v09


def watch_launcher():
    """Let the independent watchdog recover if the user ends GlassDesk.exe."""
    launcher = os.environ.pop("GLASSDESK_PARENT_PID", "")
    if launcher != str(os.getppid()):
        return
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.argtypes = (W.DWORD, W.BOOL, W.DWORD)
    kernel.OpenProcess.restype = W.HANDLE
    handle = kernel.OpenProcess(0x00100000, False, int(launcher))
    if not handle:
        return

    def wait():
        kernel.WaitForSingleObject.argtypes = (W.HANDLE, W.DWORD)
        if kernel.WaitForSingleObject(handle, 0xffffffff) == 0:
            os._exit(1)
        kernel.CloseHandle(W.HANDLE(handle))

    Thread(target=wait, daemon=True).start()


if __name__ == "__main__":
    watch_launcher()
    sys.exit(v09.main(os.environ.get("GLASSDESK_VERSION", "1.1")))
