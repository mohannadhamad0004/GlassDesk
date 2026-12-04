"""Rendering motion regressions. Run --benchmark in a fresh Windows process."""

import logging
import os
from pathlib import Path
from queue import SimpleQueue
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@unittest.skipUnless(sys.platform == "win32", "Windows compositor")
class MotionTests(unittest.TestCase):
    def setUp(self):
        import v08_native as n
        self.assertTrue(n.gdiplus_ready())

    def test_keyed_easing_speed_reversal_and_idle_timer(self):
        import v08_native as n
        from v08_dock import ease

        self.assertEqual((ease(0), ease(1)), (0, 1))
        self.assertGreater(ease(.5), .5)
        self.assertEqual([n.motion_ms("open_close_ms", s) for s in (0, 100, 200)], [0, 180, 90])
        surface = Mock(hwnd=123, animation_speed=200)
        motion = n.Motion(surface)
        with patch.object(n, "set_timer", return_value=2) as start, patch.object(n, "kill_timer") as stop, \
                patch.object(n, "monotonic", return_value=0) as now:
            motion.set_keys("a", None)
            self.assertEqual(motion.hover("a"), 0)
            now.return_value = .03
            half = motion.hover("a")
            self.assertAlmostEqual(half, ease(.5))
            motion.set_keys("b", "b")
            self.assertEqual(motion.hover("a"), half)
            now.return_value = .091
            motion.frame()
            self.assertEqual((motion.hover("a"), motion.hover("b"), motion.press("b")), (0, 1, 1))
            start.assert_called_once()
            stop.assert_called_once()
            self.assertEqual((motion.timer, motion.transitions), (0, {}))
            surface.animation_speed = 0
            motion.set_keys(None, None)
            self.assertEqual((motion.hover("b"), motion.press("b")), (0, 0))
            start.assert_called_once()

    def test_prepared_texture_survives_show_move_and_interrupted_hide(self):
        import v08_native as n

        paint = Mock()
        surface = n.Surface("Off-screen retained surface", paint)
        self.addCleanup(surface.close)
        surface.style("#141a24", 62, 20, "#141a24")
        surface.prepare(160, 80, 1)
        self.assertFalse(surface.visible)
        surface.place(-16000, -16000, 160, 80, 1, False)
        surface.place(-16100, -16100, 160, 80, 1, False)
        paint.assert_called_once()
        surface.hide()
        closing = surface.hide_batch
        surface.prepare(160, 80, 1)
        surface.animation_speed = 0
        surface.place(-16100, -16100, 160, 80, 1, False)
        if closing:
            surface.finish_hide(closing[2])
            self.assertTrue(n.bind(n.user, "IsWindowVisible", n.BOOL, n.P)(surface.hwnd))
        self.assertEqual((surface.visible, surface.hide_batch, paint.call_count), (True, None, 2))
        if surface.target:
            self.assertEqual((surface.root_visual.opacity, surface.root_visual.scale.x), (1, 1))
        surface.place(-16100, -16100, 180, 90, 1, False)
        self.assertEqual(paint.call_count, 3)
        if surface.target:
            self.assertEqual(surface.texture.size, (180, 90))
            self.assertEqual(surface.casters[0][0].size, surface.face.size)

    def test_pointer_callbacks_and_clicks_run_in_queue_order(self):
        import v08_native as n
        events, click = [], Mock()
        surface = n.Surface("Off-screen queued pointer", lambda *_: None,
                            lambda event, s, *_: events.append((event, s.pressed)))
        self.addCleanup(surface.close)
        surface.style("#141a24", 62, 20, "#141a24")
        surface.animation_speed = 0
        surface.place(-16000, -16000, 160, 80, 1, False)
        surface.ui_actions = actions = SimpleQueue()
        surface.hits = [(0, 0, 30, 20, click, None, "button")]
        point = (surface.margin + 5) * 0x10001
        with patch.object(n, "capture"), patch.object(n, "release"):
            for message in (0x200, 0x201, 0x202, 0x215):
                surface.message(message, 0, point)
        self.assertEqual(events, [])
        click.assert_not_called()
        while not actions.empty():
            action, args = actions.get_nowait()
            action(*args)
        pressed = (0, 0, 30, 20, "button")
        self.assertEqual(events, [("move", None), ("down", pressed), ("up", pressed), ("cancel", None)])
        click.assert_called_once()

    def test_prepared_widget_reopens_on_saved_display_and_respects_lock(self):
        import v08
        import v08_widgets as widgets
        import v09_settings

        n = v08.native
        app = v08.Desktop.__new__(v08.Desktop)
        app.summoned, app.running = False, True
        app.area, app.scale = (0, 0, 1600, 900), 1
        app.island_controller = SimpleNamespace(fullscreen=False)
        app.recovery = SimpleNamespace(visible=True)
        app.cfg = v09_settings.normalize(dict(widget=True, dock=False, notch=False))
        app.cfg["widget_layout"]["Clock"] = dict(screen_x=-15900, screen_y=-15900,
                                                display="secondary", locked=True, w=220, h=100)
        app.layout_pending = False
        widget = app.widgets = widgets.Widgets.__new__(widgets.Widgets)
        widget.desktop, widget.drag, widget.widget_displays = app, None, {}
        bounds = (-16000, -16000, -14800, -15000)
        secondary = widgets._Display("secondary", bounds, bounds, 1.5)
        widget.displays = [widgets._Display("primary", app.area, app.area, 1), secondary]
        click = Mock()
        paint = Mock(side_effect=lambda s, c: c.hit(0, 0, 20, 20, click, key="control"))
        clock = n.Surface("Off-screen saved clock", paint,
                          lambda event, s, x, y: widget.event("Clock", event, s, x, y))
        self.addCleanup(clock.close)
        clock.style("#141a24", 62, 20, "#141a24")
        clock.animation_speed = 0
        clock.ui_actions = SimpleQueue()
        widget.surfaces = {"Clock": clock}
        app.prepare_hidden()
        self.assertFalse(clock.visible)
        app.summoned = True
        app.show_overlays()
        self.assertEqual(clock.position, (-15900, -15900, 330, 150))
        self.assertEqual(widget.widget_displays["Clock"], secondary)
        paint.assert_called_once()

        def send(msg, x, y):
            px, py = (clock.margin + round(dip * clock.scale) for dip in (x, y))
            clock.message(msg, 0, px | py << 16)

        def drain():
            while not clock.ui_actions.empty():
                action, args = clock.ui_actions.get_nowait()
                action(*args)

        with patch.object(n, "capture"), patch.object(n, "release"):
            for locked in (True, False):
                app.cfg["widget_layout"]["Clock"]["locked"] = locked
                send(0x201, 9, 10)
                send(0x202, 11, 10)
                click.assert_not_called()
                drain()
                click.assert_called_once_with()
                click.reset_mock()
                self.assertIsNone(widget.drag)
                send(0x201, 70, 60)
                drain()
                if locked:
                    self.assertIsNone(widget.drag)
                else:
                    self.assertEqual(widget.drag.display, secondary)
                send(0x215, 0, 0)
                drain()


def benchmark():
    # Join an isolated, never activated desktop before importing GUI libraries.
    from test_threading import private_desktop
    private_desktop()
    import tkinter as tk
    import v08
    import v09_settings
    sys.path.insert(0, str(ROOT))
    from tools.qa.runtime import CpuJob, profile

    n = v08.native
    n.enable_dpi()
    root = tk.Tk()
    root.withdraw()
    samples = []
    failure = []

    def failed(kind, error, tb):
        failure.append(error)
        root.quit()

    root.report_callback_exception = failed

    class Record(logging.Handler):
        def emit(self, record):
            if record.msg.startswith("WM_HOTKEY to stable commit"):
                samples.append(record.args[0])
                print(record.getMessage(), flush=True)

    logger = logging.getLogger(n.__name__)
    logger.setLevel(logging.INFO)
    handler = Record()
    logger.addHandler(handler)
    with TemporaryDirectory() as directory, patch.object(n.Surface, "add_tray"):
        job = CpuJob(os.getpid())
        path = Path(directory) / "motion.json"
        profile(path, hidden=True)
        app = v08.Desktop(root, path, edition=v09_settings)
        surfaces = [app.dock, app.island, *app.widgets.surfaces.values()]
        post = n.bind(n.user, "PostMessageW", n.BOOL, n.P, n.U, n.W.WPARAM, n.W.LPARAM)
        shown = n.bind(n.user, "IsWindowVisible", n.BOOL, n.P)
        deadline = monotonic() + 45
        opened = 0

        def cycle():
            nonlocal opened
            if monotonic() > deadline:
                raise RuntimeError(f"timed out after {len(samples)} stable opens")
            if opened == len(samples):
                if app.summoned:
                    assert all(shown(s.hwnd) for s in surfaces)
                    if opened == 10:
                        root.quit()
                        return
                    assert post(app.recovery.hwnd, 0x312, 1, 0)
                    root.after(250, cycle)
                    return
                if all(s.prepared and not shown(s.hwnd) for s in surfaces):
                    assert post(app.recovery.hwnd, 0x312, 1, 0)
                    opened += 1
            root.after(15, cycle)

        def run_for(ms):
            root.after(ms, root.quit)
            root.mainloop()
            if failure:
                raise failure[0]

        try:
            assert all(s.target for s in surfaces), "composition required for the benchmark"
            root.after(0, cycle)
            root.mainloop()
            if failure:
                raise failure[0]
            print(f"{len(samples)} opens, median {median(samples):.1f} ms", flush=True)
            run_for(6000)
            start, cpu = monotonic(), job.seconds()
            run_for(20000)
            idle = 100 * (job.seconds() - cpu) / ((monotonic() - start) * (os.cpu_count() or 1))
            print(f"visible idle CPU {idle:.3f}% (20 s, 6 s settle, normalized to all CPUs)", flush=True)
            assert len(samples) == 10 and median(samples) < 300 and idle < 1
        finally:
            app.close()
            job.close()
            logger.removeHandler(handler)


if __name__ == "__main__":
    if sys.argv[1:] == ["--benchmark"]:
        benchmark()
    else:
        unittest.main()
