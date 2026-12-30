"""BUG-6 private-desktop regression. Run with --soak 600 for the long check."""

import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread, get_native_id
from time import monotonic, sleep
import unittest
from unittest.mock import Mock, call, patch


def exercise(seconds, modal):
    from test_threading import private_desktop

    private_desktop()
    import tkinter as tk

    sys.path.insert(0, str(Path.cwd() / "src"))
    import v08
    import v09_settings
    from v09_search import SearchPanel

    n = v08.native
    n.enable_dpi()
    root = tk.Tk()
    root.withdraw()
    errors = []

    def failed(kind, error, trace):
        errors.append(str(error))
        sys.excepthook(kind, error, trace)
        root.quit()

    root.report_callback_exception = failed
    post = n.bind(n.user, "PostMessageW", n.BOOL, n.P, n.U, W.WPARAM, W.LPARAM)
    send = n.bind(n.user, "SendMessageW", n.L, n.P, n.U, W.WPARAM, W.LPARAM)
    set_text = n.bind(n.user, "SetWindowTextW", n.BOOL, n.P, W.LPCWSTR)

    # Win32 reports the owner HWND only after TrackPopupMenu starts pumping.
    class GuiThreadInfo(C.Structure):
        _fields_ = [("size", W.DWORD), ("flags", W.DWORD), ("active", W.HWND),
                    ("focus", W.HWND), ("capture", W.HWND), ("menu_owner", W.HWND),
                    ("move_size", W.HWND), ("caret", W.HWND), ("rect", W.RECT)]

    get_info = n.bind(n.user, "GetGUIThreadInfo", n.BOOL, W.DWORD, C.POINTER(GuiThreadInfo))
    owner = get_native_id()
    desktop = n.bind(n.user, "GetThreadDesktop", n.P, W.DWORD)(owner)
    attach = n.bind(n.user, "SetThreadDesktop", n.BOOL, n.P)
    interpreter = root.tk
    native_callbacks = {n.Surface.dispatch.__code__, SearchPanel.edit_message.__code__}

    class CheckedInterpreter:
        def __getattr__(self, name):
            if get_native_id() != owner:
                errors.append(f"worker called Tk: {name}")
            frame = sys._getframe(1)
            while frame is not None:
                if frame.f_code in native_callbacks:
                    errors.append(f"native callback called Tk: {name}")
                    break
                frame = frame.f_back
            return getattr(interpreter, name)

    root.tk = CheckedInterpreter()
    with TemporaryDirectory() as directory, patch.object(n.Surface, "add_tray"):
        profile = Path(directory) / "test.json"
        exe = str(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe")
        v09_settings.save(dict(on_demand=False, win_tap=False, dock_autohide=False,
                               shortcuts=[{"name": "Command", "path": exe}]), profile)
        app = v08.Desktop(root, profile, edition=v09_settings)
        search = app.search_panel
        surface = search.surface
        cycles = 0
        started = monotonic()
        querying = Event()
        allow_reply = Event()
        hovered_item = None
        index_query = search.index.query
        deliver = search.index_worker.deliver
        replies = 0

        def query(text):
            if get_native_id() == owner:
                errors.append("index ran on the UI thread")
            querying.set()
            try:
                # The one-cycle check exercises worker delivery without depending
                # on the Windows Search service or PowerShell startup.
                value = index_query(text) if seconds else (True, [])
            except Exception as error:
                errors.append(f"index failed: {error}")
                raise
            if not allow_reply.wait(8):
                errors.append("timed out waiting for hover")
            return value

        def received():
            nonlocal replies
            assert get_native_id() == owner
            deliver()
            replies += 1

        search.index.query = query
        search.index_worker.deliver = received

        def cycle():
            if cycles and monotonic() - started >= seconds:
                root.quit()
                return
            querying.clear()
            allow_reply.clear()
            assert post(app.recovery.hwnd, 0x312, 2, 0)  # WM_HOTKEY, Search
            root.after(20, type_query)

        def type_query():
            if not surface.visible:
                root.after(20, type_query)
                return
            assert set_text(search.edit, "Command")
            root.after(20, exercise_hover)

        def exercise_hover():
            nonlocal hovered_item
            # The clear button precedes results and has no context menu.
            row = next((hit for hit in surface.hits if hit[6] in search.results), None)
            if row is None or not querying.is_set():
                root.after(20, exercise_hover)
                return
            left, top, right, bottom, _, _, hovered_item = row
            x = surface.margin + round((left + right) * surface.scale / 2)
            y = surface.margin + round((top + bottom) * surface.scale / 2)
            point = x | (y << 16)

            def hover():
                send(surface.hwnd, 0x2A3, 0, 0)  # WM_MOUSELEAVE
                send(surface.hwnd, 0x200, 0, point)

            def drive_input():
                if not attach(desktop):
                    errors.append("could not attach input driver to private desktop")
                    allow_reply.set()
                    return
                if not modal:
                    # Race the mainloop's timer dispatch with real native input.
                    for _ in range(24):
                        hover()
                        sleep(.009)
                    allow_reply.set()
                    return
                info = GuiThreadInfo(size=C.sizeof(GuiThreadInfo))
                deadline = monotonic() + 5
                while monotonic() < deadline:
                    if get_info(owner, C.byref(info)) and info.menu_owner:
                        # Synchronous input goes through the nested Windows menu loop.
                        hover()
                        # The queue delivers hover once the context action returns.
                        if not post(info.menu_owner, 0x1F, 0, 0):  # WM_CANCELMODE
                            errors.append("could not dismiss the menu")
                        allow_reply.set()
                        return
                    sleep(.01)
                errors.append("Windows menu loop did not open")
                allow_reply.set()

            Thread(target=drive_input, daemon=True).start()
            if modal:
                assert post(surface.hwnd, 0x205, 0, point)  # WM_RBUTTONUP
            root.after(40, finish_cycle)

        def finish_cycle():
            nonlocal cycles
            if not allow_reply.is_set() or search.pending:
                root.after(20, finish_cycle)
            elif errors:
                root.quit()
            else:
                if modal:
                    assert surface.hover == hovered_item, "modal hover never reached the UI queue"
                search.hide()
                cycles += 1
                root.after(25, cycle)

        root.after(25, cycle)
        root.after((seconds + 15) * 1000, lambda: failed(
            TimeoutError, TimeoutError("search cycle stalled"), None))
        try:
            root.mainloop()
            assert cycles and replies == cycles and not errors, (cycles, replies, errors)
        finally:
            allow_reply.set()
            app.close()
        print(f"{cycles} cycles, {replies} index replies in {monotonic() - started:.1f}s, clean shutdown",
              flush=True)


@unittest.skipUnless(sys.platform == "win32", "requires a private Windows desktop")
class PopupReentryTests(unittest.TestCase):
    def test_display_notification_defers_surface_event(self):
        from queue import SimpleQueue

        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        import v08_native as n

        surface = n._Window.__new__(n._Window)
        surface.ui_actions = SimpleQueue()
        surface.message_hook = surface.tray = None
        surface.event = Mock()
        surface.message(0x1A, 0, 0)  # WM_SETTINGCHANGE
        surface.event.assert_not_called()
        action, args = surface.ui_actions.get_nowait()
        action(*args)
        surface.event.assert_called_once_with("display", surface, 0, 0)
        surface.message(0x1A, 0x2F, 0)  # SPI_SETWORKAREA
        action, args = surface.ui_actions.get_nowait()
        action(*args)
        surface.event.assert_called_with("work_area", surface, 0, 0)

    def test_native_hover_defers_surface_event(self):
        from queue import SimpleQueue

        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        import v08_native as n

        surface = n._Window.__new__(n._Window)
        surface.ui_actions = SimpleQueue()
        surface.message_hook = surface.tray = surface.hover = None
        surface.visible = surface.tracking = True
        surface.scale = 1
        surface.hits = [(0, 0, 20, 20, None, None, "Command")]
        surface.redraw = Mock()
        surface.event = Mock()

        surface.message(0x200, 0, 10 | (10 << 16))  # WM_MOUSEMOVE
        surface.event.assert_not_called()
        surface.redraw.assert_not_called()
        action, args = surface.ui_actions.get_nowait()
        action(*args)
        surface.event.assert_called_once_with("move", surface, 10, 10)
        surface.redraw.assert_called_once_with()
        self.assertEqual(surface.hover, "Command")

    def test_context_selection_queues_action_and_ignores_a_stale_click(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
        from v09_search import SearchPanel
        from v09_search_model import Result

        panel = Mock()
        result = Result("Command", r"C:\Windows\System32\cmd.exe", "Pinned")
        panel.results = [result]
        with patch("v09_search.tk.Menu") as menu:
            panel.surface.visible = False
            SearchPanel.context(panel, result)
            panel.surface.visible = True
            panel.results.clear()
            SearchPanel.context(panel, result)
            menu.assert_not_called()
            panel.results.append(result)
            SearchPanel.context(panel, result)
            for entry in menu.return_value.add_command.call_args_list:
                entry.kwargs["command"]()
        self.assertEqual(panel.desktop.defer.call_args_list, [
            call(panel.open, result), call(panel.pin, result), call(panel.location, result)])
        panel.open.assert_not_called()
        panel.pin.assert_not_called()
        panel.location.assert_not_called()

    def test_search_hotkey_and_modal_hover(self):
        self.check_child("--soak", 0)

    def test_mainloop_hover_during_search_query(self):
        self.check_child("--query")

    def check_child(self, scenario, seconds=1):
        child = subprocess.run([sys.executable, "-X", "faulthandler", __file__, scenario, str(seconds)],
                               cwd=Path(__file__).resolve().parents[1], capture_output=True,
                               text=True, timeout=35)
        self.assertEqual(child.returncode, 0, child.stdout + child.stderr)
        self.assertNotIn("Traceback", child.stderr)
        self.assertIn("clean shutdown", child.stdout)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] in ("--soak", "--query"):
        exercise(int(sys.argv[2]), sys.argv[1] == "--soak")
    else:
        unittest.main()
