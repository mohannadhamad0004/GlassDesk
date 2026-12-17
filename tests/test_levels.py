"""Exercise the production island and the levels popup without a display."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_island_host import Clock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    import island_host
    from island_panels import levels
    from v08_island import Island, MediaPanel


@unittest.skipUnless(sys.platform == "win32", "native island is Windows-only")
class LevelsTests(unittest.TestCase):
    def setUp(self):
        self.root = Clock()
        surface = SimpleNamespace(visible=True, hits=[], pressed=None, redraw=Mock())
        self.desktop = SimpleNamespace(
            root=self.root, cfg={"animation_speed": 100}, scale=1.0, contrast=False,
            background=Mock(), place_island=Mock(), surface_event=Mock(),
        )
        self.unsubscribe = Mock()
        self.enterContext(patch.object(MediaPanel, "close"))
        self.enterContext(patch.object(MediaPanel, "on_hide"))
        self.enterContext(patch.object(island_host.native, "flush_compositor"))
        clock = lambda: self.root.now / 1000
        self.enterContext(patch.object(levels, "monotonic", clock))
        self.enterContext(patch.object(island_host, "monotonic", clock))
        with (patch.object(levels.system_levels, "subscribe", return_value=self.unsubscribe) as subscribe,
              patch.object(island_host.native, "Surface", return_value=surface),
              patch.object(MediaPanel, "start")):
            self.host = Island(self.desktop)
        self.addCleanup(self.host.close)
        self.callback = subscribe.call_args.args[0]

    def paint(self):
        width, height = self.host.dimensions()
        canvas = Mock(width=width, height=height)
        self.host.paint(self.host.surface, canvas)
        return canvas

    def emit(self, *event):
        # Simulate an endpoint notification delivered at the desktop's 25 ms UI poll.
        self.root.glassdesk_actions.put((self.callback, event))
        self.root.advance(25)
        self.root.drain()

    def test_custom_deadline_and_optional_percentage(self):
        self.desktop.cfg.update(level_timeout_ms=900, show_level_percent=False)
        self.emit("volume", .43, False)
        self.paint().text.assert_not_called()
        self.root.advance(899)
        self.assertEqual(self.host.current(), "levels")
        self.desktop.cfg["show_level_percent"] = True
        self.assertEqual(self.paint().text.call_args.args[4], "43%")
        self.root.advance(1)
        self.assertEqual(self.host.current(), "media")

    def test_volume_shows_within_budget_eases_to_endpoint_and_expires(self):
        self.assertEqual(self.host.current(), "media")
        self.emit("volume", .45, False)
        shown = self.root.now
        self.assertLessEqual(shown, 150)
        self.assertEqual(self.host.current(), "levels")
        self.assertEqual(self.paint().plate.call_count, 1)
        self.root.advance(32)
        track, fill = [call.args[2] for call in self.paint().plate.call_args_list]
        self.assertGreater(fill, 0)
        self.assertLess(fill / track, .45)
        self.root.advance(88)
        canvas = self.paint()
        track, fill = [call.args[2] for call in canvas.plate.call_args_list]
        self.assertAlmostEqual(fill / track, .45)
        self.assertEqual(canvas.icon.call_args.args[0], levels.VOLUME_LOW)
        self.root.advance(shown + 1499 - self.root.now)
        self.assertEqual(self.host.current(), "levels")
        self.root.advance(1)
        self.assertEqual(self.host.current(), "media")

    def test_valid_update_resets_timeout_but_unsupported_brightness_does_not(self):
        self.desktop.cfg["animation_speed"] = 0
        self.emit("brightness", None, None)
        self.assertEqual(self.host.current(), "media")
        self.emit("volume", 1, True)
        self.assertEqual(self.paint().icon.call_args.args[0], levels.MUTE)
        self.root.advance(1000)
        self.desktop.cfg["brightness_key_popup"] = False
        self.emit("brightness", .6, None)
        self.assertEqual(self.paint().icon.call_args.args[0], levels.MUTE)
        self.desktop.cfg["brightness_slider_popup"] = True
        self.host._panels["levels"].slider_committed("brightness", .6, self.root.now / 1000)
        canvas = self.paint()
        self.assertEqual(canvas.icon.call_args.args[0], levels.SUN)
        track, fill = [call.args[2] for call in canvas.plate.call_args_list]
        self.assertAlmostEqual(fill / track, .6)
        self.root.advance(1000)
        self.emit("brightness", None, None)
        self.root.advance(474)
        self.assertEqual(self.host.current(), "levels")
        self.root.advance(1)
        self.assertEqual(self.host.current(), "media")

    def test_repeated_volume_retargets_current_bar_and_close_releases_timers(self):
        self.emit("volume", 1, False)
        self.root.advance(32)
        self.root.glassdesk_actions.put((self.callback, ("volume", .2, False)))
        before = [call.args[2] for call in self.paint().plate.call_args_list]
        self.root.drain()
        after = [call.args[2] for call in self.paint().plate.call_args_list]
        self.assertEqual(after, before)
        self.host.close()
        self.host.close()
        self.unsubscribe.assert_called_once_with()
        self.assertFalse(self.root.timers)
        self.emit("volume", .5, False)
        self.assertFalse(self.root.timers)

    def test_discovery_skips_bad_and_unavailable_modules(self):
        modules = [SimpleNamespace(name=name) for name in ("bad", "absent", "working")]
        extension = Mock(spec=island_host.Panel)
        extension.id = "extension"
        absent, working = Mock(return_value=None), Mock(return_value=extension)
        with (patch.object(island_host, "iter_modules", return_value=modules),
              patch.object(island_host, "import_module", side_effect=[ImportError("broken"),
                           SimpleNamespace(create=absent), SimpleNamespace(create=working)]),
              self.assertLogs(island_host.__name__, "ERROR") as logs):
            self.host.discover_panels()
        self.assertIn("Could not load island panel bad", logs.output[0])
        absent.assert_called_once_with(self.host)
        working.assert_called_once_with(self.host)
        self.assertIs(self.host._panels["extension"], extension)
