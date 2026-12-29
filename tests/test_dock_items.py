"""Dock contract checks using the native painter without showing a window."""

from copy import deepcopy
from datetime import datetime
from pathlib import Path
from queue import SimpleQueue
import sys
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import ImageChops
from test_theme_surfaces import rgb_pixels

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

if sys.platform == "win32":
    from desktop_dock import DockMixin
    import dock_items as model
    from test_theme_surfaces import SurfaceFrame
    import theme
    from v08 import Desktop
    import v08_dock as dock
    import v08_native as native


def fixture(position="bottom", shortcuts=(), search=True):
    desktop = DockMixin()
    desktop.cfg = dict(builtins=True, dock_position=position, shortcuts=list(shortcuts),
                       animation_speed=0, magnification=True, clock_format="24")
    desktop.area, desktop.scale, desktop.dock_page = (0, 0, 1600, 900), 1, 0
    desktop.search_panel = object() if search else None
    desktop.contrast = False
    desktop.background = Mock()
    desktop.app_windows = lambda path: [object()] if path and path.endswith("explorer.exe") else []
    desktop.native_actions = SimpleQueue()
    desktop.defer = Desktop.defer.__get__(desktop)
    desktop.running = True
    desktop.surface_event = Mock()
    controller = desktop.dock_controller = dock.Dock.__new__(dock.Dock)
    controller.desktop = desktop
    controller.root = Mock()
    controller.builtins = {"files": r"C:\Windows\explorer.exe"}
    controller.request_icon = Mock(return_value=None)
    controller.transforms = {}
    controller.hovered = controller.pressed = controller.animation = controller.drag = None
    controller.dragging = False
    controller.surface = SimpleNamespace(visible=True, position=(200, 100, 0, 0), scale=1,
                                         redraw=Mock(), hits=[], pressed=None, hover=None)
    controller.surface.event = controller.event
    return desktop, controller


def render(controller, scale, backdrop):
    native.gdiplus_ready()
    items = controller.desktop.build_dock_items()
    size = controller.geometry(items)[0]
    frame = SurfaceFrame(scale, size, "dock", backdrop, dock.TOKENS["radius"]["dock"])
    try:
        instant = datetime(2026, 12, 4, 15, 42)
        with patch.object(dock, "datetime") as clock:
            clock.now.return_value = instant
            controller.paint(controller.surface, frame.canvas)
        controller.surface.hits = frame.canvas.hits
        return frame.image()
    finally:
        frame.close()


def drain(desktop):
    while not desktop.native_actions.empty():
        callback, args = desktop.native_actions.get_nowait()
        callback(*args)


def badge_samples(items, _desktop):
    items[0].badge = 3
    items[1].badge = 105
    items[2].badge = 0
    items[0].running = True
    items[1].running = False


@unittest.skipUnless(sys.platform == "win32", "GlassDesk dock uses Win32")
class DockItemTests(unittest.TestCase):
    def setUp(self):
        for name, value in (("_decorators", []), ("_drop_hooks", []), ("_kinds", {}), ("_dock", None)):
            self.enterContext(patch.object(model, name, value))

    def test_dock_looks_preserve_hit_geometry_and_show_distinct_pixels(self):
        for edge in ("bottom", "left", "top", "right"):
            desktop, dock = fixture(position=edge)
            frames = []
            for look in ("Classic", "Studio", "Focus"):
                desktop.cfg["dock_look"] = look
                frames.append(render(dock, 1.5, 32).tobytes())
                bounds = [hit[:4] for hit in dock.surface.hits]
                if look == "Classic":
                    original = bounds
                self.assertEqual(bounds, original)
            self.assertEqual(len(set(frames)), 3)

    def test_studio_prefetches_stack_icons_at_the_painted_pixel_size(self):
        import dock_stacks
        desktop, dock = fixture()
        desktop.cfg.update(dock_look="Studio", dock_icon=39, dock_stacks=[
            dict(id="group", name="Group", position=0, members=["a.exe", "b.exe"])])
        dock.icons = {}
        dock_stacks.register()
        for scale in (1, 1.25, 1.5, 2):
            dock.request_icon.reset_mock()
            dock.update_icons(desktop.dock_items(), scale)
            stack = next(item for item in desktop.build_dock_items() if item.kind == "stack")
            requests = list(dock.request_icon.call_args_list)
            dock.request_icon.reset_mock()
            canvas = SimpleNamespace(px=lambda x: round(x * scale), scale=scale, icon=Mock())
            dock_stacks.paint_stack(canvas, stack, (8, 8, 39, 40), {"scale": 1, "lift": 0})
            self.assertEqual(len(dock.request_icon.call_args_list), 2)
            for call in dock.request_icon.call_args_list:
                self.assertIn(call, requests)

    def test_builtins_pins_controls_and_page_wrap(self):
        pins = [dict(name=f"Pin {i}", path=rf"C:\Apps\Pin{i}.exe") for i in range(5)]
        desktop, _ = fixture(shortcuts=pins[:2])
        items = model.build_items(desktop)
        self.assertEqual([item.id for item in items], [
            "builtin:browser", "builtin:files", "builtin:terminal",
            r"pin:c:\apps\pin0.exe", r"pin:c:\apps\pin1.exe", "control:search", "control:settings",
        ])
        self.assertEqual([item.label for item in items],
                         ["Browser", "Files", "Terminal", "Pin 0", "Pin 1", "Search", "Settings"])
        self.assertEqual(items[3].icon_path, pins[0]["path"])

        desktop.cfg.update(shortcuts=pins, dock_position="left")
        desktop.area, desktop.scale = (0, 0, 900, 580), 2  # Five total slots, two apps per page.
        expected = [["Browser", "Files"], ["Terminal", "Pin 0"], ["Pin 1", "Pin 2"], ["Pin 3", "Pin 4"]]
        for page in range(5):
            items = model.build_items(desktop)
            self.assertEqual([item.label for item in items[:-3]], expected[page % 4])
            self.assertEqual([item.id for item in items[-3:]], ["page:next", "control:search", "control:settings"])
            self.assertEqual(items[-3].action, ("dock_page", page % 4 + 1))
            desktop.dock_page += 1

    def test_stack_model_uses_position_member_order_and_pin_labels(self):
        desktop, _ = fixture(shortcuts=[
            {"name": "First", "path": r"C:\Apps\First.exe"},
            {"name": "Named pin", "path": r"C:\Apps\Second.exe"},
            {"name": "Third", "path": r"C:\Apps\Third.exe"},
        ], search=False)
        desktop.cfg["dock_stacks"] = [dict(id="abc", name="Work", position=1,
                                          members=[r"C:\Apps\Standalone.exe", r"c:\apps\SECOND.EXE"])]
        items = model.build_items(desktop)
        self.assertEqual([item.label for item in items],
                         ["Browser", "Files", "Terminal", "First", "Work", "Third", "Settings"])
        stack = items[4]
        self.assertEqual((stack.kind, stack.id, stack.action), ("stack", "stack:abc", ("stack", "abc")))
        self.assertEqual([item.label for item in stack.children], ["Standalone", "Named pin"])
        self.assertEqual(stack.children[1].icon_path, r"C:\Apps\Second.exe")

    def test_unchanged_items_keep_stack_children_and_icon_handles(self):
        import dock_stacks

        path = r"C:\Apps\Code.exe"
        desktop, controller = fixture(shortcuts=[dict(name="Code", path=path)])
        desktop.cfg["dock_stacks"] = [dict(id="dev", name="Dev", position=0, members=[path.lower()])]
        controller.icons, controller.icon_jobs = {}, set()
        controller.request_icon = dock.Dock.request_icon.__get__(controller)
        controller.worker = Mock()
        with (patch.object(model, "_apps", wraps=model._apps) as rebuild,
              patch.object(dock.shell, "destroy_icon") as destroy):
            def refresh():
                controller.update_icons(desktop.dock_items(), desktop.scale)
                return next(item for item in desktop.build_dock_items() if item.kind == "stack")

            initial = refresh()
            child = initial.children[0]
            pixels = 18
            key = (("custom", child.icon_path), controller.icon_scale, pixels if dock.SIZE_AWARE_ICONS else None)
            controller.icons[key] = 208
            desktop.cfg = deepcopy(desktop.cfg)
            desktop.area = (0, 0, 1600, 860)
            desktop.app_windows = lambda target: (1,) if target == path else ()
            for _ in range(2):
                current = refresh()
                self.assertIs(current, initial)
                self.assertIs(current.children[0], child)
                self.assertTrue(child.running)
                self.assertEqual(dock_stacks._request_icon(controller, child.icon_path, pixels), 208)
            self.assertEqual(rebuild.call_count, 1)
            destroy.assert_not_called()

            desktop.cfg["dock_stacks"][0]["members"].append(r"C:\Apps\Tools.exe")
            updated = refresh()
            self.assertEqual([c.label for c in updated.children], ["Code", "Tools"])
            self.assertEqual(rebuild.call_count, 2)
            self.assertEqual(controller.icons[key], 208)

    def test_decorator_badges_and_running_dots_are_painted(self):
        # Keep both frames and their expected colors independent of system and wallpaper updates.
        self.enterContext(patch.multiple(theme, _appearance="Dark", _accent_override=None,
                                         _tint_override=None))
        desktop, controller = fixture()
        self.assertTrue(native.gdiplus_ready())
        baseline = render(controller, 1, 32)
        model.register_decorator(badge_samples)
        items = model.build_items(desktop)
        self.assertEqual([item.running for item in items[:3]], [True, False, False])
        with patch.object(dock, "paint_text", wraps=dock.paint_text) as text:
            after = render(controller, 1, 32)
        self.assertEqual([call.args[2] for call in text.call_args_list if call.kwargs.get("weight") == 700],
                         ["3", "99+"])
        color = theme.color("warning", "light")[:3]
        accent = theme.color("accent")[:3]
        _, (first, second, third, *_), _ = controller.geometry(items)
        for x, y, w, h in (first, second):
            red_circle = after.crop((x + w - 18, y - 2, x + w + 2, y + 18))
            pixels = set(rgb_pixels(red_circle))
            self.assertIn(color, pixels)
            self.assertTrue(any(min(pixel) >= 230 for pixel in pixels))
        x, y, w, h = first
        self.assertIn(accent, rgb_pixels(after.crop((x, y + h, x + w, y + h + 4))))
        x, y, w, h = second
        self.assertNotIn(accent, rgb_pixels(after.crop((x, y + h, x + w, y + h + 4))))
        x, y, w, h = third
        self.assertIsNone(ImageChops.difference(baseline, after).crop((x, y - 2, x + w + 2, y + h)).getbbox())

    def test_kind_paint_click_and_context_use_the_registered_callbacks(self):
        desktop, controller = fixture(search=False)
        desktop.cfg["dock_stacks"] = [dict(id="abc", name="Work", position=0, members=[])]
        desktop.scale = controller.surface.scale = 1.5
        controller.dismiss_previews = Mock()
        controller.popup = Mock()
        rename = Mock()
        paint, activate, context = Mock(), Mock(), Mock(return_value=[("Rename", rename)])
        model.register_kind("stack", paint=paint, activate=activate, context=context)
        render(controller, 1.5, 32)
        _, item, bounds, state = paint.call_args.args
        self.assertEqual(item.id, "stack:abc")
        self.assertEqual(state["scale"], 1)
        hit = controller.surface.hits[3]
        native.deliver_pointer(controller.surface, "down", hit, hit[0], hit[1])
        native.deliver_pointer(controller.surface, "up", hit, hit[0], hit[1])
        native.deliver_pointer(controller.surface, "context", hit, hit[0], hit[1])
        with patch.object(dock.tk, "Menu") as menu:
            drain(desktop)
            menu.return_value.add_command.assert_any_call(label="Rename", command=rename)
        x, y, w, h = bounds
        activate.assert_called_once_with(controller, item, (
            200 + round(x * 1.5), 100 + round(y * 1.5),
            200 + round((x + w) * 1.5), 100 + round((y + h) * 1.5)))
        context.assert_called_once_with(controller, item)

    def test_drop_zones_short_circuit_and_default_reorder(self):
        for edge in ("left", "bottom"):
            with self.subTest(edge=edge), patch.object(model, "_drop_hooks", []):
                desktop, controller = fixture(edge, shortcuts=[
                    dict(name="One", path="one.exe"), dict(name="Two", path="two.exe")])
                desktop.change = Mock(side_effect=desktop.cfg.__setitem__)
                desktop.launch = Mock()
                hook = Mock(side_effect=lambda _dock, _source, _target, zone: zone == "onto")
                observer = Mock(return_value=False)
                model.register_drop_hook(hook)
                model.register_drop_hook(observer)
                render(controller, 1, 32)
                source, target = controller.surface.hits[3:5]
                axis = int(edge == "left")
                for offset, zone in ((0, "before"), (10, "onto"), (30, "after"), (50, "after")):
                    point = list(target[:2])
                    point[axis] += offset
                    if offset == 50:
                        point = [999, 999]
                    native.deliver_pointer(controller.surface, "down", source, *source[:2])
                    native.deliver_pointer(controller.surface, "move", None, *point)
                    native.deliver_pointer(controller.surface, "up", None if offset == 50 else target, *point)
                    hook.reset_mock()
                    observer.reset_mock()
                    desktop.change.reset_mock()
                    drain(desktop)
                    hook.assert_called_once()
                    self.assertEqual(hook.call_args.args[1].id, "pin:one.exe")
                    self.assertEqual(hook.call_args.args[2].id if offset != 50 else hook.call_args.args[2],
                                     "pin:two.exe" if offset != 50 else None)
                    self.assertEqual(hook.call_args.args[3], zone)
                    self.assertEqual(observer.call_count, int(zone != "onto"))
                    self.assertEqual(desktop.change.call_count, int(offset in (0, 30)))
                    expected = ["Two", "One"] if offset < 30 else ["One", "Two"]
                    self.assertEqual([pin["name"] for pin in desktop.cfg["shortcuts"]], expected)
                desktop.launch.assert_not_called()

    def test_items_changed_enqueues_from_worker_and_ignores_closed_dock(self):
        desktop, controller = fixture()
        desktop.place_dock = Mock()
        desktop.prepared_layout = object()
        model._attach(controller)
        worker = Thread(target=model.items_changed)
        worker.start()
        worker.join()
        desktop.place_dock.assert_not_called()
        controller.surface.redraw.assert_not_called()
        self.assertEqual(desktop.native_actions.qsize(), 1)
        drain(desktop)
        self.assertIsNone(desktop.prepared_layout)
        desktop.place_dock.assert_called_once()
        controller.surface.redraw.assert_called_once()
        model._detach(controller)
        model.items_changed()
        self.assertTrue(desktop.native_actions.empty())


def write_evidence():
    output = ROOT / "docs" / "evidence" / "A3"
    output.mkdir(parents=True, exist_ok=True)
    model.register_decorator(badge_samples)
    for mode, backdrop in (("Light", 224), ("Dark", 32)):
        with patch.object(theme, "_appearance", mode):
            _, controller = fixture()
            for scale in (1, 1.5, 2):
                image = render(controller, scale, backdrop)
                image.save(output / f"dock-badges-{mode.lower()}-{scale:g}x.png")


if __name__ == "__main__":
    if sys.argv[1:] == ["--write-evidence"]:
        write_evidence()
    else:
        unittest.main()
