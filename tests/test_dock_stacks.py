"""Exercise D1 using a temporary profile and render its native painters off-screen."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

if sys.platform == "win32":
    import dock_items
    import dock_stacks as stacks
    from settings_qt.store import SettingsStore
    import v09_settings


@unittest.skipUnless(sys.platform == "win32", "GlassDesk dock uses Win32")
class DockStackTests(unittest.TestCase):
    def setUp(self):
        self.paths = [rf"C:\Apps\{name}.exe" for name in ("Code", "Browser", "Notes", "Files", "Paint")]
        self.profile = Path(self.enterContext(TemporaryDirectory())) / "settings.json"
        self.cfg = v09_settings.normalize({})
        self.cfg["shortcuts"] = [dict(name=Path(path).stem, path=path) for path in self.paths]
        v09_settings.save(self.cfg, self.profile)
        self.enterContext(patch("settings_qt.store.broadcast_settings_changed"))

    def test_registered_drop_creates_stack_at_target_and_persists(self):
        desktop = SimpleNamespace(cfg=self.cfg, path=self.profile, defer=Mock())
        desktop.apply_settings = lambda values: setattr(desktop, "cfg", values)
        dock = SimpleNamespace(desktop=desktop, refresh_items=Mock())
        self.enterContext(patch.object(dock_items, "_dock", lambda: dock))
        source, _, target, *_ = stacks.layout(self.cfg)
        self.assertTrue(dock_items._handle_drop(dock, source, target, "onto"))
        result = v09_settings.load(self.profile)
        self.assertEqual(desktop.cfg, result)
        self.assertEqual([item.label for item in stacks.layout(result)], ["Browser", "New stack", "Files", "Paint"])
        folder = next(item for item in stacks.layout(result) if item.kind == "stack")
        self.assertEqual([item.icon_path for item in folder.children], [self.paths[2], self.paths[0]])
        self.assertTrue(dock_items._kind(folder).activate)
        self.assertTrue(dock_items._handle_drop(dock, folder, stacks.layout(result)[-1], "after"))
        self.assertEqual(stacks.layout(v09_settings.load(self.profile))[-1].id, folder.id)
        self.assertEqual(desktop.defer.call_count, 2)
        desktop.defer.assert_called_with(dock.refresh_items)

    def test_settings_manager_edits_and_restores_members(self):
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
               "QT_QPA_FONTDIR": str(Path(os.environ["WINDIR"]) / "Fonts")}
        result = subprocess.run([sys.executable, __file__, "--exercise", str(self.profile)],
                                capture_output=True, text=True, timeout=15, env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")

    def test_mutations_retain_other_stack_positions_and_standalone_order(self):
        code, browser, notes, files, paint = self.paths
        one = stacks.create(self.cfg, "One", [browser, files])
        two = stacks.create(self.cfg, "Two", [paint])
        stacks.add_member(self.cfg, two, code)
        self.assertEqual([item.label for item in stacks.layout(self.cfg)], ["One", "Notes", "Two"])
        stacks.remove_member(self.cfg, one, files)
        self.assertEqual([item.label for item in stacks.layout(self.cfg)], ["One", "Files", "Notes", "Two"])
        stacks.forget_pins(self.cfg, [notes])
        self.assertEqual([item.label for item in stacks.layout(self.cfg)], ["One", "Files", "Two"])

    def test_motion_endpoints_at_default_speed_and_speed_scaling(self):
        fan = stacks.StackFan.__new__(stacks.StackFan)
        fan.desktop = SimpleNamespace(cfg={})
        fan.timer, fan.tick = None, Mock()
        for speed, expected in [(0, 0), (100, 150), (150, 100), (200, 75)]:
            with self.subTest(speed=speed):
                fan.desktop.cfg["animation_speed"] = speed
                duration = expected / 1000
                for start, end in ((0, 1), (1, 0)):
                    fan.progress = start
                    with patch.object(stacks, "monotonic", return_value=2):
                        fan.animate_to(end)
                    animation = fan.motion
                    self.assertEqual(animation.duration, duration)
                    self.assertEqual(animation.sample(2 + duration), (end, True))
                    if duration:
                        self.assertEqual(animation.sample(2), (start, False))
                        middle, done = animation.sample(2 + duration / 2)
                        self.assertFalse(done)
                        self.assertGreater(middle if end else 1 - middle, .5)

    def test_fan_shows_in_start_turn_and_reaches_both_endpoints_offscreen(self):
        cfg = dict(dock=True, dock_position="bottom", animation_speed=100)
        desktop = SimpleNamespace(running=True, summoned=True, cfg=cfg, area=(0, 0, 500, 600),
                                  island_controller=SimpleNamespace(fullscreen=False),
                                  surfaces=[], native_actions=[])
        dock_surface = SimpleNamespace(scale=1, position=(100, 550, 200, 40), appearance=(None,) * 7)
        root = Mock()
        dock = SimpleNamespace(desktop=desktop, surface=dock_surface, root=root)
        item = SimpleNamespace(children=[])
        tile = Mock(visible=False, target=True, title="GlassDesk Stack · Empty stack")
        now_ms = 0
        events = []

        def prepare(*_args):
            nonlocal now_ms
            now_ms += 40
            events.append(("prepared", now_ms))

        def place(*_args):
            if not tile.visible:
                events.append(("shown", now_ms))
                tile.visible = True

        def hide():
            events.append(("hidden", now_ms))
            tile.visible = False

        def run_next_frame():
            nonlocal now_ms
            delay, callback = root.after.call_args.args
            now_ms += delay
            callback()

        tile.prepare.side_effect = prepare
        tile.place.side_effect = place
        tile.hide.side_effect = hide
        with (patch("v08_native.bind", return_value=lambda _key: 0),
              patch("v08_native.Surface", return_value=tile) as create,
              patch.object(stacks, "monotonic", side_effect=lambda: now_ms / 1000)):
            stacks.open_fan(dock, item, (120, 550, 160, 590))
            fan = dock.stack_fan
            opened_at = now_ms
            self.assertEqual(events, [("prepared", 40), ("shown", 40)])
            self.assertEqual(fan.motion.started, opened_at / 1000)
            self.assertEqual(tile.root_visual.opacity, 0)
            root.after.assert_called_once_with(16, fan.tick)
            run_next_frame()
            self.assertGreater(tile.root_visual.opacity, 0)
            while now_ms - opened_at < 150:
                run_next_frame()
            # The deadline is scheduled in whole milliseconds, rounded up.
            self.assertIn(now_ms - opened_at, (150, 151))
            self.assertEqual(tile.root_visual.opacity, 1)

            closed_at = now_ms
            fan.close()
            self.assertEqual(fan.motion.started, closed_at / 1000)
            while now_ms - closed_at < 150:
                run_next_frame()
            self.assertEqual(events[-1], ("hidden", now_ms))
            self.assertIn(now_ms - closed_at, (150, 151))
            self.assertIsNone(dock.stack_fan)
            self.assertIn(tile, desktop.surfaces)
            tile.close.assert_not_called()

            stacks.open_fan(dock, item, (120, 550, 160, 590))
            self.assertIs(dock.stack_fan.tiles[0][0], tile)
            self.assertEqual(dock.idle_stack_tiles, [])
            create.assert_called_once()

            desktop.summoned = False
            dock.stack_fan.tick()
            self.assertEqual(dock.idle_stack_tiles, [tile])
            self.assertFalse(tile.visible)
            tile.close.assert_not_called()

    def test_arc_keeps_seven_separate_hits_inside_every_dock_edge_at_two_x(self):
        area = (-1600, -200, 400, 1000)
        docks = {"bottom": (-900, 900, 600, 88), "top": (-900, -188, 600, 88),
                 "left": (-1588, 210, 88, 600), "right": (300, 210, 88, 600)}
        for edge, rect in docks.items():
            with self.subTest(edge=edge):
                x, y, w, h = rect
                ax, ay = x + w // 2, y + h // 2
                _, ends, size = stacks.fan_geometry(area, (ax - 40, ay - 40, ax + 40, ay + 40), rect, edge, 2, 7)
                self.assertEqual(len(ends), 7)
                width, height = (value * 2 for value in size)
                for left, top in ends:
                    self.assertLessEqual(area[0], left)
                    self.assertLessEqual(left + width, area[2])
                    self.assertLessEqual(area[1], top)
                    self.assertLessEqual(top + height, area[3])
                self.assertGreater(len({left for left, _ in ends}), 2)
                for i, (x, y) in enumerate(ends):
                    for xx, yy in ends[i + 1:]:
                        self.assertTrue(abs(x - xx) >= width or abs(y - yy) >= height)

    def test_arc_v_and_grid_have_distinct_symmetric_geometry(self):
        args = ((0, 0, 1600, 900), (780, 830, 820, 870), (400, 822, 800, 56), "bottom", 1, 7)
        arc, vee, grid = [stacks.fan_geometry(*args, layout=k)[1] for k in ("arc", "v", "grid")]
        self.assertLess(arc[3][1], arc[0][1])
        self.assertGreater(vee[3][1], vee[0][1])
        self.assertEqual(arc[0][1], arc[-1][1])
        self.assertEqual(len(set(y for x, y in grid)), 3)
        self.assertEqual(len({x for x, y in grid}), 3)

    def test_arc_has_equal_angles_and_grows_with_member_count(self):
        from math import atan2, hypot, pi

        args = ((0, 0, 1600, 900), (780, 830, 820, 870), (400, 822, 800, 56), "bottom", 1)
        previous = 0
        for count in (3, 5, 7):
            _, ends, (width, height) = stacks.fan_geometry(*args, count, icon_size=48)
            baseline = ends[0][1]
            offsets = [(x + width / 2 - 800, baseline - y) for x, y in ends]
            radius = hypot(*offsets[0])
            self.assertGreater(radius, previous)
            previous = radius
            for index, (x, y) in enumerate(offsets):
                self.assertAlmostEqual(hypot(x, y), radius, delta=1)
                self.assertAlmostEqual(atan2(y, -x), pi * index / (count - 1), delta=.015)
            self.assertLess(width, 80)

    def test_fan_launch_dispatches_member_and_closes(self):
        target = stacks.layout(self.cfg)[0]
        fan = stacks.StackFan.__new__(stacks.StackFan)
        fan.close, fan.dock = Mock(), Mock()
        fan.launch(target)
        fan.close.assert_called_once_with()
        fan.dock.activate.assert_called_once_with(target.action, target.icon_path)

    def test_outside_button_and_escape_close_the_fan(self):
        cfg = dict(dock=True, dock_position="bottom", animation_speed=100)
        desktop = SimpleNamespace(running=True, summoned=True, cfg=cfg, area=(0, 0, 500, 600),
                                  island_controller=SimpleNamespace(fullscreen=False))
        surface = SimpleNamespace(visible=True, scale=1, position=(100, 550, 200, 40))
        dock = SimpleNamespace(desktop=desktop, surface=surface, root=Mock())
        for point, down, escape in [((450, 20), {1}, 0), ((140, 560), set(), 0x8000)]:
            with self.subTest(point=point, escape=escape):
                with patch("v08_native.bind", return_value=Mock(return_value=0)):
                    fan = stacks.StackFan(dock, None, (120, 550, 160, 590))
                fan.motion = stacks.FanMotion(1, 1, 0, 0)
                fan.progress = 1
                fan.tiles = [(SimpleNamespace(visible=True, position=(120, 500, 168, 48)), None)]
                fan.buttons = Mock(return_value=escape)
                fan._buttons_down = Mock(return_value=down)
                fan.close = Mock()
                fan.origin, fan.ends = (120, 550), [(120, 500)]
                with patch("v08_native.cursor", return_value=(145, 520)), patch.object(fan, "_buttons_down", return_value={1}):
                    fan.buttons.return_value = 0
                    fan.tick()
                    fan.close.assert_not_called()
                fan.down = set()
                fan.buttons.return_value = escape
                with patch("v08_native.cursor", return_value=point):
                    fan.tick()
                fan.close.assert_called_once_with()


def exercise_manager(profile):
    from PySide6.QtCore import QObject, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    from settings_qt.__main__ import create_window

    test = unittest.TestCase()
    qInstallMessageHandler(lambda _kind, _context, message: print(message, file=sys.stderr))
    app = QGuiApplication([])
    with patch("settings_qt.store.broadcast_settings_changed"):
        engine, window = create_window(app, profile, safe=True)
        manager = engine.rootContext().contextProperty("preferences")
        paths = [pin["path"] for pin in manager.store.values["shortcuts"]]
        code, browser, notes, files, paint = paths
        window.show()
        window.openPins(False)
        QTest.qWait(100)
        window.findChild(QObject, "createDockStack").clicked.emit()
        editor = window.findChild(QObject, "dockStackEditor")
        test.assertTrue(editor.property("visible"))
        field = window.findChild(QObject, "dockStackName")
        field.setProperty("text", " Projects ")
        editor.setProperty("selectedPaths", [code, browser])
        window.findChild(QObject, "saveDockStack").clicked.emit()
        stack_id = editor.property("stackId")
        test.assertTrue(stack_id)
        test.assertEqual(manager.dockLayout[0]["name"], "Projects")
        field.setProperty("text", "Daily")
        window.findChild(QObject, "saveDockStack").clicked.emit()
        test.assertFalse(manager.renameStack(stack_id, "  "))
        manager.setStackMember(stack_id, paint, True)
        manager.moveStackMember(stack_id, paint, -1)
        manager.setStackMember(stack_id, code, False)
        manager.moveDockItem(f"stack:{stack_id}", 1)
        QTest.qWait(100)
        persisted = SettingsStore(profile).values
        test.assertEqual(persisted["dock_stacks"], [dict(id=stack_id, name="Daily", members=[paint, browser], position=1)])
        test.assertEqual([item.icon_path for item in stacks.layout(persisted)], [code, None, notes, files])
        test.assertTrue(manager.deleteStack(stack_id))
        test.assertEqual(SettingsStore(profile).values["dock_stacks"], [])
        test.assertEqual([item.icon_path for item in stacks.layout(manager.store.values)],
                         [code, paint, browser, notes, files])
        window.close()
        del manager, window, engine
    qInstallMessageHandler(None)


def render_evidence():
    from PIL import Image, ImageChops, ImageColor
    from test_theme_surfaces import SurfaceFrame
    import theme
    import v08_dock as dock
    import v08_native as native
    import v08_shell as shell

    windows = Path(os.environ["WINDIR"])
    apps = [("File Explorer", "explorer.exe"), ("Notepad", "System32/notepad.exe"),
            ("Console", "System32/mmc.exe"), ("Calculator", "System32/calc.exe"),
            ("Command Prompt", "System32/cmd.exe"), ("Registry Editor", "regedit.exe"),
            ("Task Manager", "System32/Taskmgr.exe")]
    members = [dock_items.DockItem(stacks.pin_id(str(windows / path)), "pin", name,
                                  ("custom", str(windows / path)), icon_path=str(windows / path))
               for name, path in apps]
    target = ROOT / "docs" / "evidence" / "D1"
    target.mkdir(parents=True, exist_ok=True)
    native.gdiplus_ready()
    desktop = SimpleNamespace(contrast=False)
    for mode, backdrop in [("Light", 228), ("Dark", 31)]:
        with patch.object(theme, "_appearance", mode):
            for scale in (1, 1.5, 2):
                cache = {}

                def icon(path, px):
                    if (path, px) not in cache:
                        cache[path, px] = dock.get_icon(path, px)
                    return cache[path, px]

                try:
                    for count in (3, 7):
                        width, height = 386, 464 if count == 7 else 248
                        area = (0, 0, round(width * scale), round(height * scale))
                        dock_rect = tuple(round(value * scale) for value in (22, height - 64, 180, 56))
                        anchor = tuple(round(value * scale) for value in (36, height - 57, 76, height - 17))
                        _, ends, size = stacks.fan_geometry(area, anchor, dock_rect, "bottom", scale, count)
                        self_color = ImageColor.getrgb(theme.glass_tint())
                        image = Image.new("RGB", area[2:])
                        for x in range(image.width):
                            shade = round(backdrop + (x / image.width - .5) * 24)
                            color = tuple(round(shade * .9 + channel * .1) for channel in self_color)
                            image.paste(color, (x, 0, x + 1, image.height))

                        def composite(x, y, width, height, radius, painter):
                            margin = native.shadow_margin(scale)
                            w, h = round(width * scale), round(height * scale)
                            frame_size = (w + 2 * margin, h + 2 * margin)
                            frame = SurfaceFrame(scale, tuple(value / scale for value in frame_size), "dock", backdrop, radius)
                            face = SurfaceFrame(scale, (width, height), "dock", backdrop, radius)
                            try:
                                # Composite transparent GDI+ layers over a synthetic wallpaper.
                                native.C.memset(frame.canvas.pixels, 0, len(frame.canvas.pixels))
                                native.C.memset(face.canvas.pixels, 0, len(face.canvas.pixels))
                                opacity = theme.tint_opacity("dock", backdrop / 255)
                                tint = dock.blend_ink((*self_color, opacity), "#" + bytes((backdrop,) * 3).hex())
                                native.software_skin(frame.canvas, margin, w, h, radius, tint, None, theme.mode())
                                painter(face.canvas)
                                left, top = x - margin, y - margin
                                frame.wallpaper = image.crop((left, top, left + frame_size[0], top + frame_size[1]))
                                image.paste(frame.image(), (left, top))
                                native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)(face.canvas.graphics, 1)
                                channels = Image.frombytes("RGBA", (w, h), bytes(face.canvas.pixels), "raw", "BGRA").split()
                                under = image.crop((x, y, x + w, y + h))
                                under = Image.composite(under, Image.new("RGB", (w, h)), ImageChops.invert(channels[3]))
                                image.paste(ImageChops.add(Image.merge("RGB", channels[:3]), under), (x, y))
                            finally:
                                face.close()
                                frame.close()

                        stack = SimpleNamespace(children=members[:count], stack_icon=icon)

                        def stack_icon(canvas):
                            stacks.paint_stack(canvas, stack, (14, 7, 40, 40), dict(scale=1, lift=0))

                        x, y = dock_rect[:2]
                        composite(x, y, 80, 56, dock.TOKENS["radius"]["dock"], stack_icon)
                        if count == 7:
                            icon_bounds = (x - round(8 * scale), y - round(7 * scale),
                                           x + round(88 * scale), y + round(63 * scale))
                            image.crop(icon_bounds).save(target / f"icon-{mode.lower()}-{scale:g}x.png", optimize=True)
                        for (x, y), app in reversed(list(zip(ends, members))):
                            handle = icon(app.icon_path, round(stacks.ICON_SIZE * scale))
                            composite(x, y, *size, dock.CONTROL_RADIUS,
                                      lambda canvas: stacks.paint_tile(desktop, canvas, app, app.label, handle))
                        image.save(target / f"fan-{count}-{mode.lower()}-{scale:g}x.png", optimize=True)
                finally:
                    for handle in cache.values():
                        if handle:
                            shell.destroy_icon(handle)


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        render_evidence()
    elif sys.argv[1:2] == ["--exercise"]:
        exercise_manager(Path(sys.argv[2]))
    else:
        unittest.main()
