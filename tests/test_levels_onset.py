"""Exercise queued volume keys and isolate the wallpaper cache regression."""

from contextlib import nullcontext
import ctypes as C
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_island_host import Clock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    import island_host
    from island_panels import levels
    import system_levels
    import theme


@unittest.skipUnless(sys.platform == "win32", "native levels are Windows-only")
class LevelsOnsetTests(unittest.TestCase):
    def setUp(self):
        self.root = Clock()
        desktop = SimpleNamespace(root=self.root, cfg={"animation_speed": 100}, place_island=Mock())
        surface = SimpleNamespace(visible=True, hits=[], redraw=Mock())
        clock = lambda: self.root.now / 1000
        self.enterContext(patch.object(island_host, "monotonic", clock))
        self.enterContext(patch.object(levels, "monotonic", clock))
        self.enterContext(patch.object(system_levels, "monotonic", clock))
        self.enterContext(patch.object(island_host.native, "flush_compositor"))
        with patch.object(island_host.native, "Surface", return_value=surface):
            self.host = island_host.IslandHost(desktop)
        self.enterContext(patch.object(theme, "_actions", self.host._actions))
        self.addCleanup(self.host.close)

        media = island_host.Panel()
        media.id, media.priority = "media", 0
        media.size = Mock(return_value=(200, 40))
        self.host.register(media)
        self.media = media
        self.started, self.allow_snapshot, self.primed = Event(), Event(), Event()
        self.addCleanup(self.allow_snapshot.set)
        self.read = Mock(side_effect=self.read_volume)
        prime = system_levels._Subscription.prime_volume

        def prime_volume(subscription, level, muted):
            prime(subscription, level, muted)
            self.primed.set()

        self.enterContext(patch.object(system_levels._Subscription, "prime_volume", prime_volume))
        self.enterContext(patch.multiple(
            system_levels, _com=nullcontext, _audio_devices=lambda: nullcontext("devices"),
            _endpoint=lambda _: nullcontext("endpoint"), _default_changes=lambda *_: nullcontext(),
            _volume_changes=self.volume_changes, _read_volume=self.read, _watch_brightness=Mock(),
        ))
        key_type = system_levels._VolumeKeys

        def create_keys(*args):
            self.keys = key_type(*args)
            return self.keys

        with patch.object(system_levels._VolumeKeys, "run"), patch.object(
            system_levels, "_VolumeKeys", side_effect=create_keys
        ):
            self.panel = levels.LevelsPanel(self.host)
        self.host.register(self.panel)
        self.assertTrue(self.started.wait(2))

    def read_volume(self, _endpoint):
        self.started.set()
        if not self.allow_snapshot.wait(4):
            raise OSError("test did not release the initial read")
        return .48, False

    def volume_changes(self, _endpoint, changed):
        self.endpoint_changed = changed
        return nullcontext()

    def key(self, vk=0xAF, message=0x100):
        data = system_levels._KeyData(vk=vk)
        self.keys.observe(0, message, C.addressof(data))

    def drain_next(self):
        callback, args = self.host._actions.get(timeout=2)
        callback(*args)

    def test_hidden_desktop_accepts_keys_and_restores_hidden_state(self):
        from desktop_core import Desktop
        from v09_settings import normalize
        desktop = Desktop.__new__(Desktop)
        desktop.cfg = normalize({"on_demand": True, "notch": False, "dock": False,
                                 "island_trigger": "Alerts only", "topmost": False})
        desktop.summoned = False
        desktop.island_controller, desktop.island = self.host, self.host.surface
        desktop.area, desktop.scale = (0, 0, 1920, 1080), 1.25
        desktop.dock = Mock(visible=False)
        self.host.desktop = desktop
        self.host.fullscreen = True
        self.host.edge_reveal = SimpleNamespace(visible=False)
        surface = self.host.surface
        surface.visible, surface.prepared = False, True
        surface.place = Mock(side_effect=lambda *_: setattr(surface, "visible", True))
        surface.hide = Mock(side_effect=lambda: setattr(surface, "visible", False))
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))
        self.key()
        self.root.drain()
        self.assertTrue(surface.visible)
        self.assertFalse(surface.prepared)
        self.assertTrue(surface.place.call_args.args[-1])
        self.assertEqual(surface.place.call_args.args[2:4], self.panel.size(1))
        self.root.advance(1000)
        self.panel.level_changed("brightness", .39, None)
        self.assertEqual((self.panel.kind, self.panel.level), ("brightness", .39))
        self.root.advance(1300)
        self.panel.level_changed("brightness", .49, None)
        self.root.advance(1499)
        self.assertTrue(surface.visible)
        self.root.advance(1)
        self.assertFalse(surface.visible)
        self.assertFalse(desktop.summoned)
        desktop.dock.place.assert_not_called()
        desktop.cfg["island_levels"] = False
        self.assertFalse(self.keys.enabled())
        self.panel.level_changed("brightness", .59, None)
        self.assertEqual(self.host.current(), "media")

    def test_key_starts_morph_while_initial_read_is_blocked(self):
        self.media.size.return_value = (360, 80)
        self.host.request_redraw()
        self.root.advance(40)
        self.assertEqual(self.host._morph.target, (360, 80))

        self.key()
        self.assertEqual(self.host.current(), "media")
        self.root.drain()
        self.assertEqual(self.host.current(), "levels")
        self.assertEqual(self.host._morph.target, self.panel.size(1))
        self.assertIsNone(self.panel.level)
        hide_timer = self.host._hide_timers["levels"]

        self.allow_snapshot.set()
        self.drain_next()
        self.assertEqual(self.panel.level, .48)
        self.assertEqual(self.host._hide_timers["levels"], hide_timer)
        self.endpoint_changed(.50, False)
        self.drain_next()
        self.assertEqual(self.panel.level, .50)
        self.read.assert_called_once_with("endpoint")

    def test_key_uses_warmed_value_without_an_endpoint_change(self):
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))
        self.assertTrue(self.host._actions.empty())
        self.key(vk=0x41)
        self.key(message=0x101)
        self.root.drain()
        self.assertEqual(self.host.current(), "media")

        for _ in range(2):
            self.key()
            self.root.drain()
            self.assertEqual(self.host.current(), "levels")
            self.assertEqual(self.panel.level, .48)
            self.root.advance(1500)
            self.assertEqual(self.host.current(), "media")
        self.read.assert_called_once_with("endpoint")

        self.key()
        self.host.close()
        self.root.drain()
        self.assertEqual(self.host.current(), "media")

    def test_first_morph_frame_paints_glyph_and_bar_in_the_key_tick(self):
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))
        surface = self.host.surface
        surface.hwnd = 42
        self.host.desktop.background = Mock()
        self.host.desktop.contrast = False
        canvas = Mock(width=200, height=40)

        def paint(hwnd):
            self.assertEqual(hwnd, surface.hwnd)
            self.assertEqual(self.root.now, 0)
            self.assertEqual(self.host.dimensions(), (200, 40))
            self.host.desktop.place_island.assert_called_once_with()
            self.host.paint(surface, canvas)

        with patch.object(island_host.native, "update_window", side_effect=paint) as update:
            self.key()
            self.root.drain()

        update.assert_called_once_with(surface.hwnd)
        self.assertTrue(self.host.is_morphing())
        glyph, *_ = canvas.icon.call_args.args
        self.assertEqual(glyph, levels.VOLUME_LOW)
        track, fill = (call.args[2] for call in canvas.plate.call_args_list)
        self.assertGreater(track, 0)
        self.assertAlmostEqual(fill / track, .48)

    def test_queued_key_retargets_from_interpolated_geometry_on_same_tick(self):
        self.media.size.return_value = (360, 80)
        self.host.request_redraw()
        self.root.advance(40)
        old_timer = self.host._morph_timer
        old_size = self.host.dimensions()
        duration = island_host.MORPH_MS
        amount = island_host.ease(40 / duration)
        expected = round(200 + 160 * amount), round(40 + 40 * amount)
        self.assertNotEqual(old_size, expected)

        self.key()
        self.host.desktop.place_island.reset_mock()
        self.root.drain()

        self.assertEqual(self.root.now, 40)
        self.assertEqual(self.host.current(), "levels")
        self.assertEqual(self.host.dimensions(), expected)
        self.assertNotIn(old_timer, self.root.timers)
        self.host.desktop.place_island.assert_called_once_with()
        self.root.advance(duration)
        self.assertEqual(self.host.dimensions(), self.panel.size(1))

    def test_only_new_input_moves_the_volume_hide_deadline(self):
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))

        self.key()
        self.root.advance(25)
        self.root.drain()
        first = self.host._hide_timers["levels"]
        self.assertEqual(self.root.timers[first][0], 1500)

        self.root.advance(155)
        self.endpoint_changed(.52, False)
        self.drain_next()
        self.assertEqual(self.panel.level, .52)
        self.assertEqual(self.host._hide_timers["levels"], first)

        self.root.advance(1220)
        self.key()
        self.root.advance(15)
        self.root.drain()
        second = self.host._hide_timers["levels"]
        self.assertNotEqual(second, first)
        self.assertEqual(self.root.timers[second][0], 2900)
        self.endpoint_changed(.56, True)
        self.drain_next()
        self.assertEqual((self.panel.level, self.panel.muted), (.56, True))
        self.assertEqual(self.host._hide_timers["levels"], second)

        self.root.advance(1484)
        self.assertEqual(self.host.current(), "levels")
        self.root.advance(1)
        self.assertEqual(self.host.current(), "media")

        self.key()
        self.root.drain()
        self.root.advance(1500)
        self.endpoint_changed(.6, False)
        self.drain_next()
        self.assertEqual(self.host.current(), "media")

        self.key()
        self.root.drain()
        self.assertEqual(self.panel.level, .6)

    def test_late_morph_key_redraws_without_restarting_geometry(self):
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))
        self.key()
        self.root.drain()
        self.endpoint_changed(.50, False)
        self.drain_next()
        self.root.advance(140)
        original_morph = self.host._morph
        self.host.surface.redraw.reset_mock()
        self.key()
        self.root.advance(20)
        self.assertIs(self.host._morph, original_morph)
        self.assertFalse(self.host.is_morphing())
        hide_timer = self.host._hide_timers["levels"]

        self.assertAlmostEqual(self.panel._bar_level(self.root.now / 1000), .52)
        self.host.surface.redraw.assert_called()
        self.assertEqual(self.root.timers[hide_timer][0], 1640)

    def test_full_size_repeat_paints_prediction_and_corrects_without_restarting_hide(self):
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))
        self.key()
        self.root.drain()
        self.endpoint_changed(.50, False)
        self.drain_next()
        self.root.advance(200)
        self.assertFalse(self.host.is_morphing())

        surface = self.host.surface
        surface.hwnd = 42
        self.host.desktop.background = Mock()
        self.host.desktop.contrast = False
        frames = []

        def paint(hwnd):
            self.assertEqual(hwnd, surface.hwnd)
            width, height = self.host.dimensions()
            canvas = Mock(width=width, height=height)
            self.host.paint(surface, canvas)
            track, fill = (call.args[2] for call in canvas.plate.call_args_list)
            frames.append((self.root.now, fill / track))

        with patch.object(island_host.native, "update_window", side_effect=paint):
            self.key()
            self.root.drain()
            self.assertEqual(frames, [(200, .52)])
            hide_timer = self.host._hide_timers["levels"]
            self.endpoint_changed(.515625, False)
            self.drain_next()

        self.assertEqual(frames, [(200, .52), (200, .515625)])
        self.assertEqual(self.root.timers[hide_timer][0], 1700)
        self.assertEqual(self.host._hide_timers["levels"], hide_timer)

    def test_older_readback_keeps_newer_prediction_until_its_callback(self):
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))
        self.key()
        self.key()
        self.root.drain()
        self.assertAlmostEqual(self.panel.level, .52)
        self.endpoint_changed(.50, False)
        self.drain_next()
        self.assertAlmostEqual(self.panel.level, .52)
        self.endpoint_changed(.515625, False)
        self.drain_next()
        self.assertAlmostEqual(self.panel.level, .515625)

    def test_volume_slider_write_counts_as_input_and_its_readback_does_not(self):
        self.allow_snapshot.set()
        self.assertTrue(self.primed.wait(2))
        self.key()
        self.root.drain()
        self.root.advance(300)

        with patch.object(system_levels, "_invoke") as invoke:
            system_levels.set_volume(.65)
        invoke.assert_called_once()
        self.root.advance(40)
        self.root.drain()
        timer = self.host._hide_timers["levels"]
        self.assertEqual(self.root.timers[timer][0], 1800)

        self.root.advance(100)
        self.endpoint_changed(.65, False)
        self.drain_next()
        self.assertEqual(self.panel.level, .65)
        self.assertEqual(self.host._hide_timers["levels"], timer)

    def test_brightness_slider_readback_does_not_move_its_deadline(self):
        self.host.desktop.cfg["brightness_slider_popup"] = True
        self.root.advance(100)
        with patch.multiple(
            system_levels, _wmi=lambda: nullcontext("wmi"),
            _active_monitor=Mock(return_value=("panel", 50)),
            _wmi_rows=Mock(return_value=[("panel", "methods")]),
            _write_brightness=Mock(return_value=True),
        ):
            self.assertTrue(system_levels.set_brightness(.65))
        self.root.advance(20)
        self.root.drain()
        timer = self.host._hide_timers["levels"]
        self.assertEqual(self.root.timers[timer][0], 1600)

        self.root.advance(150)
        system_levels._listener.emit("brightness", .65, None)
        self.root.drain()
        self.assertEqual(self.host._hide_timers["levels"], timer)
        self.root.advance(1330)
        self.assertEqual(self.host.current(), "media")

        self.host.desktop.cfg["brightness_key_popup"] = False
        system_levels._listener.emit("brightness", .70, None)
        self.root.drain()
        self.assertEqual(self.host.current(), "media")
        self.assertEqual(self.panel._brightness, .70)
        self.host.desktop.cfg["brightness_slider_popup"] = False
        self.panel.slider_committed("brightness", .72, .1)
        self.assertEqual(self.host.current(), "media")

    def test_hook_consumes_only_owned_key_pairs_and_queues_one_mute(self):
        self.allow_snapshot.set()
        def key(vk, message=0x100, code=0):
            data = system_levels._KeyData(vk=vk)
            return self.keys.observe(code, message, C.addressof(data))
        self.assertFalse(key(0x41))
        self.assertFalse(key(0xAF, code=-1))
        for vk in (0xAD, 0xAE, 0xAF):
            self.assertTrue(key(vk))
            if vk == 0xAD:
                self.assertTrue(key(vk))
            self.assertTrue(key(vk, 0x101))
            self.assertEqual(self.keys.writes.get_nowait(), vk)
            self.assertTrue(self.keys.writes.empty())
        self.host.desktop.cfg["volume_key_popup"] = False
        self.assertFalse(key(0xAF))
        self.assertFalse(key(0xAF, 0x101))

    def test_installed_native_callback_returns_one_and_forwards_other_keys(self):
        self.allow_snapshot.set()
        observed = []
        def install(kind, callback, module, thread):
            self.assertEqual((kind, thread), (13, 0))
            for vk in (0xAF, 0x41):
                data = system_levels._KeyData(vk=vk)
                observed.append(callback(0, 0x100, C.addressof(data)))
            return 123
        forwarded = Mock(return_value=17)
        removed = Mock()
        functions = dict(SetThreadDesktop=lambda _: True, SetWindowsHookExW=install,
                         CallNextHookEx=forwarded, UnhookWindowsHookEx=removed,
                         GetMessageW=lambda *_: 0, PeekMessageW=lambda *_: 0)
        self.keys.desktop = 1
        with patch.object(system_levels, "_winapi", side_effect=lambda _, name, *args: functions[name]), \
             patch.object(system_levels, "Thread"):
            self.keys.run()
        self.assertEqual(observed, [1, 17])
        forwarded.assert_called_once()
        removed.assert_called_once_with(123)


@unittest.skipUnless(sys.platform == "win32", "native wallpaper sampling is Windows-only")
class WallpaperCacheTests(unittest.TestCase):
    def test_invalidation_resamples_rewritten_bitmap_with_same_mtime(self):
        from PIL import Image

        native = island_host.native
        directory = self.enterContext(TemporaryDirectory())
        path = Path(directory) / "wallpaper.png"
        Image.new("RGB", (200, 100), "white").save(path)
        original = path.stat()

        def monitor(_, output):
            output._obj.monitor = native.W.RECT(0, 0, 200, 100)
            return True

        self.enterContext(patch.object(native, "_current_wallpaper", return_value=str(path)))
        self.enterContext(patch.object(native.winreg, "OpenKey", side_effect=OSError))
        self.enterContext(patch.object(native, "monitor_at", return_value=1))
        self.enterContext(patch.object(native, "get_monitor", side_effect=monitor))
        native.invalidate_wallpaper()
        self.addCleanup(native.invalidate_wallpaper)

        region = (80, 20, 40, 60)
        self.assertEqual(native._wallpaper_luma(region), 1.)
        Image.new("RGB", (200, 100), "black").save(path)
        os.utime(path, ns=(original.st_atime_ns, original.st_mtime_ns))
        self.assertEqual(path.stat().st_mtime_ns, original.st_mtime_ns)
        self.assertEqual(native._wallpaper_luma(region), 1.)

        native.invalidate_wallpaper()
        self.assertEqual(native._wallpaper_luma(region), 0.)
