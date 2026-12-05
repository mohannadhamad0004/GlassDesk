"""Render and measure v3 overlay content without showing any window."""

from collections import deque
from contextlib import contextmanager
from pathlib import Path
from queue import SimpleQueue
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

if sys.platform == "win32":
    from desktop_tray import TrayMixin
    from test_search import hidden_panel, print_edit
    import theme
    import v08_dock as dock
    import v08_island as island
    import v08_native as native
    from v09_search import CHROME_HEIGHT, ROW_STRIDE
    from v09_search_model import Result
else:
    TrayMixin = object


EVIDENCE = ROOT / "docs" / "evidence" / "A1c"
WRITE_EVIDENCE = False


def ratio(a, b):
    def luminance(rgb):
        srgb = [channel / 255 for channel in rgb]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in srgb]
        return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))

    low, high = sorted((luminance(a), luminance(b)))
    return (high + .05) / (low + .05)


def rgb_pixels(image):
    data = iter(image.tobytes())
    return zip(data, data, data)


class SurfaceFrame:
    """Composite the real content painters onto a software glass reference."""

    def __init__(self, scale, size, role, backdrop, radius):
        self.size = tuple(round(dip * scale) for dip in size)
        self.wallpaper = Image.new("RGB", self.size, (backdrop,) * 3)
        self.dc = native.make_dc(None)
        self.canvas = native.ContentCanvas(self.dc, scale, *self.size)
        opacity = theme.tint_opacity(role, backdrop / 255)
        tint = dock.blend_ink((*bytes.fromhex(theme.glass_tint()[1:]), opacity),
                             "#" + bytes((backdrop,) * 3).hex())
        native.software_skin(self.canvas, 0, *self.size, radius, tint, None, theme.mode())
        self.readings = {}
        self.preview = None

    def image(self):
        canvas = self.canvas
        native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)(canvas.graphics, 1)
        pixels = bytes(canvas.pixels)
        # GDI+ stores premultiplied BGRA. Composite using the same source-over order.
        channels = Image.frombytes("RGBA", self.size, pixels, "raw", "BGRA").split()
        ink = Image.merge("RGB", channels[:3])
        under = Image.composite(self.wallpaper, Image.new("RGB", self.size), ImageChops.invert(channels[3]))
        return ImageChops.add(ink, under)

    def measure(self, name, draw, *args, **kwargs):
        before = self.image()
        draw(*args, **kwargs)
        after = self.image()
        bounds = ImageChops.difference(before, after).getbbox()
        # Measure the strongest stroke pixel against its own local background.
        # Antialiased edge pixels have deliberately lower coverage.
        self.readings[name] = max((ratio(fg, bg) for fg, bg in set(zip(
            rgb_pixels(after.crop(bounds)), rgb_pixels(before.crop(bounds))))), default=1) if bounds else 1

    def icon(self, draw, glyph, x, y, size, color):
        self.measure(f"icon {glyph!r} ({x}, {y})", draw, glyph, x, y, size, color)

    def text(self, draw, canvas, bounds, value, style, role, **options):
        args = (canvas, bounds, value, style, role)
        if role == "text_primary":
            self.measure(value, draw, *args, **options)
        else:
            draw(*args, **options)

    def close(self):
        self.canvas.close()
        native.delete_dc(self.dc)


class Recovery(TrayMixin):
    contrast = False
    toggle = Mock()


@unittest.skipUnless(sys.platform == "win32", "Native GlassDesk painters are Windows-only")
class ThemeSurfacesTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(native.gdiplus_ready())
        self.enterContext(patch.object(theme, "_appearance", "Dark"))

    @contextmanager
    def frame(self, name, role, size, scale, backdrop, radius):
        frame = SurfaceFrame(scale, size, role, backdrop, radius)
        try:
            yield frame
            self.assertTrue(frame.readings)
            for item, value in frame.readings.items():
                self.assertGreaterEqual(value, 4.5, f"{item}: {value:.3f}:1")
            if WRITE_EVIDENCE:
                suffix = "black" if backdrop == 0 else "white"
                preview = frame.preview if frame.preview is not None else frame.image()
                preview.save(EVIDENCE / f"{name}-{theme.mode()}-{scale:g}x-{suffix}.png")
                print(f"{name} {theme.mode()} {scale:g}x {suffix}: {min(frame.readings.values()):.3f}:1")
        finally:
            frame.close()

    def render_island(self, scale, backdrop, expanded):
        surface = SimpleNamespace()
        player = island.Island.__new__(island.Island)
        player.desktop = SimpleNamespace(contrast=False, background=Mock(),
                                         cfg={"media_enabled": True, "clock_format": "24", "animation_speed": 0})
        playback = island.v08_media.Playback(session=True, playing=True, title="Blue Hour",
                                             artist="Juniper Vale", position=36, duration=90,
                                             previous=True, toggle=True, next=True)
        player.media = SimpleNamespace(playback=playback, art=native.Artwork(None))
        player.controls = {"expand": island.Transition(island.IDLE, (1, -2), 0)}
        player.samples = (47, 64, 32, 82, True, False)
        player.agents, player.notices = [], deque(["New device connected"])
        player.expanded = expanded
        player.meter = SimpleNamespace(pointer=True)
        player.levels = [.2, .5, .8] * 15
        size = island.EXPANDED if expanded else island.COMPACT
        name = "island-expanded" if expanded else "island-compact"
        with self.frame(name, "island", size, scale, backdrop, 18) as frame:
            canvas = frame.canvas
            icon, text = canvas.icon, player.text
            with (patch.object(canvas, "icon", side_effect=lambda *args: frame.icon(icon, *args)),
                  patch.object(player, "text", side_effect=lambda *a, **k: frame.text(text, *a, **k))):
                player.paint(surface, canvas)

    def render_dock(self, scale, backdrop):
        controller = dock.Dock.__new__(dock.Dock)
        cfg = {"dock_position": "bottom", "magnification": True, "animation_speed": 0, "clock_format": "24"}
        items = [(kind, (kind, None), None) for kind in ("browser", "files", "search", "dock_page", "setup")]
        controller.desktop = SimpleNamespace(cfg=cfg, contrast=False, background=Mock(), dock_items=lambda: items,
                                             app_windows=lambda path: [object()] if path else [])
        controller.builtins = {"browser": "browser.exe"}
        controller.transforms, controller.dragging = {}, False
        controller.hovered = ("search", None)
        controller.request_icon = Mock(return_value=None)
        surface = SimpleNamespace()
        size = controller.geometry(items)[0]
        controller.windows = [SimpleNamespace(title="Window preview")]
        controller.preview_card, controller.preview_title_y, controller.preview_title_height = 184, 100, 21

        def paint_text(canvas, bounds, value, style, color, **options):
            args = (canvas, bounds, value, style, color)
            if style == "caption":
                draw(*args, **options)
            else:
                frame.measure(value, draw, *args, **options)

        draw = dock.paint_text
        with patch.object(dock, "paint_text", side_effect=paint_text):
            with self.frame("dock", "dock", size, scale, backdrop, 22) as frame:
                icon = frame.canvas.icon
                with patch.object(frame.canvas, "icon", side_effect=lambda *args: frame.icon(icon, *args)):
                    controller.paint(surface, frame.canvas)
            with self.frame("dock-preview", "dock", (200, 129), scale, backdrop, 22) as frame:
                controller.paint_previews(surface, frame.canvas)

    def render_search(self, panel, scale, backdrop):
        edit_width = round((524 - 77) * scale)
        edit_height = round(27 * scale)
        panel.desktop.scale = scale
        panel.results = [Result("Sound settings", "ms-settings:sound", "Windows settings"),
                         Result("GlassDesk help", "https://example.com", "Web")]
        panel.selected = 0
        with patch.object(panel.surface, "place"):
            panel.position()
        set_text = native.bind(native.user, "SetWindowTextW", native.BOOL, native.P, native.W.LPCWSTR)
        set_text(panel.edit, "")
        prompt = print_edit(panel, edit_width, edit_height)
        set_text(panel.edit, "Windows")
        typed = print_edit(panel, edit_width, edit_height)
        with self.frame("search", "search", (524, CHROME_HEIGHT + 2 * ROW_STRIDE), scale, backdrop, 20) as frame:
            canvas = frame.canvas
            icon, text = canvas.icon, panel.text
            with (patch.object(canvas, "icon", side_effect=lambda *args: frame.icon(icon, *args)),
                  patch.object(panel, "text", side_effect=lambda *a, **k: frame.text(text, *a, **k))):
                panel.paint(panel.surface, canvas)
            for role, pixels in (("label", prompt), ("text_primary", typed)):
                edit = Image.frombytes("RGB", (edit_width, edit_height), pixels, "raw", "BGRX")
                foreground = bytes.fromhex(panel.edit_ink(role)[1:])
                background = bytes.fromhex(panel.field_background()[1:])
                colors = set(rgb_pixels(edit))
                self.assertIn(tuple(foreground), colors)
                self.assertIn(tuple(background), colors)
                frame.readings[f"EDIT {role}"] = ratio(foreground, background)
                if WRITE_EVIDENCE and role == "label":
                    frame.preview = frame.image()
                    frame.preview.paste(edit, (round(53 * scale), round(22 * scale)))

    def render_recovery(self, scale, backdrop):
        recovery = Recovery()
        surface = SimpleNamespace(motion=SimpleNamespace(hover=lambda key: .5, press=lambda key: 0))
        with self.frame("recovery", "recovery", (44, 22), scale, backdrop, 11) as frame:
            draw = frame.canvas.text
            with patch.object(frame.canvas, "text", side_effect=lambda *args: frame.measure("GD", draw, *args)):
                recovery.paint_recovery(surface, frame.canvas)

    def test_overlay_rasters_meet_contrast_in_both_modes_on_black_and_white(self):
        with hidden_panel() as panel:
            for mode in ("Light", "Dark"):
                theme._set_appearance(mode)
                for scale in (1, 1.5, 2):
                    for backdrop in (0, 255):
                        with self.subTest(mode=mode, scale=scale, backdrop=backdrop):
                            self.render_island(scale, backdrop, expanded=False)
                            self.render_island(scale, backdrop, expanded=True)
                            self.render_dock(scale, backdrop)
                            self.render_search(panel, scale, backdrop)
                            self.render_recovery(scale, backdrop)

    def test_open_menu_restyles_through_the_theme_ui_queue(self):
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        menu = tk.Menu(root, tearoff=False)
        submenu = tk.Menu(menu, tearoff=False)
        menu.add_cascade(label="Options", menu=submenu)
        controller = dock.Dock.__new__(dock.Dock)
        controller.desktop = SimpleNamespace(contrast=False, running=True)
        controller.open_menu = menu
        queue = SimpleQueue()
        with patch.object(theme, "_actions", queue), patch.object(theme, "_callbacks", []):
            theme.on_change(controller.refresh_menu_theme)
            for mode in ("Light", "Dark"):
                theme._set_appearance(mode)
                action, args = queue.get_nowait()
                action(*args)
                for current in (menu, submenu):
                    self.assertEqual(str(current.cget("background")), theme.glass_tint())
                    foreground = str(current.cget("foreground"))
                    expected, _ = dock.token_color(theme.color("text_primary"))
                    self.assertEqual(foreground, expected)
                    for key in ("background", "activebackground"):
                        self.assertGreaterEqual(ratio(bytes.fromhex(foreground[1:]),
                                                      bytes.fromhex(str(current.cget(key))[1:])), 4.5)


if __name__ == "__main__":
    if "--evidence" in sys.argv:
        WRITE_EVIDENCE = True
        sys.argv.remove("--evidence")
        EVIDENCE.mkdir(parents=True, exist_ok=True)
    unittest.main()
