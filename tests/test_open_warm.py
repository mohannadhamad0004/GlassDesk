"""Warm overlay opens. Run --benchmark in a fresh process for private-desktop timings."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@unittest.skipUnless(sys.platform == "win32", "Windows overlay surfaces")
class WarmOpenTests(unittest.TestCase):
    def test_show_and_expose_reuse_retained_content_until_redraw(self):
        import v08_native as native

        self.assertTrue(native.gdiplus_ready())
        for layered in (False, True):
            with self.subTest(layered=layered):
                render = Mock()
                surface = native.Surface("Off-screen warm open", render)
                self.addCleanup(surface.close)
                if layered and surface.target:
                    surface.use_layered("test fallback")
                surface.style("#141a24", 62, 20, "#141a24")
                send = native.bind(native.user, "SendMessageW", native.L, native.P, native.U,
                                   native.W.WPARAM, native.W.LPARAM)
                owner, method = (surface.texture, "upload") if surface.target else (native, "layered_bitmap")
                with patch.object(owner, method, wraps=getattr(owner, method)) as upload:
                    surface.prepare(100, 60, 1)
                    render.assert_called_once()
                    upload.assert_called_once()
                    upload.reset_mock()
                    render.reset_mock()
                    surface.place(-16000, -16000, 100, 60, 1, False)
                    native.invalidate(surface.hwnd, None, False)
                    send(surface.hwnd, 0x0F, 0, 0)
                    render.assert_not_called()
                    upload.assert_not_called()
                    surface.redraw()
                    send(surface.hwnd, 0x0F, 0, 0)
                    render.assert_called_once()
                    upload.assert_called_once()

    def test_open_postpones_due_periodic_work_and_rechecks_after_another_open(self):
        from desktop_core import Desktop

        app = Desktop.__new__(Desktop)
        app.summoned, app.running, app.open_batch = False, True, None
        app.cfg = {"suppress_fullscreen": False}
        app.island_controller, app.root = Mock(), Mock()
        app.select_display, app.show_overlays = Mock(), Mock()
        with patch("desktop_hotkeys.native.Surface._device", None), \
                patch("desktop_hotkeys.perf_counter", return_value=10):
            app.toggle()
        self.assertGreaterEqual(app.periodic_resume, 10.2)
        app.update_clock = Mock()
        with patch("desktop_core.perf_counter", return_value=10.1):
            app.tick()
        delay, retry, *args = app.root.after.call_args.args
        self.assertGreaterEqual(delay, 100)
        app.update_clock.assert_not_called()
        app.periodic_resume += .1
        with patch("desktop_core.perf_counter", return_value=10.301):
            retry(*args)
        app.update_clock.assert_not_called()
        with patch("desktop_core.perf_counter", return_value=10.401):
            retry(*args)
        app.update_clock.assert_called_once_with()

    def test_poll_postpones_telemetry_reply_but_delivers_input(self):
        from queue import SimpleQueue
        from desktop_core import Desktop

        app = Desktop.__new__(Desktop)
        app.root, app.hotkeys = Mock(), Mock(events=SimpleQueue())
        app.taskbar, app.running = None, True
        app.native_actions = SimpleQueue()
        app.periodic_resume = 30
        reply, click, app.poll_windows = Mock(), Mock(), Mock()
        app.periodic_replies = (reply,)
        app.defer(reply, "sample")
        app.defer(click)
        with patch("desktop_core.perf_counter", return_value=29.8), \
                patch("desktop_hotkeys.perf_counter", return_value=29.8):
            app.poll_hotkeys()
        reply.assert_not_called()
        app.poll_windows.assert_not_called()
        click.assert_called_once_with()
        delay, retry, *args = app.root.after.call_args_list[0].args
        self.assertGreaterEqual(delay, 199)
        with patch("desktop_core.perf_counter", return_value=30):
            retry(*args)
        reply.assert_called_once_with("sample")


def benchmark():
    from test_threading import private_desktop
    private_desktop()
    import ctypes as C
    import logging
    import os
    from statistics import median
    from tempfile import TemporaryDirectory
    from time import perf_counter
    import tkinter as tk
    from desktop_core import Desktop
    import v08_native as native
    import v09_settings
    sys.path.insert(0, str(ROOT))
    from tools.qa.frame_checks import DwmTiming
    from tools.qa.runtime import CpuJob, profile

    native.enable_dpi()
    root = tk.Tk()
    root.withdraw()
    samples, errors = [], []
    get_timing = native.bind(native.dwm, "DwmGetCompositionTimingInfo", C.c_long, native.P, C.POINTER(DwmTiming))

    def timing():
        info = DwmTiming(size=C.sizeof(DwmTiming))
        if get_timing(None, C.byref(info)) != 0:
            raise RuntimeError("DWM frame timing unavailable")
        return info

    class PresentProbe(logging.Handler):
        def emit(self, record):
            if not record.msg.startswith("WM_HOTKEY to open commit"):
                return
            # The commit callback can run on a WinRT thread. Use only DWM and
            # QPC here. DwmFlush fences the next present for this process.
            commit_ms = record.args[0]
            try:
                before = timing()
                if native.flush_compositor() != 0:
                    raise RuntimeError("DWM present fence failed")
                present_ms = (perf_counter() - record.hotkey_time) * 1000
                after = timing()
                if after.frame_confirmed < before.frame or after.vblank_qpc <= before.vblank_qpc:
                    raise RuntimeError("DWM did not confirm a new refresh across the present fence")
                samples.append((commit_ms, present_ms))
            except Exception as error:
                errors.append(error)

    def failed(_kind, error, _traceback):
        errors.append(error)
        root.quit()

    def run_for(ms):
        root.after(ms, root.quit)
        root.mainloop()
        if errors:
            raise errors[0]

    def wait_for(condition):
        deadline = perf_counter() + 3
        while not condition():
            if perf_counter() >= deadline:
                raise TimeoutError("Timed out waiting for the warm open/close")
            run_for(10)

    root.report_callback_exception = failed
    logger = logging.getLogger(native.__name__)
    logger.setLevel(logging.INFO)
    probe = PresentProbe()
    logger.addHandler(probe)
    shown = native.bind(native.user, "IsWindowVisible", native.BOOL, native.P)
    with TemporaryDirectory() as directory, patch.object(native.Surface, "add_tray"):
        path = Path(directory) / "warm.json"
        profile(path)
        job = CpuJob(os.getpid())
        app = Desktop(root, path, edition=v09_settings)
        surfaces = [app.dock, app.island, *app.widgets.surfaces.values()]
        try:
            assert len(surfaces) == 9 and all(s.target and shown(s.hwnd) for s in surfaces)
            run_for(6000)
            for trial in range(10):
                assert native.post_message(app.recovery.hwnd, 0x0312, 1, 0)
                wait_for(lambda: all(s.prepared and not shown(s.hwnd) for s in surfaces))
                run_for(500)
                with patch.object(native.Surface, "draw_content", autospec=True,
                                  side_effect=native.Surface.draw_content) as draw:
                    assert native.post_message(app.recovery.hwnd, 0x0312, 1, 0)
                    wait_for(lambda: len(samples) == trial + 1)
                    repainted = [call.args[0].title for call in draw.call_args_list if call.args[0] in surfaces]
                    assert not repainted, f"Repainted while opening: {repainted}"
                assert app.summoned and all(shown(s.hwnd) for s in surfaces)
                print(f"Open {trial + 1}: commit {samples[-1][0]:.1f} ms, present {samples[-1][1]:.1f} ms", flush=True)
                # Let the open animation settle before posting the close.
                run_for(300)
            commit_ms, present_ms = map(median, zip(*samples))
            print(f"10 opens: median commit {commit_ms:.1f} ms, present fence {present_ms:.1f} ms", flush=True)
            run_for(6000)
            start, cpu = perf_counter(), job.seconds()
            run_for(20000)
            idle = 100 * (job.seconds() - cpu) / ((perf_counter() - start) * (os.cpu_count() or 1))
            print(f"Visible idle CPU {idle:.3f}% over 20 s, normalized across logical CPUs", flush=True)
            assert present_ms < 250 and idle < 1
        finally:
            app.close()
            job.close()
            logger.removeHandler(probe)


if __name__ == "__main__":
    if sys.argv[1:] == ["--benchmark"]:
        benchmark()
    else:
        unittest.main()
