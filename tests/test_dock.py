from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
if sys.platform == "win32":
    from v08_dock import Dock, Transition, geometry, item_transform


APPS = [("Files", ("files", None), "\ue8b7"),
        ("Terminal", ("terminal", None), "\ue756")]


@unittest.skipUnless(sys.platform == "win32", "GlassDesk dock uses Win32")
class DockTests(unittest.TestCase):
    def test_layout_at_three_scales(self):
        for scale in (1.0, 1.5, 2.0):
            for vertical in (False, True):
                with self.subTest(scale=scale, vertical=vertical):
                    size, boxes, divider = geometry(APPS, vertical)
                    size_px = tuple(round(value * scale) for value in size)
                    first, second = [tuple(round(value * scale) for value in box) for box in boxes]
                    axis = int(vertical)
                    icon, gap, padding = [round(value * scale) for value in (40, 6, 8)]
                    self.assertEqual(first, (padding, padding, icon, icon))
                    self.assertEqual(second[axis] - first[axis] - icon, gap)
                    self.assertEqual(size_px[axis] - second[axis] - icon, padding)
                    self.assertEqual(size_px[1 - axis], icon + 2 * padding)
                    self.assertIsNone(divider)

    def test_visible_card_inset_tracks_taskbar_reservation(self):
        from desktop_core import Desktop
        for scale in (1, 1.25, 1.5, 1.75):
            for reserved, hidden in ((0, False), (round(48 * scale), False),
                                     (round(48 * scale), True), (2, True)):
                desktop = Desktop.__new__(Desktop)
                desktop.cfg = dict(dock=True, topmost=True, dock_autohide=False, monitor="Cursor")
                desktop.summoned = True
                work = (-1920, 0, 0, 1080 - reserved)
                screen = (-1920, 0, 0, 1080)
                with patch("desktop_core.native.desktop_bounds", return_value=(work, screen, scale)), \
                        patch("desktop_core.v09_taskbar.unreserved_edge", return_value=hidden):
                    desktop.select_display()
                desktop.island_controller = SimpleNamespace(fullscreen=False)
                desktop.dock_items = Mock(return_value=[])
                dock = Dock.__new__(Dock)
                dock.desktop, dock.surface, dock.reveal = desktop, Mock(), Mock()
                dock.update_icons = Mock()
                for edge in ("top", "bottom"):
                    desktop.cfg["dock_position"] = edge
                    dock.place(300, 56)
                    _, y, _, h, _, _ = dock.surface.place.call_args.args
                    bottom = screen[3] if hidden else work[3]
                    gap = y if edge == "top" else bottom - y - round(h * scale)
                    self.assertEqual(gap, round(12 * scale))
                    desktop.cfg["dock_autohide"] = True
                    dock.hidden = True
                    dock.reset_motion = Mock()
                    dock.place(300, 56)
                    _, strip_y, _, strip_h, _, _ = dock.reveal.place.call_args.args
                    self.assertEqual(strip_y if edge == "top" else bottom - strip_y - round(strip_h * scale), 0)
                    desktop.cfg["dock_autohide"] = False

    def test_only_places_card_flush_against_the_reserved_band(self):
        from desktop_core import Desktop
        import v09_taskbar as taskbar

        for scale in (1, 1.25, 1.5, 1.75):
            desktop = Desktop.__new__(Desktop)
            desktop.cfg = dict(dock=True, topmost=True, dock_autohide=False, dock_position="bottom",
                               taskbar_mode=taskbar.ONLY)
            desktop.dock_screen = (0, 0, 1920, 1080)
            desktop.dock_area = (0, 0, 1920, 1032)
            desktop.scale, desktop.summoned = scale, True
            desktop.taskbar = Mock(active=True)
            desktop.island_controller = SimpleNamespace(fullscreen=False)
            desktop.dock_items = Mock(return_value=APPS)
            dock = desktop.dock_controller = Dock.__new__(Dock)
            dock.desktop, dock.surface, dock.reveal = desktop, Mock(hwnd=100), Mock()
            desktop.dock = dock.surface
            dock.update_icons = Mock()
            desktop.place_dock()
            _, y, _, height, _, _ = dock.surface.place.call_args.args
            self.assertEqual(height, 68)
            self.assertEqual(y + round(height * scale), 1080)
            desktop.taskbar.set_work_area.assert_called_with((0, 0, 1920, y))
            desktop.cfg["windows_behind_dock"] = True
            desktop.place_dock()
            desktop.taskbar.set_work_area.assert_called_with(desktop.dock_screen)
            self.assertEqual(dock.surface.place.call_args.args[1], y)
            desktop.cfg["taskbar_mode"] = taskbar.DEFAULT
            desktop.place_dock()
            _, y, _, height, _, _ = dock.surface.place.call_args.args
            self.assertEqual(y + round(height * scale), 1032 - round(12 * scale))

    def test_fullscreen_poll_only_hides_summoned_dock_when_auto_hide_is_on(self):
        from desktop_core import Desktop

        desktop = Desktop.__new__(Desktop)
        desktop.cfg = dict(dock=True, dock_position="bottom", topmost=True, dock_autohide=False)
        desktop.summoned, desktop.scale = True, 1
        desktop.dock_area = (0, 0, 1600, 900)
        desktop.island_controller = SimpleNamespace(fullscreen=False)
        desktop.dock_items = Mock(return_value=[])
        dock = Dock.__new__(Dock)
        dock.desktop, dock.surface, dock.reveal = desktop, Mock(), Mock()
        dock.update_icons = dock.dismiss_previews = dock.reset_motion = Mock()
        for fullscreen in (False, True, False):
            desktop.island_controller.fullscreen = fullscreen
            dock.place(320, 56)
        dock.surface.hide.assert_not_called()
        self.assertEqual(dock.surface.place.call_count, 3)
        desktop.island_controller.fullscreen = desktop.cfg["dock_autohide"] = True
        dock.place(320, 56)
        dock.surface.hide.assert_called_once()

    def test_display_broadcasts_coalesce_and_unchanged_work_area_skips_layout(self):
        from desktop_core import Desktop

        desktop = Desktop.__new__(Desktop)
        desktop.running, desktop.display_timer = True, None
        desktop.refresh_display, desktop.layout = Mock(), Mock()
        desktop.root = Mock()
        desktop.area = desktop.dock_area = desktop.dock_screen = (0, 0, 1600, 900)
        desktop.scale = 1
        desktop.widgets = SimpleNamespace(displays=[])
        for _ in range(2):
            desktop.surface_event("work_area", None, 0, 0)
        desktop.root.after.assert_called_once_with(400, desktop.flush_display_events)
        with patch("desktop_core.v08_widgets._displays", return_value=[]):
            desktop.flush_display_events()
        desktop.layout.assert_not_called()
        desktop.refresh_display.assert_called_once()
        desktop.surface_event("work_area", None, 0, 0)
        desktop.surface_event("display", None, 0, 0)
        desktop.flush_display_events()
        desktop.layout.assert_called_once()
        desktop.surface_event("work_area", None, 0, 0)
        with patch("desktop_core.v08_widgets._displays", return_value=["changed secondary monitor"]):
            desktop.flush_display_events()
        self.assertEqual(desktop.layout.call_count, 2)

    def test_saved_non_default_metrics(self):
        dock = Dock.__new__(Dock)
        dock.desktop = SimpleNamespace(cfg={"dock_position": "left", "dock_thickness": 75,
                                            "dock_icon": 36, "dock_spacing": 9})
        self.assertEqual(dock.geometry(APPS), ((75, 97), [(8, 8, 59, 36), (8, 53, 59, 36)], None))

    def test_hover_and_press_easing_endpoints(self):
        idle = (1, 0)
        hover = item_transform(True, False)
        press = item_transform(True, True)
        self.assertEqual(hover, (1.08, -2))
        self.assertEqual(press, (0.98, -2))
        self.assertEqual(item_transform(False, True), (0.98, 0))
        for start, end in ((idle, hover), (hover, press), (press, hover), (hover, idle)):
            with self.subTest(start=start, end=end):
                transition = Transition(start, end, 0)
                self.assertEqual(transition.sample(0, 100), start)
                self.assertAlmostEqual(transition.sample(.060, 100)[0],
                                       start[0] + (end[0] - start[0]) * .8778, places=4)
                self.assertEqual(transition.sample(.120, 100), end)
                self.assertEqual(transition.sample(.060, 200), end)
                self.assertNotEqual(transition.sample(.119, 100), end)
                self.assertEqual(transition.sample(.240, 50), end)

    def test_zero_speed_updates_pointer_states_without_scheduling_frames(self):
        dock = Dock.__new__(Dock)
        dock.desktop = SimpleNamespace(cfg={"magnification": True, "animation_speed": 0},
                                       surface_event=Mock())
        dock.root = Mock()
        key = APPS[0][1]
        dock.surface = SimpleNamespace(visible=True, hover=key, redraw=Mock(),
                                       hits=[(8, 8, 48, 48, None, None, key)])
        dock.hovered = dock.pressed = dock.animation = dock.drag = None
        dock.dragging = False
        dock.transforms = {}
        dock.event("move", dock.surface, 20, 20)
        self.assertEqual(dock.transforms[key].sample(0, 0), (1.08, -2))
        dock.event("down", dock.surface, 20, 20)
        self.assertEqual(dock.transforms[key].sample(0, 0), (.98, -2))
        dock.event("up", dock.surface, 20, 20)
        self.assertEqual(dock.transforms[key].sample(0, 0), (1.08, -2))
        dock.surface.hover = None
        dock.event("leave", dock.surface, 0, 0)
        self.assertEqual(dock.transforms, {})
        dock.root.after.assert_not_called()

    def test_size_aware_cache_requests_and_evicts_by_destination(self):
        dock = Dock.__new__(Dock)
        dock.desktop = SimpleNamespace(cfg={}, defer=Mock())
        dock.surface = SimpleNamespace(visible=False)
        dock.icons, dock.builtins, dock.icon_jobs = {}, {}, set()

        def run_job(load, ready, _dispose):
            ready(load())

        dock.worker = SimpleNamespace(submit=run_job)
        with (patch("v08_dock.SIZE_AWARE_ICONS", True),
              patch("v08_dock.shell.builtin_path", return_value="app.exe"),
              patch("v08_dock.shell.get_icon", side_effect=lambda _path, px: px) as load,
              patch("v08_dock.shell.destroy_icon") as destroy):
            dock.update_icons(APPS[:1], 1.5)
            # Pressing an already hovered icon uses the smaller absolute scale.
            dock.request_icon(APPS[0][1], round(40 * .98 * 1.5))
            self.assertEqual([call.args for call in load.call_args_list],
                             [("app.exe", 60), ("app.exe", 65), ("app.exe", 59)])
            dock.update_icons(APPS[:1], 2)
            self.assertEqual({call.args[0] for call in destroy.call_args_list}, {59, 60, 65})
            self.assertEqual(set(dock.icons.values()), {80, 86})

    def test_thumbnail_rects_translate_from_content_dips_to_client_pixels(self):
        dock = Dock.__new__(Dock)
        dock.desktop = SimpleNamespace(area=(0, 0, 1250, 800), scale=1.5,
                                       cfg={"dock_position": "bottom"})
        dock.surface = SimpleNamespace(position=(400, 650, 300, 84))
        dock.preview = SimpleNamespace(hwnd=1)
        origins = iter(((0, 0), (40, 58)))
        dock.preview.place = Mock(side_effect=lambda *_: setattr(dock.preview, "content_origin", next(origins)))
        dock.dismiss_previews = Mock()
        dock.watch = Mock()
        windows = [SimpleNamespace(hwnd=2), SimpleNamespace(hwnd=3)]
        with (patch("v08_dock.window_tracker.same_owner", return_value=True),
              patch("v08_dock.shell.thumbnail", return_value=None) as thumbnail):
            dock.show_previews(windows)
            dock.show_previews(windows)
        rects = [call.args[2] for call in thumbnail.call_args_list]
        coords = [(r.left, r.top, r.right, r.bottom) for r in rects]
        self.assertEqual(coords, [(18, 12, 282, 150), (294, 12, 558, 150),
                                  (58, 70, 322, 208), (334, 70, 598, 208)])

    def test_handle_draws_a_centered_grip_inside_the_content_canvas(self):
        dock = Dock.__new__(Dock)
        for width, height, bounds in ((56, 8, (18, 2, 20, 4)), (8, 56, (2, 18, 4, 20))):
            canvas = SimpleNamespace(width=width, height=height, plate=Mock())
            surface = SimpleNamespace(margin=40)
            dock.paint_handle(surface, canvas)
            self.assertEqual(canvas.plate.call_args.args[:4], bounds)
