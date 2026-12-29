"""Check open apps, window closing and call controls on the running GlassDesk.

It opens one small test window of its own and never moves the mouse. The report
lists program names only, no window titles.
"""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

import look
from try_build import say

TITLE = "GlassDesk dock check"
WINDOW = r'''
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QPushButton, QVBoxLayout, QWidget
log = Path(sys.argv[1])
def note(text):
    with log.open("a", encoding="utf-8") as file: file.write(text + "\n")
app = QApplication([])
class Window(QWidget):
    def closeEvent(self, event):
        note("closed"); event.accept(); app.quit()
window = Window(); window.setWindowTitle(sys.argv[2])
layout = QVBoxLayout(window)
mute = QPushButton("Mute"); mute.setCheckable(True); mute.toggled.connect(lambda on: note(f"muted {on}"))
leave = QPushButton("Disconnect"); leave.clicked.connect(lambda: note("left"))
layout.addWidget(mute); layout.addWidget(leave); window.resize(260, 120)
window.showMinimized(); note("ready"); app.exec()
'''
result = {}


def wait(check, seconds):
    began = time.perf_counter()
    while time.perf_counter() - began < seconds:
        if value := check():
            return value
        time.sleep(.03)
    return None


def pointer(hwnd, message, x, y):
    look.post(hwnd, message, 0, (round(y) & 0xFFFF) << 16 | round(x) & 0xFFFF)


def timed(name, action):
    began = time.perf_counter()
    try:
        value = action()
    except Exception as error:
        value = f"{type(error).__name__}: {error}"
    result[name] = [value, round((time.perf_counter() - began) * 1000)]
    return value


def microphones(calls):
    users, muted = calls.microphone_state()
    result["microphone users"] = sorted(map(os.path.basename, users))
    if users:
        return "in use, not changed"
    if muted:
        return "already muted, not changed"
    calls.set_microphone_muted(True)
    try:
        during = calls.microphone_state()[1]
    finally:
        calls.set_microphone_muted(False)
    return [during, calls.microphone_state()[1]]


def dock_steps(events, own):
    dock = look.shown("GlassDesk Dock")
    hidden = dock is None
    if hidden:
        look.action(1)
        dock = wait(lambda: look.shown("GlassDesk Dock"), 3)
    if dock is None:
        result["dock"] = "not visible"
        return
    try:
        time.sleep(2.6)  # One window scan
        dock = look.shown("GlassDesk Dock")
        look.capture(dock, "d1-dock")
        width = dock["rect"][2] - dock["rect"][0]
        # The test app opened last, so its icon is the first one left of the divider.
        for x in range(width - 40 - 150, 60, -22):
            pointer(dock["hwnd"], 0x200, x, 40 + 30)
            shown = look.bind(look.user, "GetPropW", look.P, look.P, look.W.LPCWSTR)
            preview = wait(lambda: (found := look.shown("GlassDesk Dock Previews"))
                           and shown(found["hwnd"], "GlassDesk.PreviewWindow") == own and found, .75)
            if not preview:
                continue  # Another app: leave it alone
            time.sleep(.2)  # Its opening fade
            look.capture(preview, "d2-preview")
            result["preview"] = [x, preview["rect"]]
            right = preview["rect"][2] - preview["rect"][0] - 40
            px, py = right - 8 - 15, 40 + 104 + 10
            pointer(preview["hwnd"], 0x201, px, py)
            pointer(preview["hwnd"], 0x202, px, py)
            result["closed from the dock"] = bool(wait(lambda: "closed" in events(), 3))
            break
        pointer(dock["hwnd"], 0x2A3, 0, 0)
        time.sleep(2)
        if dock := look.shown("GlassDesk Dock"):
            look.capture(dock, "d3-after")
            result["dock width"] = [width, dock["rect"][2] - dock["rect"][0]]
    finally:
        if hidden:
            look.action(1)


def main():
    look.bind(look.user, "SetProcessDpiAwarenessContext", look.W.BOOL, look.P)(look.P(-4))
    look.OUT.mkdir(exist_ok=True)
    import call_controls as calls
    import window_tracker as tracker
    windows = timed("scan", lambda: [
        [tracker.store_app_name(w.app_id) if "!" in w.app_id else tracker.program_name(w.path), os.path.basename(w.path), w.app_id, tracker.program(w.path)[-60:]]
        for w in tracker.enumerate_windows(app_ids=True)])
    timed("microphone read", lambda: str(calls.microphone_state()[1]))
    timed("microphone mute and back", lambda: microphones(calls))
    for name in {w[1].casefold(): w for w in windows if isinstance(windows, list)}:
        if name in calls.APPS:
            path = next(w.path for w in tracker.enumerate_windows() if os.path.basename(w.path).casefold() == name)
            timed(f"{name} mute button", lambda: str(calls.read_mute(path)))
    with TemporaryDirectory() as folder:
        log, script = Path(folder) / "log.txt", Path(folder) / "window.py"
        script.write_text(WINDOW, encoding="utf-8")
        events = lambda: log.read_text(encoding="utf-8").split("\n") if log.is_file() else []
        process = subprocess.Popen(["py", "-3", str(script), str(log), TITLE], creationflags=0x08000000)
        try:
            if wait(lambda: "ready" in events(), 12):
                own = wait(lambda: next((w for w in tracker.enumerate_windows() if w.title == TITLE), None), 5)
                path = own.path
                calls.APPS[os.path.basename(path).casefold()] = "Check"
                timed("mute minimized", lambda: calls.press_mute(path, True))
                time.sleep(.4)
                timed("mute again", lambda: calls.press_mute(path, True))
                timed("read", lambda: calls.read_mute(path))
                timed("unmute", lambda: calls.press_mute(path, False))
                time.sleep(.4)
                timed("leave", lambda: calls.press_leave(path))
                time.sleep(.3)
                timed("dock", lambda: dock_steps(events, own.hwnd))
            result["events"] = [line for line in events() if line]
        finally:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True,
                           creationflags=0x08000000)
    (look.OUT / "dock.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    say("Dock check finished")


if __name__ == "__main__":
    main()
