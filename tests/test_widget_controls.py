from collections import deque
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class WidgetControlsTests(unittest.TestCase):
    def setUp(self):
        from desktop_tray import TrayMixin
        import v08_widgets as widgets
        import v09_settings

        self.module = widgets
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.actions = deque()
        path = Path(self.enterContext(TemporaryDirectory())) / "profile.json"
        display = widgets._Display("test", (0, 0, 1280, 800), (0, 0, 1280, 760), 1)
        self.enterContext(patch.object(widgets, "_displays", return_value=[display]))
        self.saved = dict(screen_x=420, screen_y=170, display="test", w=220, h=112)
        desktop = self.desktop = TrayMixin()
        desktop.edition, desktop.path = v09_settings, path
        desktop.cfg = v09_settings.load(path)
        desktop.cfg.update(widget=True, widget_layout={
            name: {"show": True} for name in widgets.settings.WIDGETS
        })
        desktop.cfg["widget_layout"]["Clock"].update(self.saved)
        v09_settings.save(desktop.cfg, path)
        desktop.root = self.root
        desktop.area, desktop.scale, desktop.summoned = display.work, display.scale, True
        desktop.colors = dict(rim="#666666", solid="#222222", text="#ffffff", tile="#444444")
        desktop.surface_event = Mock()
        desktop.background = Mock()
        desktop.search_panel = None
        desktop.island_controller = SimpleNamespace(fullscreen=False)
        desktop.dock_controller = SimpleNamespace(popup=Mock())
        desktop.open_settings, desktop.sync_widget_controls = Mock(), Mock()
        desktop.toggle, desktop.change, desktop.close = Mock(), Mock(), Mock()
        desktop.defer = lambda action, *args: self.actions.append((action, args))
        desktop.apply_settings = self.apply_settings
        with patch.object(widgets.native, "Surface", side_effect=self.surface):
            self.widgets = desktop.widgets = widgets.Widgets(desktop)
        self.clock = self.widgets.surfaces["Clock"]
        self.widgets.layout()

    @staticmethod
    def surface(title, render, event):
        surface = SimpleNamespace(visible=False, position=None, scale=1, hits=[], pressed=None,
                                  hover=None, redraw=Mock(), event=event, animation_speed=100,
                                  motion=SimpleNamespace(hover=Mock(return_value=0), press=Mock(return_value=0)))

        def place(x, y, w, h, scale, topmost):
            surface.visible = True
            surface.position = x, y, round(w * scale), round(h * scale)
            surface.scale = scale

        surface.place = place
        surface.hide = lambda: setattr(surface, "visible", False)
        return surface

    def apply_settings(self, profile, *, save):
        if save:
            self.desktop.edition.save(profile, self.desktop.path)
        self.desktop.cfg = profile
        self.widgets.layout()

    def drain(self):
        while self.actions:
            action, args = self.actions.popleft()
            action(*args)

    def menu_labels(self, menu):
        end = menu.index("end")
        return [menu.entrycget(i, "label") for i in range(end + 1) if menu.type(i) != "separator"]

    def submenu(self, menu, label):
        return menu.nametowidget(menu.entrycget(label, "menu"))

    def test_hover_reverses_from_current_opacity_and_respects_animation_speed(self):
        hover = self.module._WidgetHover()
        self.assertFalse(hover.set_visible(False, 0, 100))
        self.assertTrue(hover.set_visible(True, 0, 100))
        self.assertEqual(hover.opacity(0, 100), 0)
        partial = hover.opacity(.060, 100)
        self.assertAlmostEqual(partial, self.module.ease(.5))
        self.assertEqual(hover.opacity(.120, 100), 1)
        self.assertTrue(hover.set_visible(False, .060, 100))
        self.assertAlmostEqual(hover.opacity(.060, 100), partial)
        self.assertLess(hover.opacity(.120, 100), partial)
        self.assertEqual(hover.opacity(.180, 100), 0)
        self.assertTrue(hover.set_visible(True, .200, 0))
        self.assertEqual(hover.opacity(.200, 0), 1)

    def test_native_hits_toggle_lock_and_hide_without_starting_drag(self):
        native = self.module.native
        self.clock.animation_speed = 0
        canvas = native.ContentCanvas(None, 1, 220, 112)
        self.addCleanup(canvas.close)

        def paint():
            canvas.hits.clear()
            with patch.object(self.module, "_widget_text") as draw:
                self.widgets.paint_surface("Clock", self.clock, canvas)
            self.clock.hits = list(canvas.hits)
            return draw.call_args_list

        paint()
        self.assertFalse(self.clock.hits)
        native.deliver_pointer(self.clock, "move", None, 40, 40)
        self.clock.motion.hover.return_value = 1
        self.clock.motion.press.return_value = 1
        for locked, lock_glyph in ((False, "\ue785"), (True, "\ue72e")):
            glyphs = paint()[-2:]
            self.assertEqual([call.args[2] for call in glyphs], ["\ue8bb", lock_glyph])
            for call in glyphs:
                self.assertTrue(call.kwargs["icon"])
                self.assertAlmostEqual(call.args[3], 16 * .98)
                self.assertLess(call.args[1][1], 16)
            hide_hit, lock_hit = self.clock.hits
            self.assertEqual(hide_hit[2], 220 - 16)
            self.assertEqual(lock_hit[1], 16)
            self.assertEqual(self.widgets.locked("Clock"), locked)
            x, y = lock_hit[0] + 1, lock_hit[1] + 1
            native.deliver_pointer(self.clock, "down", lock_hit, x, y)
            self.assertIsNone(self.widgets.drag)
            native.deliver_pointer(self.clock, "up", lock_hit, x, y)
            self.drain()
        self.assertFalse(self.widgets.locked("Clock"))
        native.deliver_pointer(self.clock, "leave", None, 0, 0)
        paint()
        self.assertFalse(self.clock.hits)
        native.deliver_pointer(self.clock, "move", None, 40, 40)
        paint()
        hide_hit = self.clock.hits[0]
        x, y = hide_hit[0] + 1, hide_hit[1] + 1
        native.deliver_pointer(self.clock, "down", hide_hit, x, y)
        native.deliver_pointer(self.clock, "up", hide_hit, x, y)
        self.drain()
        self.assertFalse(self.widgets.shown("Clock"))
        self.assertIsNone(self.clock.widget_hover)

    def test_context_menu_and_tray_restore_preserve_saved_geometry(self):
        self.assertEqual(self.widgets.hidden_widget_items(), [])
        self.assertNotIn("Hidden widgets", self.menu_labels(self.desktop.build_tray_menu()))
        initial = self.clock.position
        self.widgets.event("Clock", "context", self.clock, 70, 40)
        self.drain()
        menu = self.desktop.dock_controller.popup.call_args.args[0]
        self.assertEqual(self.menu_labels(menu), ["Hide", "Lock position", "Size", "Settings"])
        self.assertEqual(menu.type("Lock position"), "checkbutton")
        self.assertEqual(menu.entrycget("Size", "state"), "normal")
        sizes = self.submenu(menu, "Size")
        self.assertEqual(self.menu_labels(sizes), ["Compact", "Default", "Large"])
        sizes.invoke("Compact")
        self.assertEqual(self.clock.position, (*initial[:2], 156, 100))
        sizes.invoke("Default")
        self.assertEqual(self.clock.position, (*initial[:2], *self.module.DIMENSIONS["Clock"]))
        self.widgets.change_widget("Clock", **self.saved)
        menu.invoke("Settings")
        self.desktop.open_settings.assert_called_once_with(page="widgets")
        menu.invoke("Lock position")
        locked_menu = self.widgets.build_menu("Clock")
        self.assertEqual(locked_menu.entrycget("Size", "state"), "disabled")
        self.assertTrue(self.root.getboolean(self.root.getvar(locked_menu.entrycget("Lock position", "variable"))))
        locked_menu.invoke("Hide")
        saved = self.desktop.edition.load(self.desktop.path)["widget_layout"]["Clock"]
        self.assertEqual(saved, dict(self.saved, locked=True, show=False))
        self.assertFalse(self.clock.visible)
        self.assertEqual([label for label, _ in self.widgets.hidden_widget_items()], ["Clock"])
        tray = self.desktop.build_tray_menu()
        self.submenu(tray, "Hidden widgets").invoke("Clock")
        self.assertTrue(self.clock.visible)
        self.assertEqual(self.clock.position, initial)
        self.assertEqual(self.desktop.edition.load(self.desktop.path)["widget_layout"]["Clock"],
                         dict(saved, show=True))
        self.assertEqual(self.widgets.hidden_widget_items(), [])

    def test_hidden_widget_callbacks_select_the_named_widget(self):
        self.desktop.cfg["widget_layout"] = {}
        self.desktop.edition.save(self.desktop.cfg, self.desktop.path)
        items = dict(self.widgets.hidden_widget_items())
        self.assertEqual(list(items), list(self.module.settings.WIDGETS[1:]))
        items["Date"]()
        self.assertTrue(self.widgets.shown("Date"))
        self.assertFalse(self.widgets.shown("Music"))

    def test_settings_uses_page_args_and_delivers_to_the_running_process(self):
        from desktop_settings import SettingsMixin, settings_windows

        desktop = SettingsMixin()
        desktop.path, desktop.safe = self.desktop.path, False
        desktop.recovery = SimpleNamespace(hwnd=123)
        desktop.settings_process = None
        process = SimpleNamespace(pid=456, poll=lambda: None)
        with (patch("desktop_settings.subprocess.Popen", return_value=process) as start,
              patch.object(settings_windows, "take_pin_navigation"),
              patch.object(settings_windows, "take_settings_navigation", create=True) as take,
              patch.object(settings_windows, "request_settings_navigation", create=True) as request,
              patch.object(settings_windows, "focus_settings_window") as focus):
            desktop.open_settings(page="widgets")
            self.assertEqual(start.call_args.args[0][-2:], ["--page", "widgets"])
            take.assert_called_once_with(123)
            desktop.open_settings(page="widgets")
            request.assert_called_once_with(123, "widgets", section=None, review=False)
            focus.assert_called_once_with(456)
            start.assert_called_once()

        with (patch.object(settings_windows, "request_settings_navigation", None, create=True),
              patch("desktop_settings.subprocess.Popen") as start,
              patch.object(settings_windows, "focus_settings_window") as focus):
            desktop.open_settings(page="widgets")
            focus.assert_called_once_with(456)
            start.assert_not_called()
