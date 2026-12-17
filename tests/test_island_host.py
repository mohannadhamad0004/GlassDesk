"""Exercise the island host with deterministic timers and without visible windows."""

from pathlib import Path
from queue import Empty
import sys
from tempfile import TemporaryDirectory
from threading import Thread, get_ident
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    from desktop_island import IslandMixin
    import island_host
    from v09_settings import load, normalize, save


class Clock:
    def __init__(self):
        self.now = 0
        self.next_timer = 0
        self.timers = {}

    def after(self, delay, action, *args):
        self.next_timer += 1
        self.timers[self.next_timer] = self.now + delay, action, args
        return self.next_timer

    def after_cancel(self, timer):
        self.timers.pop(timer, None)

    def advance(self, ms):
        end = self.now + ms
        while self.timers:
            timer = min(self.timers, key=lambda key: self.timers[key][0])
            when, action, args = self.timers[timer]
            if when > end:
                break
            del self.timers[timer]
            self.now = when
            action(*args)
        self.now = end

    def drain(self):
        while True:
            try:
                action, args = self.glassdesk_actions.get_nowait()
            except Empty:
                return
            action(*args)


@unittest.skipUnless(sys.platform == "win32", "native island is Windows-only")
class IslandHostTests(unittest.TestCase):
    def setUp(self):
        self.root = Clock()
        self.surface = SimpleNamespace(visible=True, hits=[], pressed=None, redraw=Mock())
        self.desktop = SimpleNamespace(
            root=self.root, cfg={"animation_speed": 0}, scale=1.5, background=Mock(),
            surface_event=Mock(), place_island=Mock(),
        )
        self.enterContext(patch.object(island_host, "monotonic", lambda: self.root.now / 1000))
        self.flush_compositor = self.enterContext(patch.object(island_host.native, "flush_compositor"))
        with patch.object(island_host.native, "Surface", return_value=self.surface):
            self.host = island_host.IslandHost(self.desktop)
        self.addCleanup(self.host.close)
        self.media = self.panel("media", 0)

    def panel(self, panel_id, priority, size=(200, 60), transient=False, accepts_drop=False):
        panel = Mock(spec=island_host.Panel)
        panel.configure_mock(id=panel_id, priority=priority, transient=transient, hide_after_ms=1500)
        panel.size.return_value = size
        panel.accepts_drop.return_value = accepts_drop
        self.host.register(panel)
        return panel

    def test_priority_lifecycle_and_last_requested_tie(self):
        toggles = self.panel("toggles", 10)
        shelf = self.panel("shelf", 10)
        levels = self.panel("levels", 20, transient=True)
        self.media.on_show.assert_called_once_with(self.host)
        self.assertEqual(self.host.current(), "media")
        with self.assertRaises(ValueError):
            self.host.register(self.media)
        for target, current in (("toggles", "toggles"), ("levels", "levels"), ("shelf", "levels")):
            self.host.show(target)
            self.assertEqual(self.host.current(), current)
        self.media.on_hide.assert_called_once_with(self.host)
        self.host.hide("levels")
        levels.on_hide.assert_called_once_with(self.host)
        self.assertEqual(self.host.current(), "shelf")
        shelf.on_show.assert_called_once_with(self.host)
        self.host.show("toggles")
        self.assertEqual(self.host.current(), "toggles")
        self.host.hide("shelf")
        self.host.hide("toggles")
        self.assertEqual(self.host.current(), "media")
        self.assertEqual(self.media.on_show.call_count, 2)
        self.media.size.assert_called_with(1.5)
        self.host.paint(self.surface, "canvas")
        self.desktop.background.assert_called_once_with(self.surface, "canvas")
        self.media.paint.assert_called_once_with(self.host, "canvas")
        self.media.event.return_value = True
        self.assertTrue(self.host.event("down", self.surface, 16, 20))
        self.media.event.assert_called_once_with(self.host, "down", 16, 20)

    def test_transient_timeout_poke_and_optional_reset(self):
        self.panel("levels", 20, transient=True)
        self.host.show("levels")
        self.root.advance(1000)
        self.host.poke("levels")
        self.root.advance(1000)
        self.host.show("levels", transient_reset=False)
        self.root.advance(499)
        self.assertEqual(self.host.current(), "levels")
        self.root.advance(1)
        self.assertEqual(self.host.current(), "media")

        self.host.show("levels")
        self.root.advance(1499)
        self.host.show("levels")
        self.root.advance(1499)
        self.assertEqual(self.host.current(), "levels")
        self.root.advance(1)
        self.assertEqual(self.host.current(), "media")

    def test_morph_uses_token_easing_and_speed_and_interrupts_from_displayed_size(self):
        self.panel("toggles", 10, (400, 160))
        self.panel("shelf", 10, (320, 100))
        self.desktop.cfg["animation_speed"] = 200
        duration = 75
        self.host.show("toggles")
        self.assertEqual(self.host.dimensions(), (200, 60))
        self.root.advance(30)
        fraction = island_host.ease(30 / duration)
        middle = round(200 + 200 * fraction), round(60 + 100 * fraction)
        self.assertEqual(self.host.dimensions(), middle)
        self.host.show("shelf")
        self.assertEqual(self.host.dimensions(), middle)
        self.root.advance(duration - 1)
        self.assertTrue(self.root.timers)
        self.root.advance(1)
        self.assertFalse(self.root.timers)
        self.assertEqual(self.host.dimensions(), (320, 100))
        self.desktop.cfg["animation_speed"] = 0
        self.host.hide("shelf")
        self.assertEqual(self.host.dimensions(), (400, 160))
        self.assertFalse(self.root.timers)

    def test_morph_frames_keep_their_deadline_after_a_late_callback(self):
        self.panel("toggles", 10, (400, 160))
        self.desktop.cfg["animation_speed"] = 100

        for action, target in ((self.host.show, (400, 160)), (self.host.hide, (200, 60))):
            with self.subTest(target=target):
                began = self.root.now
                self.desktop.place_island.reset_mock()
                action("toggles")
                self.desktop.place_island.assert_called_once_with()

                # Deliver the first scheduled callback ten milliseconds late.
                _, frame, args = self.root.timers.pop(self.host._morph_timer)
                self.root.now = began + 25
                frame(*args)
                next_due, _, _ = self.root.timers[self.host._morph_timer]
                self.assertEqual(next_due, began + 30)

                self.root.advance(124)
                self.assertTrue(self.host.is_morphing())
                self.root.advance(1)
                self.assertFalse(self.host.is_morphing())
                self.assertEqual(self.host.dimensions(), target)
        self.flush_compositor.assert_not_called()

    def test_morph_does_not_upload_an_extra_frame_within_two_pixels_of_target(self):
        self.panel("toggles", 10, (400, 160))
        self.desktop.cfg["animation_speed"] = 100
        self.desktop.scale = 1
        self.host.show("toggles")
        self.root.advance(112)

        _, frame, args = self.root.timers.pop(self.host._morph_timer)
        self.root.now = 128
        frame(*args)
        self.assertEqual(self.host.dimensions(), (400, 160))
        self.desktop.place_island.reset_mock()
        self.root.advance(22)

        self.assertFalse(self.host.is_morphing())
        self.desktop.place_island.assert_not_called()

    def test_morph_services_queued_input_before_the_next_placement(self):
        self.panel("levels", 20, (288, 48))
        self.panel("shelf", 30, (320, 100))
        self.desktop.cfg["animation_speed"] = 100
        self.host.show("levels")
        placements = []
        self.desktop.place_island.side_effect = lambda: placements.append(self.host.current())
        self.host.input_pending = lambda: True
        self.host._enqueue(self.host.show, "shelf")
        self.root.advance(island_host.MORPH_FRAME_MS)

        self.assertEqual(placements, ["shelf"])
        self.assertEqual(self.host._morph.target, (320, 100))
        self.flush_compositor.assert_not_called()

    def test_cross_thread_show_poke_and_hide_wait_for_ui_queue(self):
        levels = self.panel("levels", 20, transient=True)
        ui_thread = get_ident()
        levels.on_show.side_effect = lambda host: self.assertEqual(get_ident(), ui_thread)
        levels.on_hide.side_effect = lambda host: self.assertEqual(get_ident(), ui_thread)
        for action, before, after in ((self.host.show, "media", "levels"),
                                      (self.host.poke, "levels", "levels"),
                                      (self.host.hide, "levels", "media")):
            timers = dict(self.root.timers)
            thread = Thread(target=action, args=("levels",))
            thread.start()
            thread.join()
            self.assertEqual(self.host.current(), before)
            self.assertEqual(self.root.timers, timers)
            self.root.drain()
            self.assertEqual(self.host.current(), after)
        self.assertFalse(self.root.timers)

    def test_native_file_drop_queues_shelf_activation_and_delivery(self):
        import ctypes as C
        from ctypes import wintypes as W

        shelf = self.panel("shelf", 10, accepts_drop=True)
        target = island_host._DropTarget.__new__(island_host._DropTarget)
        target.host, target.ole = self.host, Mock()
        paths = [r"C:\Data\notes.txt", r"C:\Data\تقرير.docx"]

        def query_drop(_handle, index, buffer, _length):
            if index == 0xFFFFFFFF:
                return len(paths)
            if buffer is not None:
                buffer.value = paths[index]
            return len(paths[index])

        with (patch.object(island_host.native, "com_call", return_value=Mock(return_value=0)),
              patch.object(island_host.native, "bind") as release,
              patch.object(island_host, "query_drop", side_effect=query_drop)):
            effect = C.pointer(W.DWORD(7))
            self.assertEqual(target.drag_enter(None, 1, 0, W.POINT(), effect), 0)
            self.assertEqual(effect[0], 4)
            self.assertEqual(self.host.current(), "media")
            self.assertEqual(target.drop(None, 1, 0, W.POINT(), effect), 0)
            shelf.drop.assert_not_called()
            release.return_value.assert_called_once()
            self.root.drain()
            self.assertEqual(self.host.current(), "shelf")
            shelf.drop.assert_called_once_with(self.host, paths)

    def test_file_drag_wins_over_levels_for_fast_and_slow_drops(self):
        shelf = self.panel("shelf", 10, accepts_drop=True)
        self.panel("levels", 20)
        for count in (1, 5):
            for pause in (False, True):
                self.host.show("levels")
                self.assertTrue(self.host._drag_enter())
                if pause:
                    self.root.drain()
                    self.assertEqual(self.host.current(), "shelf")
                paths = [f"file-{i}" for i in range(count)]
                self.host._enqueue(self.host._receive_drop, shelf.id, paths)
                self.root.drain()
                self.assertEqual(self.host.current(), "shelf")
                shelf.drop.assert_called_with(self.host, paths)

    def test_register_and_revoke_ole_target_on_hidden_hwnd(self):
        with patch.object(island_host.native, "_CompositionDevice", side_effect=OSError("test skips compositor")):
            host = island_host.IslandHost(self.desktop)
        self.addCleanup(host.surface.close)
        self.addCleanup(host.close)
        self.assertFalse(host.surface.visible)
        target = host._drop_target
        self.assertIsNotNone(target)
        self.assertGreaterEqual(target.refs, 2)
        host.close()
        self.assertEqual(target.refs, 1)

    def test_style_hook_is_used_by_placement_and_settings_reload(self):
        desktop = IslandMixin()
        desktop.island_controller = self.host
        desktop.island = self.surface
        desktop.dock = SimpleNamespace(visible=False)
        desktop.area, desktop.scale = (0, 0, 1920, 1080), 1.5
        desktop.cfg = self.desktop.cfg
        desktop.cfg.update(notch=True, island_edge="bottom", island_align="center")
        desktop.place = Mock()
        self.host.desktop = desktop
        self.assertEqual(self.host.style(), "pill")
        with patch.object(self.host, "style_geometry", wraps=self.host.style_geometry) as geometry:
            self.host.set_style("notch")
            geometry.assert_called_once_with(200, 60, "bottom", 12)
        self.assertEqual(self.host.style(), "notch")
        desktop.place.assert_called_once_with(self.surface, True, 200, 60, "top", "center", 0)
        desktop.cfg["island_style"] = "notch"
        desktop.place_island()
        desktop.cfg["island_style"] = "pill"
        desktop.place_island()
        self.assertEqual(self.host.style(), "pill")

    def test_v09_normalizes_and_round_trips_both_settings(self):
        self.assertEqual(normalize({})["island_style"], "pill")
        self.assertEqual(normalize({})["dock_stacks"], [])
        self.assertEqual(normalize({"island_style": ["notch"]})["island_style"], "pill")
        self.assertEqual(normalize({"dock_stacks": {}})["dock_stacks"], [])
        stack = {"id": "work", "name": "Work", "members": [r"C:\Apps\editor.exe"], "position": 2}
        raw = {"island_style": "notch", "dock_stacks": [None, {"id": "broken"},
               {**stack, "members": [*stack["members"], "", 7]}]}
        with TemporaryDirectory() as directory:
            profile = Path(directory) / "test-settings.json"
            save(raw, profile)
            values = load(profile)
        self.assertEqual(values["island_style"], "notch")
        self.assertEqual(values["dock_stacks"], [stack])
