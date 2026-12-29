"""Watch the Windows taskbar and the work area while GlassDesk Only is active.

Records every change with its time, so a flash of the taskbar or a lost work
area can be tied to what caused it. Writes try-build-look/taskbar.json.
"""

import ctypes as C
from ctypes import wintypes as W
import json
import time
import tkinter as tk

import look
from try_build import PROFILE, say

user = look.user
P = C.c_void_p
find = look.bind(user, "FindWindowW", P, W.LPCWSTR, W.LPCWSTR)
info = look.bind(user, "SystemParametersInfoW", W.BOOL, W.UINT, W.UINT, P, W.UINT)
key = look.bind(user, "keybd_event", None, W.BYTE, W.BYTE, W.DWORD, C.c_size_t)
foreground = look.bind(user, "GetForegroundWindow", P)
class_of = look.bind(user, "GetClassNameW", C.c_int, P, W.LPWSTR, C.c_int)


class AppBar(C.Structure):
    _fields_ = [("size", W.DWORD), ("hwnd", W.HWND), ("callback", W.UINT), ("edge", W.UINT), ("rect", W.RECT),
                ("param", C.c_ssize_t)]


def rectangle(rect):
    return [rect.left, rect.top, rect.right, rect.bottom]


def sample(window=None):
    tray, area = find("Shell_TrayWnd", None), W.RECT()
    info(0x30, 0, C.byref(area), 0)
    name = C.create_unicode_buffer(80)
    class_of(foreground(), name, 80)
    row = dict(tray=bool(tray and look.visible(tray)), work=rectangle(area), front=name.value,
               dock=bool(DOCK and look.visible(DOCK)))
    if window:
        rect = W.RECT()
        look.rect_of(window, C.byref(rect))
        row["window"] = rectangle(rect)
    return row


def record(label, seconds, root=None, window=None, act=None):
    start, last, rows = time.perf_counter(), None, []
    while (now := time.perf_counter() - start) < seconds:
        if act and now > .5:
            act()
            rows.append(dict(ms=round(now * 1000), event="action"))
            act = None
        if root:
            root.update()
        value = sample(window)
        if value != last:
            rows.append(dict(ms=round(now * 1000), **value))
            last = value
        time.sleep(.008)
    RESULT[label] = rows


def press(code):
    key(code, 0, 0, 0)
    time.sleep(.05)
    key(code, 0, 2, 0)


RESULT, DOCK = {}, None


def main():
    global DOCK
    look.bind(user, "SetProcessDpiAwarenessContext", W.BOOL, P)(P(-4))
    look.OUT.mkdir(exist_ok=True)
    DOCK = next((w["hwnd"] for w in look.windows() if w["title"] == "GlassDesk Dock"), None)
    appbar = AppBar(C.sizeof(AppBar), find("Shell_TrayWnd", None))
    RESULT["appbar_state"] = C.WinDLL("shell32").SHAppBarMessage(4, C.byref(appbar))
    rect = W.RECT()
    look.rect_of(appbar.hwnd, C.byref(rect))
    RESULT["tray_rect"] = rectangle(rect)
    RESULT["screen"] = [user.GetSystemMetrics(0), user.GetSystemMetrics(1)]
    RESULT["journal"] = (PROFILE / "taskbar-v09-recovery.json").is_file()
    root = None
    try:
        record("idle", 4)
        root = tk.Tk()
        root.title("GlassDesk taskbar check")
        root.configure(background="#20242c")
        root.state("zoomed")
        root.update()
        root.focus_force()
        window = look.bind(user, "GetAncestor", P, P, W.UINT)(root.winfo_id(), 2)
        record("maximized", 2, root, window)
        for turn in range(4):
            record(f"toggle-{turn + 1}", 2.5, root, window, lambda: look.action(1))
        def reclaim():
            # What Explorer does after it restarts: reserve its strip again.
            strip = W.RECT(0, 0, RESULT["screen"][0], RESULT["screen"][1] - 48)
            info(0x2F, 0, C.byref(strip), 2)
        record("reclaimed", 6, root, window, reclaim)
        for turn in range(3):
            record(f"reclaimed-again-{turn + 1}", 1.5, root, window, reclaim)
        record("tray-shown", 2, root, window, lambda: look.bind(user, "ShowWindowAsync", W.BOOL, P, C.c_int)(
            find("Shell_TrayWnd", None), 4))
        root.state("normal")
        root.overrideredirect(True)
        root.geometry(f"{RESULT['screen'][0]}x{RESULT['screen'][1]}+0+0")
        root.update()
        root.focus_force()
        window = look.bind(user, "GetAncestor", P, P, W.UINT)(root.winfo_id(), 2)
        record("fullscreen", 2, root, window)
        for turn in range(2):
            record(f"fullscreen-toggle-{turn + 1}", 2, root, window, lambda: look.action(1))
        for turn in range(2):
            record(f"start-menu-{turn + 1}", 3, root, window, lambda: press(0x5B))
            press(0x1B)
            record(f"start-closed-{turn + 1}", 3, root, window)
        record("settled", 5, root, window)
    finally:
        if root:
            root.destroy()
        record("end", 3)
        log = PROFILE / "taskbar-v09-watchdog.log"
        if log.is_file():
            RESULT["watchdog"] = log.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
        (look.OUT / "taskbar.json").write_text(json.dumps(RESULT, indent=1), encoding="utf-8")
        say("Taskbar check finished")


if __name__ == "__main__":
    main()
