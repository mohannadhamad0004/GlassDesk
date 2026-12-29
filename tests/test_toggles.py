"""Exercise quick controls without touching the Windows desktop or settings."""

import asyncio
from enum import Enum, auto
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    from island_host import IslandHost, Panel
    from island_panels import toggles
    import system_controls as controls
    from test_island_host import Clock


class RadioKind(Enum):
    WI_FI = auto()
    BLUETOOTH = auto()


class RadioState(Enum):
    UNKNOWN = auto()
    ON = auto()
    OFF = auto()
    DISABLED = auto()


class Access(Enum):
    ALLOWED = auto()
    DENIED = auto()


class FakeRadio:
    def __init__(self, kind, state):
        self.kind = kind
        self.state = state
        self.result = Access.ALLOWED
        self.writes = []

    async def set_state_async(self, state):
        self.writes.append(state)
        if self.result == Access.ALLOWED:
            self.state = state
        return self.result


@unittest.skipUnless(sys.platform == "win32", "Windows quick controls")
class SystemControlTests(unittest.TestCase):
    def setUp(self):
        self.radios = [FakeRadio(RadioKind.WI_FI, RadioState.ON),
                       FakeRadio(RadioKind.BLUETOOTH, RadioState.OFF)]

        async def enumerate_radios():
            return self.radios

        projection = SimpleNamespace(Radio=SimpleNamespace(get_radios_async=enumerate_radios),
                                     RadioKind=RadioKind, RadioState=RadioState, RadioAccessStatus=Access)
        self.enterContext(patch.dict(sys.modules, {"winrt.windows.devices.radios": projection}))
        backend = self.backend = controls.SystemControls()
        self.enterContext(patch.object(backend, "_run_radios", side_effect=lambda work, _: asyncio.run(work())))

    def test_radio_reads_and_writes_both_kinds_after_consent(self):
        async def consent():
            return Access.ALLOWED

        self.backend.access_request = consent()
        with patch.object(controls, "dark_mode", return_value=controls.ControlState(True, False)):
            states = self.backend.read()
        self.assertEqual(states["wifi"], controls.ControlState(True, False))
        self.assertEqual(states["bluetooth"], controls.ControlState(False, False))
        self.assertEqual(states["dark"], controls.ControlState(True, False))
        self.assertTrue(states["dnd"].opens_settings)
        self.assertTrue(states["night"].opens_settings)
        self.assertTrue(self.backend.set_enabled("wifi", False))
        self.assertTrue(self.backend.set_enabled("bluetooth", True))
        self.assertEqual([radio.state for radio in self.radios], [RadioState.OFF, RadioState.ON])

    def test_radio_denial_missing_device_and_hardware_disabled(self):
        async def denied():
            return Access.DENIED

        self.backend.access_request = denied()
        self.assertTrue(self.backend.read()["wifi"].opens_settings)
        self.assertFalse(self.backend.set_enabled("wifi", False))
        self.assertEqual(self.radios[0].writes, [])
        self.backend.allowed = True
        self.radios[0].result = Access.DENIED
        self.assertFalse(self.backend.set_enabled("wifi", False))
        self.radios[0].state = RadioState.DISABLED
        self.radios.pop()
        with patch.object(controls, "dark_mode", return_value=controls.ControlState()):
            states = self.backend.read()
        self.assertEqual(states["wifi"], controls.ControlState(False))
        self.assertEqual(states["bluetooth"], controls.ControlState())

    def test_dark_mode_read_write_broadcast_and_rollback(self):
        registry = controls.winreg
        names = "AppsUseLightTheme", "SystemUsesLightTheme"
        values = dict.fromkeys(names, 1)
        key = object()
        self.enterContext(patch.object(registry, "OpenKey")).return_value.__enter__.return_value = key
        self.enterContext(patch.object(registry, "QueryValueEx",
                                      side_effect=lambda _, name: (values[name], registry.REG_DWORD)))
        broadcast = self.enterContext(patch.object(controls, "_broadcast_theme"))

        def write(open_key, name, reserved, kind, value):
            self.assertIs(open_key, key)
            self.assertEqual(kind, registry.REG_DWORD)
            values[name] = value

        write_mock = self.enterContext(patch.object(registry, "SetValueEx", side_effect=write))
        self.assertEqual(controls.dark_mode(), controls.ControlState(False, False))
        self.assertTrue(self.backend.set_enabled("dark", True))
        self.assertEqual(list(values.values()), [0, 0])
        self.assertEqual(controls.dark_mode(), controls.ControlState(True, False))
        broadcast.assert_called_once_with()

        def reject_system(open_key, name, reserved, kind, value):
            if name == names[1]:
                raise PermissionError
            write(open_key, name, reserved, kind, value)

        write_mock.side_effect = reject_system
        self.assertFalse(self.backend.set_enabled("dark", False))
        self.assertEqual(list(values.values()), [0, 0])
        broadcast.assert_called_once_with()
        values[names[0]] = 1
        self.assertEqual(controls.dark_mode(), controls.ControlState(None, False))

    def test_windows_settings_destinations(self):
        launch = self.enterContext(patch.object(controls.os, "startfile"))
        for key in ("wifi", "bluetooth", "dnd", "dark", "night"):
            controls.open_settings(key)
        notifications = "notifications" if sys.getwindowsversion().build >= 22000 else "quiethours"
        self.assertEqual(launch.call_args_list, [call("ms-settings:" + page) for page in
                         ("network-wifi", "bluetooth", notifications, "colors", "nightlight")])


@unittest.skipUnless(sys.platform == "win32", "native island is Windows-only")
class TogglePanelTests(unittest.TestCase):
    def setUp(self):
        self.root = Clock()
        desktop = SimpleNamespace(root=self.root, cfg={"animation_speed": 0}, scale=1.0,
                                  contrast=False, place_island=Mock(), background=Mock())
        surface = SimpleNamespace(visible=True, hits=[], redraw=Mock(),
                                  motion=Mock(**{"hover.return_value": 0, "press.return_value": 0}))

        def make_surface(title, paint, event, **_):
            surface.event = event
            return surface

        import island_host

        with patch.object(island_host.native, "Surface", side_effect=make_surface):
            self.host = IslandHost(desktop)
        media = Mock(spec=Panel)
        media.id, media.size.return_value, media.event.return_value = "media", (200, 52), False
        self.host.register(media)
        self.addCleanup(self.host.close)
        self.worker = Mock()

        def submit(work, done):
            done(work())

        self.worker.submit.side_effect = submit
        self.enterContext(patch.object(toggles, "Worker", return_value=self.worker))
        self.unsubscribe = Mock()
        self.enterContext(patch.object(toggles.system_levels, "subscribe", return_value=self.unsubscribe))
        self.enterContext(patch.object(toggles.system_levels, "volume", return_value=(.4, False)))
        self.brightness = self.enterContext(patch.object(toggles.system_levels, "brightness", return_value=.6))
        self.backend = self.enterContext(patch.object(toggles, "SystemControls")).return_value
        self.backend.read.return_value = {
            "wifi": controls.ControlState(True, False), "bluetooth": controls.ControlState(False, False),
            "dnd": controls.ControlState(), "dark": controls.ControlState(True, False),
            "night": controls.ControlState(),
        }
        with patch.object(island_host, "iter_modules", return_value=[SimpleNamespace(name=toggles.__name__)]):
            self.host.discover_panels()
        self.panel = self.host._panels["toggles"]

    def show(self):
        self.host.show("toggles")

    def canvas(self):
        canvas = Mock()
        self.host.paint(self.host.surface, canvas)
        return canvas

    def test_playback_moves_slider_hit_area_with_its_track(self):
        from v08_media import Playback
        self.host.desktop.cfg["media_enabled"] = True
        panel = self.host.media_panel = Mock()
        panel.scrub_event.return_value = False
        panel.media.playback = Playback(session=True, playing=True, duration=120, position=30)
        self.show()
        canvas = self.canvas()
        panel.paint_player.assert_called_once_with(canvas, 16, toggles.MEDIA_Y, toggles.WIDTH - 32)
        volume = toggles.SLIDERS[0][3]
        self.assertFalse(self.panel.event(self.host, "down", 160, volume))
        self.assertTrue(self.panel.event(self.host, "down", 160, volume + toggles.MEDIA_HEIGHT))
        self.assertEqual(self.panel.drag[0], "volume")
        self.assertTrue(self.panel.event(self.host, "cancel", 160, volume + toggles.MEDIA_HEIGHT))
        panel.scrub_event.return_value = True
        self.assertTrue(self.panel.event(self.host, "down", 200, 120))
        self.assertIsNone(self.panel.drag)

    def test_right_click_preserves_notification_hit_and_opens_from_expand_control(self):
        surface = self.host.surface
        original_event = self.panel.previous_event
        notification = Mock()
        surface.hits = [(0, 0, 80, 52, None, notification, None), (80, 0, 110, 52, Mock(), None, "expand")]
        self.assertFalse(surface.event("context", surface, 40, 24))
        self.assertEqual(self.host.current(), "media")
        self.assertTrue(surface.event("context", surface, 92, 24))
        self.assertEqual(self.host.current(), "toggles")
        self.assertTrue(surface.event("context", surface, 92, 24))
        self.assertEqual(self.host.current(), "media")
        self.assertFalse(self.root.timers)
        self.host.close()
        self.assertEqual(surface.event, original_event)
        self.unsubscribe.assert_called_once_with()
        self.assertEqual(self.worker.close.call_count, 2)

    def test_settings_label_and_action_and_denied_direct_write(self):
        self.show()
        labels = [invocation.args[4] for invocation in self.canvas().text.call_args_list]
        self.assertEqual(labels.count("Opens Settings"), 2)
        self.assertEqual(labels.count("On"), 2)
        self.backend.set_enabled.return_value = False
        with patch.object(toggles, "open_settings") as launch:
            for key in ("wifi", "dnd", "night"):
                self.panel._activate(key)
                self.assertEqual(self.host.current(), "media")
                self.assertIn("Change it in Settings", self.host.desktop.status)
                self.show()
            self.assertEqual(launch.call_args_list, [call("wifi"), call("dnd"), call("night")])
        self.backend.set_enabled.assert_called_once_with("wifi", False)

    def test_external_radio_change_is_polled_in_less_than_two_seconds(self):
        self.show()
        self.backend.read.return_value["wifi"] = controls.ControlState(False, False)
        self.root.advance(501)
        self.assertGreaterEqual(self.backend.read.call_count, 2)
        self.assertFalse(self.panel.states["wifi"].enabled)

    def test_confirmed_change_updates_tile_while_next_poll_is_pending(self):
        self.show()
        self.backend.set_enabled.return_value = True
        self.worker.submit.side_effect = lambda work, done: done(work()) if work != self.backend.read else None
        self.panel._activate("wifi")
        self.assertEqual(self.panel.states["wifi"], controls.ControlState(False, False))
        self.assertNotIn("wifi", self.panel.pending)

    def test_sliders_commit_on_release_cancel_and_unsupported_brightness(self):
        volume = self.enterContext(patch.object(toggles.system_levels, "set_volume"))
        brightness = self.enterContext(patch.object(toggles.system_levels, "set_brightness"))
        self.show()
        pointer = self.host.surface.event
        shell = self.host.surface
        midpoint = (toggles.TRACK_X + toggles.TRACK_END) / 2
        volume_y, brightness_y = (row[3] for row in toggles.SLIDERS)
        self.assertTrue(pointer("down", shell, midpoint, volume_y))
        self.assertTrue(pointer("move", shell, toggles.TRACK_END + 100, volume_y))
        self.assertEqual(self.panel.drag, ("volume", 1.0))
        volume.assert_not_called()
        self.assertTrue(pointer("up", shell, toggles.TRACK_END + 100, volume_y))
        volume.assert_called_once_with(1.0)
        pointer("down", shell, midpoint, brightness_y)
        pointer("cancel", shell, 0, 0)
        pointer("up", shell, midpoint, brightness_y)
        brightness.assert_not_called()
        pointer("down", shell, midpoint, brightness_y)
        pointer("up", shell, midpoint, brightness_y)
        brightness.assert_called_once_with(.5)
        self.brightness.return_value = None
        self.host.hide("toggles")
        self.show()
        self.assertFalse(pointer("down", shell, midpoint, brightness_y))
        self.assertIn("Unavailable", [invocation.args[4] for invocation in self.canvas().text.call_args_list])
        brightness.assert_called_once_with(.5)
