from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "Windows island")
class IslandEdgeTests(unittest.TestCase):
    def test_edge_trigger_on_secondary_screen_at_fractional_dpi(self):
        from island_edge import edge_hit
        area = (-1920, 50, 0, 1130)
        self.assertTrue(edge_hit(area, 1.75, "bottom", "center", (-960, 1129)))
        self.assertFalse(edge_hit(area, 1.75, "bottom", "center", (-960, 1110)))
        self.assertFalse(edge_hit(area, 1.75, "bottom", "center", (-10, 1129)))

    def test_hover_opens_controls_and_reading_preempts_alert(self):
        from island_edge import EdgeReveal
        cfg = dict(notch=True, island_edge="top", island_align="center", island_trigger="Edge and alerts")
        desktop = SimpleNamespace(cfg=cfg, area=(0, 0, 1920, 1080), scale=1,
                                  window_list=[], running=True, summoned=True, place_island=Mock())
        host = SimpleNamespace(desktop=desktop, root=Mock(), surface=Mock(visible=False),
                               current=Mock(return_value="media"), style=lambda: "pill",
                               set_drop_edge=Mock(), _panels={"toggles": object()}, show=Mock(), hide=Mock())
        reveal = EdgeReveal(host)
        with patch("island_edge.protected_foreground", side_effect=[False, True]), \
                patch("island_edge.native.cursor", return_value=(960, 0)), \
                patch("island_edge.native.get_monitor", return_value=False):
            reveal.tick()
            self.assertTrue(reveal.visible)
            host.show.assert_called_once_with("toggles")
            reveal.notify()
            reveal.tick()
            self.assertFalse(reveal.visible)
            host.hide.assert_called_once_with("toggles")

    def test_manual_edge_over_pdf_and_fullscreen_with_passive_alerts_hidden(self):
        from island_edge import EdgeReveal
        cfg = dict(notch=True, island_edge="top", island_align="center",
                   island_trigger="Edge and alerts", on_demand=True)
        desktop = SimpleNamespace(cfg=cfg, running=True, summoned=False, window_list=[],
                                  area=(0, 0, 1920, 1080), scale=1, place_island=Mock())
        # A saved file must not redirect a top-edge gesture to the shelf.
        shelf = SimpleNamespace(paths=["document.txt"], dragging=False)
        host = Mock(desktop=desktop, _panels={"toggles": object(), "shelf": shelf})
        host.shelf_drag_active.return_value = False
        host.style.return_value = "pill"
        host.current.return_value = "media"
        host.surface.visible = False
        edge = EdgeReveal(host)

        def bind(lib, name, *args):
            if name == "GetAsyncKeyState":
                return lambda key: 0
            if name == "GetForegroundWindow":
                return lambda: 42
            self.assertEqual(name, "GetWindowTextW")
            return lambda hwnd, buf, size: setattr(buf, "value", "Lecture.pdf - Chrome")

        with (patch("island_edge.native.bind", side_effect=bind),
              patch("island_edge.native.fullscreen_on", return_value=False) as fullscreen,
              patch("island_edge.native.get_monitor", return_value=False),
              patch("island_edge.native.cursor", return_value=(960, 0)) as cursor,
              patch("island_edge.monotonic", return_value=1) as now):
            edge.tick()
            host.show.assert_not_called()
            desktop.summoned = True
            cursor.return_value = (800, 600)
            edge.notify()
            edge.tick()
            self.assertFalse(edge.visible)
            cursor.return_value = (960, 0)
            edge.tick()
            self.assertTrue(edge.visible)
            host.show.assert_called_once_with("toggles")
            host.surface.visible = True
            host.surface.position = (680, 12, 560, 320)
            cursor.return_value = (950, 80)
            now.return_value = 3
            edge.tick()
            self.assertTrue(edge.visible)
            fullscreen.return_value = True
            edge.tick()
            self.assertTrue(edge.visible and edge.edge_active)
            desktop.summoned = False
            edge.tick()
            self.assertFalse(edge.visible or edge.edge_active)
            host.surface.visible = False
            desktop.summoned = True
            edge.notify()
            edge.tick()
            self.assertFalse(edge.visible)
            cursor.return_value = (960, 0)
            edge.tick()
            self.assertTrue(edge.visible and edge.edge_active)
            self.assertEqual(host.show.call_count, 2)
            cursor.return_value = (600, 700)
            now.return_value = 6
            edge.tick()
            self.assertFalse(edge.visible or edge.edge_active)
            fullscreen.return_value = False
            edge.notify()
            edge.tick()
            self.assertFalse(edge.visible)
            cfg["island_trigger"] = "Alerts only"
            cursor.return_value = (960, 0)
            edge.tick()
            self.assertEqual(host.show.call_count, 2)

    def test_fullscreen_placement_requires_manual_activation(self):
        from desktop_island import IslandMixin
        d = IslandMixin()
        d.cfg = dict(notch=True, island_align="center", on_demand=True)
        d.dock = SimpleNamespace(visible=True)
        d.area, d.scale = (0, 0, 1920, 1080), 1
        d._island_geometry = Mock(return_value=(492, 288, "top", 12))
        reveal = SimpleNamespace(visible=True, edge_active=False)
        d.island_controller = SimpleNamespace(fullscreen=True, edge_reveal=reveal)
        d.island, d.place = Mock(), Mock()
        d.summoned = True
        d.place_island()
        self.assertFalse(d.place.call_args.args[1])
        reveal.edge_active = True
        d.place_island()
        d.place.assert_called_with(d.island, True, 492, 288, "top", "center", 12, topmost=True)
        d.summoned = False
        d.place_island()
        self.assertFalse(d.place.call_args.args[1])

    def test_shelf_reappears_after_restart_and_stays_open_through_drag(self):
        from tempfile import TemporaryDirectory
        from island_edge import EdgeReveal
        from island_panels.shelf import create
        from shelf_store import ShelfStore

        with TemporaryDirectory() as folder:
            source = Path(folder) / "file.txt"
            source.touch()
            store = ShelfStore(Path(folder) / "shelf.json")
            store.add([str(source)])
            shelf = create(SimpleNamespace(desktop=SimpleNamespace(path=Path(folder) / "settings.json")))
            cfg = dict(notch=True, island_align="center", island_edge="top",
                       island_trigger="Edge and alerts", island_hide_ms=200)
            desktop = SimpleNamespace(cfg=cfg, area=(0, 0, 1920, 1080), scale=1.25,
                                      window_list=[], running=True, summoned=True, place_island=Mock())
            host = Mock(desktop=desktop, _panels={"shelf": shelf})
            host.current.return_value = "media"
            host.surface.visible = False
            host._show_drop.side_effect = lambda _: setattr(host.current, "return_value", "shelf")
            host.hide.side_effect = lambda _: setattr(host.current, "return_value", "media")
            host.shelf_drag_active.return_value = False
            reveal = EdgeReveal(host)
            with (patch("island_edge.protected_foreground", return_value=False),
                  patch("island_edge.native.get_monitor", return_value=False),
                  patch("island_edge.native.cursor") as cursor,
                  patch("island_edge.monotonic") as clock):
                cursor.return_value, clock.return_value = (0, 400), 1
                reveal.tick()
                bounds, count = host.show_shelf_indicator.call_args.args
                self.assertEqual((bounds[1], count), (0, 1))
                cursor.return_value = (960, 12)
                reveal.tick()
                self.assertTrue(reveal.visible)
                host._show_drop.assert_called_once_with(shelf)
                cursor.return_value, clock.return_value = (40, 400), 5
                shelf.dragging = True
                reveal.tick()
                host.hide.assert_not_called()
                shelf.dragging, clock.return_value = False, 6
                reveal.tick()
                self.assertFalse(reveal.visible)
                self.assertEqual(store.load(), [str(source)])

    def test_weather_cache_expires_thirty_minutes_after_success(self):
        from island_panels.weather import WeatherPanel
        host = Mock()
        host.desktop.cfg = {"weather_city": "Amman"}
        host.desktop.widgets = None
        weather = WeatherPanel(host)
        weather.worker = Mock()
        with patch("island_panels.weather.monotonic", return_value=10):
            weather.refresh()
            weather.received("Amman", "Amman  16 °C")
        with patch("island_panels.weather.monotonic", return_value=1809):
            weather.refresh()
        weather.worker.submit.assert_called_once()
        with patch("island_panels.weather.monotonic", return_value=1810):
            weather.refresh()
        self.assertEqual(weather.worker.submit.call_count, 2)

    def test_weather_uses_only_selected_city_and_geocoded_coordinates(self):
        from island_panels.weather import temperature
        values = [{"results": [{"name": "São Paulo", "latitude": -23.55, "longitude": -46.63}]},
                  {"current": {"temperature_2m": 21.8}}]
        with patch("island_panels.weather.urlopen", side_effect=[BytesIO(json.dumps(v).encode()) for v in values]) as fetch:
            self.assertEqual(temperature("São Paulo").summary, "São Paulo  22 °C")
        self.assertIn("name=S%C3%A3o+Paulo", fetch.call_args_list[0].args[0])
        self.assertIn("temperature_unit=celsius", fetch.call_args_list[1].args[0])
