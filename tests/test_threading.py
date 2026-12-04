"""BUG-1 regression and optional Windows soak (python tests/test_threading.py --soak 310)."""

from collections import Counter
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import get_ident
from time import monotonic
import unittest
from unittest.mock import patch


def private_desktop():
    """Assign this disposable process's GUI thread before it creates any windows."""
    user = C.WinDLL("user32", use_last_error=True)
    create = user.CreateDesktopW
    create.argtypes = [W.LPCWSTR, W.LPCWSTR, W.LPVOID, W.DWORD, W.DWORD, W.LPVOID]
    create.restype = W.HANDLE
    attach = user.SetThreadDesktop
    attach.argtypes = [W.HANDLE]
    attach.restype = W.BOOL
    # The process owns the handle until exit. Never switch the input desktop.
    desktop = create(f"GlassDesk-BUG-1-{os.getpid()}", None, None, 0, 0x1FF, None)
    if not desktop or not attach(desktop):
        raise C.WinError(C.get_last_error())


def exercise(seconds):
    private_desktop()
    import tkinter as tk
    from tkinter import ttk

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    import v08
    import v08_shell
    import v09_settings

    native = v08.native
    native.enable_dpi()
    root = tk.Tk()
    root.withdraw()
    ttk.Style(root).theme_use("vista")
    completed = Counter()
    failures = []
    submit = v08_shell.Worker.submit
    owner = get_ident()

    def count_delivery(worker, work, done, dispose=None):
        def received(value):
            if get_ident() != owner:
                failures.append("worker delivered a result off the Tk thread")
            completed[worker] += 1
            if isinstance(value, Exception):
                failures.append(type(value).__name__)
            done(value)
        return submit(worker, work, received, dispose)

    def failed(exception, value, tb):
        failures.append(repr(value))
        sys.excepthook(exception, value, tb)
        root.quit()

    root.report_callback_exception = failed
    in_window_message = False
    message = native.Surface.message

    def dispatch(surface, *args):
        nonlocal in_window_message
        previous = in_window_message
        in_window_message = True
        try:
            return message(surface, *args)
        finally:
            in_window_message = previous

    interpreter = root.tk

    class CheckedInterpreter:
        def __getattr__(self, name):
            if in_window_message or get_ident() != owner:
                failures.append(f"unsafe Tk access: {name}")
            return getattr(interpreter, name)

    root.tk = CheckedInterpreter()
    with (
        TemporaryDirectory() as directory,
        patch.object(v08_shell.Worker, "submit", count_delivery),
        patch.object(v08.Desktop, "refresh_hotkey"),
        patch.object(native.Surface, "add_tray"),
        patch.object(native.Surface, "message", dispatch),
    ):
        profile = Path(directory) / "test.json"
        pin = str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe")
        v09_settings.save(dict(version=9, on_demand=False, win_tap=False, animation_speed=100,
                               magnification=True, suppress_fullscreen=False, dock_autohide=False,
                               widget=True, widget_layout={name: {"show": True} for name in v08.settings.WIDGETS},
                               media_enabled=True, shortcuts=[{"name": "Command", "path": pin}]), profile)
        app = v08.Desktop(root, profile, edition=v09_settings)
        dock = app.dock_controller
        post = native.bind(native.user, "PostMessageW", native.BOOL, native.P, native.U, W.WPARAM, W.LPARAM)
        sent = 0
        start = monotonic()

        def move(surface, hit):
            # Posting lets Tk's Windows dispatcher enter the ctypes WNDPROC.
            left, top, right, bottom = hit[:4]
            x = surface.margin + round((left + right) * surface.scale / 2)
            y = surface.margin + round((top + bottom) * surface.scale / 2)
            if not post(surface.hwnd, 0x200, 0, x | (y << 16)):
                raise C.WinError()

        def hover():
            nonlocal sent
            move(dock.surface, dock.surface.hits[sent % 2])
            calendar = app.widgets.surfaces["Calendar"]
            chevrons = [hit for hit in calendar.hits if hit[-1] in (-1, 1)]
            if len(chevrons) != 2:
                raise AssertionError("Calendar did not render both month controls")
            move(calendar, chevrons[sent % 2])
            sent += 1
            root.after(250, hover)

        search = app.search_panel
        island = app.island_controller
        workers = dict(dock=dock.worker, catalog=search.catalog_worker, index=search.index_worker,
                       search_icons=search.icon_worker, media=island.media.worker, telemetry=island.worker)
        if seconds:
            import psutil
            process = psutil.Process()

            def sample():
                counts = {name: completed[worker] for name, worker in workers.items()}
                memory = process.memory_info()
                print(f"{monotonic() - start:.1f}s handles={process.num_handles()} "
                      f"rss_MiB={memory.rss / 2**20:.2f} private_MiB={memory.private / 2**20:.2f} "
                      f"completed={counts}", flush=True)

            def sample_again():
                sample()
                root.after(30000, sample_again)

            def search_again():
                if search.surface.visible:
                    search.hide()
                search.catalog_until = 0
                search.show()
                set_text = native.bind(native.user, "SetWindowTextW", native.BOOL, native.P, W.LPCWSTR)
                if not set_text(search.edit, "Command"):
                    raise C.WinError()
                root.after(30000, search_again)

            root.after(50, search_again)
            root.after(10000, sample_again)
        root.after(100, hover)
        root.after((seconds or 1) * 1000, root.quit)
        try:
            root.mainloop()
            if seconds:
                sample()
                assert all(completed[worker] for worker in workers.values()), completed
            assert sent > 1 and dock.hovered is not None, (sent, dock.hovered)
            assert not failures, failures
        finally:
            app.close()
    print(f"clean shutdown after {sent} dock and {sent} calendar hover messages", flush=True)


@unittest.skipUnless(sys.platform == "win32", "requires Win32 window messages")
class ThreadingTests(unittest.TestCase):
    def test_posted_dock_hover_returns_safely_to_tk(self):
        child = subprocess.run([sys.executable, "-X", "faulthandler", __file__, "--hover"],
                               capture_output=True, text=True, timeout=35)
        self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
        self.assertNotIn("Traceback", child.stderr)
        self.assertIn("clean shutdown", child.stdout)

    def test_callback_failure_allows_next_ui_action_to_run(self):
        from queue import SimpleQueue
        from unittest.mock import Mock

        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        from v08 import Desktop

        app = Desktop.__new__(Desktop)
        app.root = Mock()
        app.running = True
        app.native_actions = SimpleQueue()
        failure = ValueError("result callback failed")

        def fail():
            raise failure

        app.defer(fail)
        app.defer(setattr, app, "running", False)
        app.poll_hotkeys()
        self.assertFalse(app.running)
        app.root.report_callback_exception.assert_called_once_with(ValueError, failure, failure.__traceback__)


if __name__ == "__main__":
    if sys.argv[1:] == ["--hover"]:
        exercise(0)
    elif len(sys.argv) == 3 and sys.argv[1] == "--soak":
        exercise(int(sys.argv[2]))
    else:
        unittest.main()
