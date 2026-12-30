"""GlassDesk 3.5: Clear glass, the control center, glance cards and the dock folders."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v08_settings
import v09_settings
from focus_timer import FocusTimer
from weather_data import reading


class ProfileTests(unittest.TestCase):
    def test_standard_glass_becomes_clear_once(self):
        old = dict(version=9, dock_glass="Liquid", island_glass="Original")
        profile = v09_settings.normalize(old)
        self.assertEqual({profile[role + "_glass"] for role in ("dock", "island", "widget")}, {"Clear"})
        chosen = v09_settings.normalize({**profile, "dock_glass": "Liquid"})
        self.assertEqual(v09_settings.normalize(chosen)["dock_glass"], "Liquid")
        self.assertEqual(v09_settings.normalize(dict(version=9, dock_glass="Silk"))["dock_glass"], "Silk")

    def test_new_cards_join_an_arranged_desktop_only(self):
        layout = {"Battery": {"show": True, "screen_x": 5, "screen_y": 9}}
        shown = v09_settings.normalize(dict(version=9, weather_city="Nablus", widget_layout=layout))["widget_layout"]
        self.assertEqual(shown["Battery"], layout["Battery"])
        self.assertTrue(shown["Weather"]["show"] and shown["Timer"]["show"])
        self.assertEqual(v09_settings.normalize(dict(version=9))["widget_layout"], {})
        hidden = {"Weather": {"show": False}, "Timer": {"show": False}, **layout}
        kept = v09_settings.normalize(dict(version=9, weather_city="Nablus", widget_layout=hidden))["widget_layout"]
        self.assertFalse(kept["Weather"]["show"] or kept["Timer"]["show"])

    def test_only_a_shortcut_summons_until_the_screen_edge_is_chosen(self):
        profile = v09_settings.normalize({})
        self.assertFalse(profile["recovery_button"] or profile["edge_summon"])
        self.assertTrue(profile["dismiss_on_click"])
        # 3.5.0 saved the edge as on without asking.
        profile = v09_settings.normalize(dict(version=9, edge_summon=True))
        self.assertFalse(profile["edge_summon"])
        profile["edge_summon"] = True
        self.assertTrue(v09_settings.normalize(profile)["edge_summon"])
        profile["dismiss_on_click"] = False
        self.assertFalse(v09_settings.normalize(profile)["dismiss_on_click"])

    def test_every_3_4_setting_survives(self):
        for key in ("lens_frost", "lens_bend", "graphics_policy", "running_mark", "weather_city_id", "studio_icons",
                    "studio_history", "level_timeout_ms", "island_trigger", "island_hide_ms", "stack_previews"):
            self.assertIn(key, v09_settings.normalize({}))
        self.assertIn("Clear", v08_settings.GLASS_MODES)


class TimerAndWeatherTests(unittest.TestCase):
    def test_timer_pauses_resumes_and_finishes_once(self):
        now = [0.0]
        timer = FocusTimer(lambda: now[0], 5)
        self.assertFalse(timer.started)
        timer.toggle()
        now[0] = 60
        timer.toggle()
        now[0] = 500
        self.assertEqual((timer.text(), timer.started, timer.running), ("04:00", True, False))
        timer.toggle()
        now[0] = 740
        self.assertTrue(timer.expired())
        self.assertFalse(timer.expired())
        self.assertEqual(timer.text(), "05:00")

    def test_forecast_values(self):
        value = reading("Nablus", dict(
            current=dict(temperature_2m=11.4, apparent_temperature=0.0, weather_code=3, is_day=1),
            daily=dict(time=["2026-12-29", "2026-12-30"], weather_code=[3, 61],
                       temperature_2m_max=[13.2, None], temperature_2m_min=[7, 6])))
        self.assertEqual((value.temperature, value.feels, value.condition, value.picture), (11, 0, "Cloudy", "cloud"))
        self.assertEqual([(day.label, day.high) for day in value.days], [("Tue", 13)])
        self.assertEqual(value.summary, "Nablus  11 °C")


@unittest.skipUnless(sys.platform == "win32", "Windows desktop")
class DesktopTests(unittest.TestCase):
    def test_live_backdrop_returns_only_over_a_window(self):
        import liquid_layer as layer
        pane = SimpleNamespace(position=(100, 100, 200, 50), optics=("Clear",), covered=False,
                               visible=True, prepared=False, hwnd=7)
        frosted = SimpleNamespace(position=(100, 100, 200, 50), optics=("Liquid",), covered=False)
        with patch.object(layer, "sync") as sync:
            layer.follow_windows((pane, frosted), ([(5, (0, 0, 104, 900))], {}))  # Only touches the edge
            self.assertFalse(pane.covered)
            layer.follow_windows((pane, frosted), ([(2, (0, 0, 250, 900))], {7: 4}))  # In front of the pane
            self.assertFalse(pane.covered)
            layer.follow_windows((pane, frosted), ([(5, (0, 0, 250, 900))], {7: 4}))
            self.assertTrue(pane.covered)
            layer.follow_windows((pane, frosted), ([(5, (0, 0, 250, 900))], {7: 4}))
            sync.assert_called_once_with(pane)
            layer.follow_windows((pane, frosted), ([], {}))
        self.assertFalse(pane.covered or frosted.covered)

    def test_folder_tile_spaces_icons_evenly_inside(self):
        from dock_stacks import folder_cell, paint_stack
        for scale in (1, 1.25, 1.5, 2):
            canvas = SimpleNamespace(scale=scale, px=lambda value, scale=scale: round(value * scale),
                                     icon=Mock(), plate=Mock())
            children = [SimpleNamespace(icon_path=str(index)) for index in range(4)]
            item = SimpleNamespace(children=children, stack_icon=lambda path, px: path)
            paint_stack(canvas, item, (10, 8, 40, 43), dict(scale=1, lift=0, folder=40, ink=(255, 255, 255, 1)))
            left, top, width, height = canvas.plate.call_args.args[:4]
            cell = folder_cell(40, scale)
            draws = [call.args for call in canvas.icon.call_args_list]
            self.assertEqual([round(draw[2] * scale) for draw in draws], [cell] * 4)
            before = round((draws[0][0] - left) * scale)
            after = round((left + width) * scale) - round(draws[1][0] * scale) - cell
            self.assertLessEqual(abs(before - after), 1)
            self.assertGreater(before, 0)

    def test_clear_dock_keeps_marks_off_the_edge(self):
        from v08_dock import geometry
        items = [("a", ("custom", "a"), ""), ("s", ("search", None), "")]
        (width, height), rectangles, _ = geometry(items, False, 59, 39, 8, compact=True)
        self.assertEqual(height, 59)
        self.assertEqual(rectangles[0][0], width - rectangles[1][0] - rectangles[1][2])
        self.assertLess(rectangles[1][2], rectangles[0][2])

    def test_new_cards_continue_the_column(self):
        import v08_widgets as module
        widgets = module.Widgets.__new__(module.Widgets)
        widgets.displays = [module._Display("D", (0, 0, 1920, 1000), (0, 0, 1920, 1080), 1.25)]
        layout = {"Battery": dict(show=True, screen_x=1600, screen_y=400, display="D", w=204, h=106),
                  "Weather": dict(show=True), "Timer": dict(show=True), "Clock": dict(show=False)}
        widgets.desktop = SimpleNamespace(cfg=dict(widget_layout=layout))
        weather = widgets.beside_saved("Weather", layout["Weather"])
        timer = widgets.beside_saved("Timer", layout["Timer"])
        self.assertEqual(weather[:4], (1600, 400 + 132 + 15, 204, 106))
        self.assertEqual(timer[1] - weather[1], 148)
        layout["Battery"]["screen_y"] = 860
        above = widgets.beside_saved("Timer", layout["Timer"])
        self.assertLess(above[1], 860)
        self.assertIsNone(widgets.beside_saved("Battery", layout["Battery"]))

    def test_clear_pixels_are_opaque_until_a_window_is_behind(self):
        import liquid_layer as layer
        import v08_dock as dock
        import v08_native as n
        n.gdiplus_ready()
        s = dock.DockSurface("Clear test", lambda s, c: None, role="dock")
        self.addCleanup(s.close)
        s.style("#15202e", 39, 18, "#15202e", None, None, "dark")
        w, h = 249, 59
        s.prepare(w, h, 1)
        photo = (w, h, bytes((40, 90, 200, 255)) * (w * h))
        with patch.object(layer, "source", return_value=(photo, (0, 0, 1 / w, 1 / h), False)):
            layer.configure(s, dict(dock_glass="Clear"), 2)
            self.assertIsNotNone(s.optical_layer, getattr(s, "failed_optics", None))
            center = (w * 29 + 124) * 4
            free = s.optical_layer.gpu.preview_pixels()
            self.assertEqual(free[center + 3], 255)
            self.assertGreater(free[center + 2], free[center])  # The picture's color comes through
            s.covered = True
            s.optical_layer.checked = s.position
            layer.sync(s)
            self.assertLess(s.optical_layer.gpu.preview_pixels()[center + 3], 40)


class ControlCenterTests(unittest.TestCase):
    def test_opening_another_window_closes_the_panel_first(self):
        from types import SimpleNamespace
        from island_panels.toggles import TogglesPanel
        steps = []
        host = SimpleNamespace(hide=lambda name: steps.append(("hide", name)))
        TogglesPanel._leave(SimpleNamespace(id="toggles"), host, lambda: steps.append("open"))
        self.assertEqual(steps, [("hide", "toggles"), "open"])


if __name__ == "__main__":
    unittest.main()
