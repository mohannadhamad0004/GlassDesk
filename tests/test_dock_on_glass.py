"""Dock-bar layout, ink and private readback regression checks."""

from datetime import datetime
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

if sys.platform == "win32":
    import dock_items
    import theme
    import v08_dock as dock


def items():
    return [
        dock_items.DockItem("files", "builtin", "Files", ("files", None), "\ue8b7"),
        dock_items.DockItem("pin", "pin", "App", ("custom", "app.exe"), icon_path="app.exe"),
        dock_items.DockItem("page", "page", "Next page", ("dock_page", 1)),
        dock_items.DockItem("search", "control", "Search", ("search", None), "\ue721"),
        dock_items.DockItem("clock", "control", "Settings", ("setup", None)),
    ]


def controller_for(edge, clock_format="24", scale=1):
    controller = dock.Dock.__new__(dock.Dock)
    controller.desktop = SimpleNamespace(
        cfg=dict(dock_position=edge, clock_format=clock_format, animation_speed=0, magnification=True),
        scale=scale, contrast=False, background=lambda *_: None, build_dock_items=items,
    )
    controller.transforms, controller.dragging, controller.hovered = {}, False, None
    controller.request_icon = lambda *_: None
    return controller


@unittest.skipUnless(sys.platform == "win32", "GlassDesk dock uses Win32")
class DockOnGlassTests(unittest.TestCase):
    def test_bar_paints_text_and_glyphs_without_plates(self):
        controller = controller_for("bottom", "12")
        (width, height), boxes, divider = controller.geometry(items())
        canvas = SimpleNamespace(width=width, height=height, px=round, icon=Mock(), plate=Mock(), hit=Mock())
        surface = SimpleNamespace(backdrop_luma=1, appearance=(None,) * 6 + ("dark",))
        with (patch.object(dock, "paint_control_plate") as plate,
              patch.object(dock, "paint_text") as text,
              patch.object(dock, "datetime") as clock):
            clock.now.return_value = datetime(2026, 12, 5, 13, 5)
            controller.paint(surface, canvas)
        plate.assert_not_called()
        self.assertEqual(canvas.icon.call_count, 4)
        self.assertEqual(canvas.hit.call_count, 5)
        self.assertEqual([call.args[:4] for call in canvas.hit.call_args_list], boxes)
        canvas.plate.assert_called_once()
        self.assertEqual(canvas.plate.call_args.args[:4], (divider - .5, height / 4, 1, height / 2))
        time, date = text.call_args_list
        self.assertEqual(time.args[2:4], ("1:05 PM", "body"))
        self.assertEqual(time.kwargs, dict(center=True, size=13, weight=600))
        self.assertEqual(date.args[2:4], ("05 DEC", "caption"))
        self.assertEqual(date.kwargs, dict(center=True, size=11, weight=600))
        self.assertEqual(date.args[4], (*theme.color("text_primary", "dark")[:3], 1.0))

    def test_studio_uses_full_size_icons_and_no_idle_tiles_in_flush_mode(self):
        for scale in (1, 1.25, 1.5, 2):
            with self.subTest(scale=scale):
                controller = controller_for("bottom", "12", scale)
                controller.desktop.dock_flush = True
                controller.desktop.cfg.update(dock_look="Studio", dock_thickness=56,
                                              dock_icon=39, dock_spacing=8)
                controller.request_icon = Mock(return_value=None)
                (width, height), boxes, divider = controller.geometry(items())
                self.assertEqual(height, 56)
                self.assertEqual(boxes[1][0] - boxes[0][0], 47)
                canvas = SimpleNamespace(width=width, height=height, px=lambda x: round(x * scale),
                                         icon=Mock(), plate=Mock(), hit=Mock())
                surface = SimpleNamespace(backdrop_luma=0)
                with patch.object(dock, "paint_text") as text:
                    controller.paint(surface, canvas)
                self.assertEqual(controller.request_icon.call_args_list[0].args[1], round(39 * scale))
                canvas.plate.assert_called_once()  # Only the group divider.
                self.assertEqual([c.kwargs["size"] for c in text.call_args_list], [14, 12])
                self.assertEqual([c.args[:4] for c in canvas.hit.call_args_list], boxes)
                controller.desktop.cfg["dock_look"] = "Classic"
                self.assertEqual(controller.geometry(items())[0][1], 56 + dock.DOCK_EDGE_MARGIN)

    def test_studio_clear_glass_adapts_to_backdrop_and_preserves_ink_contrast(self):
        surface = dock.DockSurface.__new__(dock.DockSurface)
        surface.glass = surface.target = surface.studio = True
        surface.appearance = ("#15202e", 40, 18, "#15202e", None, None, "dark")
        surface.tint_color = None
        surface.compositor, surface.tint = Mock(), Mock()
        for level in (0, .025, .2, .45, .8, 1):
            with patch.object(dock.native, "_wallpaper_luma", return_value=level):
                surface.update_tint((0, 0, 649, 56))
            alpha, *rgb = surface.tint_color
            if level < .1:
                self.assertEqual(alpha, 102)
            brush = tuple(rgb), alpha
            palette = theme.ink_mode("dock", level, "dark", brush=brush)
            self.assertGreaterEqual(min(theme._dock_ink_ratios(*brush, level, "dark", palette)), 5.2)

    def test_match_tint_uses_dock_sample_and_primary_date_ink(self):
        controller = controller_for("bottom")
        size, _, _ = controller.geometry(items())
        canvas = SimpleNamespace(width=size[0], height=size[1], px=round,
                                 icon=Mock(), plate=Mock(), hit=Mock())
        surface = dock.DockSurface.__new__(dock.DockSurface)
        surface.glass, surface.target = True, True
        surface.tint_color = None
        surface.compositor, surface.tint = Mock(), Mock()
        self.enterContext(patch.object(theme, "_tint_override", None))
        self.enterContext(patch.object(theme, "_actions", None))
        theme.set_tint_override("#fcfdfe")
        tint = theme.glass_tint("dark")
        surface.appearance = (tint, 55, 22, tint, None, None, "dark")
        position = (860, 1012, *size)
        luma = .04
        with (patch.object(dock.native, "_wallpaper_luma", return_value=luma) as sample,
              patch.object(dock, "paint_text") as text):
            surface.update_tint(position)
            controller.paint(surface, canvas)
        sample.assert_called_once_with(position)
        self.assertEqual(surface.backdrop_luma, luma)
        rgb, alpha = theme.glass_brush("dock", luma, "dark", tint=tint)
        self.assertGreater(alpha, theme.glass_brush("dock", mode="dark", tint=tint)[1])
        surface.compositor.create_color_brush.assert_called_once_with((alpha, *rgb))
        self.assertEqual(text.call_args.args[3:5], ("caption", (*theme.color("text_primary", "light")[:3], 1.0)))
        self.assertGreaterEqual(min(theme._dock_ink_ratios(rgb, alpha, luma, "dark", "light")), 5.2)

    def test_chromatic_wallpaper_brush_retains_hue_over_sampled_dock(self):
        tint = "#022c2e"
        with patch.object(theme, "_tint_override", tint):
            rgb, alpha = theme.glass_brush("dock", .444, "dark", tint=tint, base=.62)
            self.assertEqual(rgb, tuple(bytes.fromhex(tint[1:])))
            palette = theme.ink_mode("dock", .444, "dark", brush=(rgb, alpha))
            self.assertGreaterEqual(min(theme._dock_ink_ratios(rgb, alpha, .444, "dark", palette)), 4.5)

    def test_dock_clock_font_is_created_at_device_pixel_size(self):
        native = dock.native
        dc = native.make_dc(None)
        self.addCleanup(native.delete_dc, dc)
        for scale in (1, 1.5, 1.75, 2):
            canvas = native.ContentCanvas(dc, scale, 200, 80)
            try:
                import v08_widgets
                with patch.object(v08_widgets, "_cached_widget_pixels", wraps=v08_widgets._widget_pixels) as draw:
                    dock.paint_text(canvas, (0, 0, 80, 20), "23:59", "body", (255, 255, 255, 1),
                                    center=True, weight=dock.DOCK_CLOCK_WEIGHT)
                    self.assertEqual(draw.call_args.args[:5],
                                     (canvas.px(80), canvas.px(20), "23:59", round(13 * scale), 600))
            finally:
                canvas.close()

    def test_clock_draw_selects_the_named_light_face(self):
        native = dock.native
        self.assertTrue(native.gdiplus_ready())
        dc = native.make_dc(None)
        self.addCleanup(native.delete_dc, dc)
        canvas = native.ContentCanvas(dc, 1, 70, 20)
        self.addCleanup(canvas.close)
        # The GDI+ fallback, used when DirectWrite cannot draw.
        with (patch.object(canvas, "crisp_text", return_value=False),
              patch.object(native, "font", wraps=native.font) as font):
            dock.paint_text(canvas, (0, 0, 70, 20), "12:58 PM", "body", theme.color("text_primary", "dark"),
                            center=True, weight=300)
        family = dock.font_family(False, light=True)
        self.assertIn(family, ("Segoe UI Variable Text Light", "Segoe UI Light"))
        font.assert_called_once_with(13, 300, family)

    def test_standard_gap_and_one_divider_at_the_group_boundary(self):
        for edge in ("bottom", "right"):
            for scale in (1, 1.5, 2):
                for clock_format in ("12", "24"):
                    with self.subTest(edge=edge, scale=scale, format=clock_format):
                        controller = controller_for(edge, clock_format, scale)
                        _, boxes, divider = controller.geometry(items())
                        axis = int(controller.vertical)
                        gaps = [round(b[axis] * scale) - round((a[axis] + a[axis + 2]) * scale)
                                for a, b in zip(boxes, boxes[1:])]
                        self.assertTrue(all(abs(gap - dock.GAP * scale) <= 1 for gap in gaps), gaps)
                        self.assertEqual(divider, boxes[3][axis] - dock.GAP / 2)
                        self.assertIsNone(controller.geometry(items()[:3])[2])
                        self.assertIsNone(controller.geometry(items()[3:])[2])

    def test_ink_palette_and_modeled_floor_against_glass(self):
        for appearance, backdrop, expected in (("dark", 1, "dark"), ("light", 0, "light")):
            with self.subTest(appearance=appearance):
                self.assertEqual(theme.ink_mode("dock", backdrop, appearance), expected)
                self.assertEqual(theme.ink_mode("dock", None, appearance), appearance)
                self.assertEqual(theme.glass_brush("dock", 0, appearance),
                                 theme.glass_brush("dock", 1, appearance))
                brush = theme.glass_brush("dock", backdrop, appearance)
                self.assertGreaterEqual(min(theme._dock_ink_ratios(*brush, backdrop, appearance, expected)), 5.2)
        for appearance, rgb, expected in (("light", (8, 8, 8), "dark"),
                                           ("dark", (247, 247, 247), "light")):
            brush = rgb, 230
            self.assertEqual(theme.ink_mode("dock", .5, appearance, brush=brush), expected)

    def test_sampled_dock_tint_caps_manual_opacity_across_backdrops(self):
        for mode in ("light", "dark"):
            for tint in ("#101820", "#486077", "#fcfdfe"):
                with self.subTest(mode=mode, tint=tint):
                    brush = theme.glass_brush("dock", 0, mode, tint=tint, base=.85)
                    self.assertLessEqual(brush[1], 166)
                    self.assertGreaterEqual((1 - brush[1] / 255) * theme._SHADOW_TRANSMISSION, .10)
                    self.assertEqual(brush, theme.glass_brush("dock", 1, mode, tint=tint, base=.85))


def private_readbacks(output, busy_wallpaper, *, verify=True):
    from test_threading import private_desktop
    private_desktop()

    from contextlib import contextmanager
    import ctypes as C
    import json
    from os import environ
    from shutil import copyfile
    from tempfile import TemporaryDirectory
    from time import monotonic, sleep
    import tkinter as tk
    from PIL import Image, ImageOps, ImageTk
    from test_live_contrast import print_window
    from tools.qa import contrast, pixels
    from winrt.windows.ui.composition import CompositionColorBrush
    from desktop_common import BUILTINS, edge_position
    import dock_stacks
    import desktop_settings
    import v08_native as native
    import v08_settings as settings
    import v08_shell as shell
    import wallpaper_theme

    native.enable_dpi()
    assert native.gdiplus_ready()
    dock_stacks.register()
    output.mkdir(parents=True, exist_ok=True)
    root = tk.Tk()
    root.overrideredirect(True)
    capture_size = (1920, 1080)
    root.geometry("1920x1080+0+0")
    plate = tk.Canvas(root, bd=0, highlightthickness=0)
    plate.pack(fill="both", expand=True)
    root.update()
    destination = native.bind(native.user, "GetParent", native.P, native.P)(root.winfo_id())

    def frame():
        until = monotonic() + .1
        while monotonic() < until:
            root.update()
            sleep(.005)
        native.dwm.DwmFlush()
        return print_window(native, destination, capture_size)

    rows, transmission = [], []
    profile = settings.normalize({"animation_speed": 0})
    profile["match_wallpaper_overrides"] = dict(mode=False, tint=False, accent=False)
    matcher = wallpaper_theme.WallpaperMatch.__new__(wallpaper_theme.WallpaperMatch)
    matcher.sources, matcher.preferred_source = (), None

    class Desktop(desktop_settings.SettingsMixin):
        contrast = False
        fallback_reason = None

        def palette(self):
            theme._set_appearance(self.cfg["appearance"])
            self.colors = {"text": "#FFFFFF", "solid": "#141A24"}
            return True, self.cfg["tint"] or theme.glass_tint(), 55, 22, False

    desktop = Desktop()
    desktop._wallpaper_match = matcher
    desktop.cfg = profile

    def monitor(_, info):
        info._obj.monitor = native.W.RECT(0, 0, *capture_size)
        return True

    @contextmanager
    def wallpaper_source(path, spotlight):
        with TemporaryDirectory() as temp:
            transcode = Path(temp) / "Microsoft/Windows/Themes/TranscodedWallpaper"
            transcode.parent.mkdir(parents=True)
            copyfile(path, transcode)
            spi_path = Path(temp) / "previous.jpg" if spotlight else path
            values = dict(BackgroundType=3 if spotlight else 0, WallPaper=str(spi_path),
                          WallpaperStyle="10", TileWallpaper="0", AppsUseLightTheme=0)
            bind_native = native.bind

            def get_wallpaper(action, _, buffer, flags):
                assert action == 0x73 and flags == 0
                buffer.value = str(spi_path)
                return True

            def bind(dll, name, *types):
                if dll == native.user and name == "SystemParametersInfoW":
                    return get_wallpaper
                return bind_native(dll, name, *types)

            with (patch.dict(environ, APPDATA=temp), patch.object(native, "bind", bind),
                  patch.object(native.winreg, "OpenKey"),
                  patch.object(native.winreg, "QueryValueEx", side_effect=lambda _, k: (values[k], None)),
                  patch.object(native, "monitor_at", return_value=1),
                  patch.object(native, "get_monitor", side_effect=monitor)):
                native.invalidate_wallpaper()
                yield

    windows = Path(environ["WINDIR"])
    paths = (windows / "explorer.exe", *(windows / "System32" / name
                                        for name in ("notepad.exe", "calc.exe", "cmd.exe")))
    paths = tuple(str(path) for path in paths)
    members = [dock_items.DockItem(path, "pin", Path(path).stem, ("custom", path), icon_path=path)
               for path in paths]
    for layout, edge in (("stack", "bottom"), ("stack", "right"), ("default", "bottom")):
        for scale in (1, 1.5, 1.75, 2):
            controller = controller_for(edge, scale=scale)
            if layout == "stack":
                controller.hovered = "search"
            stack = dock_items.DockItem("stack", "stack", "Windows tools", ("stack", "tools"), children=members)
            loaded = {}

            def stack_icon(path, size):
                key = path, size
                if key not in loaded:
                    loaded[key] = dock.get_icon(path, size)
                assert loaded[key] is not None, path
                return loaded[key]

            stack.stack_icon = stack_icon
            _, pin, _, search, clock = items()
            if layout == "stack":
                entries = [stack, pin, search, clock]
            else:
                entries = [dock_items.DockItem(action, "builtin", label, (action, None), glyph)
                           for label, action, glyph in BUILTINS]
                entries.extend((search, clock))
                controller.request_icon = lambda target, size: (stack_icon(shell.builtin_path(target[0]), size)
                                                                if target[0] in dock.APP_GLYPHS else None)
            controller.desktop.build_dock_items = lambda: entries
            size = controller.geometry(entries)[0]
            draws, clean_frames, painted_frames = {}, {}, {}
            show_ink = True

            def paint(surface, canvas):
                text, icon = dock.paint_text, canvas.icon

                def draw_text(canvas, bounds, value, role, ink, **options):
                    if show_ink:
                        draws["time" if role == "body" else "date"] = bounds, ink
                        text(canvas, bounds, value, role, ink, **options)

                def draw_icon(*args):
                    if show_ink:
                        if args[0] == "\ue721":
                            _, x, y, size, ink = args
                            draws["search"] = (x, y, size, size), ink
                        icon(*args)

                with (patch.object(dock, "paint_text", draw_text), patch.object(canvas, "icon", draw_icon),
                      patch.object(dock, "datetime") as clock_now):
                    clock_now.now.return_value = datetime(2026, 12, 5, 1, 49)
                    controller.paint(surface, canvas)

            def record_frame(mode, fixture, scale, edge, surface, wallpaper):
                nonlocal show_ink
                x, y, w, h = surface.bounds[:4]
                window = (x, y, x + w, y + h)
                props = shell.ThumbnailProperties(1 | 4 | 8, native.W.RECT(*window),
                                                  native.W.RECT(), 255, True, False)
                assert shell.update_thumb(thumb, C.byref(props)) == 0
                show_ink = False
                surface.redraw()
                clean = frame()
                assert clean.getpixel((2, 2)) == wallpaper.getpixel((2, 2))
                px, py, w, h = surface.position
                ix, iy = ((12, 22) if controller.vertical else (22, 12))
                ix, iy = round(ix * scale), round(iy * scale)
                interior = (px + ix, py + iy, px + w - ix, py + h - iy)
                clean_frames[mode, fixture] = clean.crop(interior), wallpaper.crop(interior)
                draws.clear()
                show_ink = True
                surface.redraw()
                painted = frame()
                inset = round(12 * scale)
                v2_interior = (px + inset, py + inset, px + w - inset, py + h - inset)
                painted_frames[mode, fixture] = painted.crop(v2_interior), wallpaper.crop(v2_interior)
                name = f"{edge}-{scale:g}x-{mode}-on-{fixture}"
                if layout == "default":
                    name = f"default-{name}"
                if fixture == mode or fixture == "light" and mode == "match":
                    visible = (max(0, x), max(0, y), min(painted.width, x + w), min(painted.height, y + h))
                    painted.crop(visible).save(output / f"{name}.png")
                frame_pixels, _, changed = contrast.paired_pixels(painted, clean)
                readings = {}
                assert draws.keys() == {"time", "date", "search"}, draws
                for role, ((x, y, w, h), ink) in draws.items():
                    box = (px + round(x * scale), py + round(y * scale),
                           px + round((x + w) * scale), py + round((y + h) * scale))
                    reading = contrast.measure_ring(frame_pixels, changed, box, ink)
                    assert reading.get("ratio"), (name, role, reading)
                    readings[role] = reading["ratio"]
                    if layout == "default" and mode == fixture and role in ("time", "date"):
                        crop = painted.crop(box)
                        crop.resize((4 * crop.width, 4 * crop.height), Image.Resampling.NEAREST).save(
                            output / f"{name}-{role}-400pct.png")
                color = surface.tint.brush.as_(CompositionColorBrush).color
                alpha, rgb = color.a, (color.r, color.g, color.b)
                assert surface.tint_color == (alpha, *rgb)
                appearance = surface.appearance[-1]
                palette = theme.ink_mode("dock", surface.backdrop_luma, appearance, brush=(tuple(rgb), alpha))
                modeled = theme._dock_ink_ratios(tuple(rgb), alpha, surface.backdrop_luma, appearance, palette)
                row = dict(case=name, appearance=appearance, tint=bytes(rgb).hex(), alpha=alpha,
                           luma=surface.backdrop_luma, ink=palette, v16=readings, modeled=modeled)
                rows.append(row)
                print(row, flush=True)

            surface = dock.DockSurface("Private GlassDesk dock probe", paint, role="dock")
            thumb = native.P()
            try:
                assert surface.target and surface.can_sample, surface.renderer_error
                surface.adapt_tint = True
                desktop.surfaces = [surface]
                assert shell.register_thumb(destination, surface.hwnd, C.byref(thumb)) == 0
                fixtures = ("light", "dark", "busy") if layout == "stack" else ("light", "dark")
                modes = ("light", "dark", "match") if layout == "stack" else ("dark",)
                for fixture in fixtures:
                    path = (busy_wallpaper if fixture == "busy" else
                            ROOT / "tools/qa/fixtures" / f"wallpaper-{fixture}.png")
                    with Image.open(path) as image:
                        wallpaper = ImageOps.fit(image.convert("RGB"), capture_size)
                    photo = ImageTk.PhotoImage(wallpaper)
                    plate.delete("all")
                    plate.create_image(0, 0, image=photo, anchor="nw")
                    with wallpaper_source(path, fixture == "busy"):
                        for mode in modes:
                            if mode != "match":
                                theme.set_override(None)
                                theme.set_tint_override(None)
                                theme.set_accent_override(None)
                            desktop._wallpaper_match = matcher if mode == "match" else None
                            profile.update(appearance="System" if mode == "match" else mode.title(),
                                           match_wallpaper=mode == "match")
                            desktop.style_surfaces(False)
                            x, y = edge_position((0, 0, *capture_size), scale, *size, edge)
                            surface.place(x, y, *size, scale, True)
                            record_frame(mode, fixture, scale, edge, surface, wallpaper)
                for name, frames in (("ink-free", clean_frames), ("v2 crop", painted_frames)):
                    for mode in modes:
                        reading = pixels.glass(frames[mode, "light"], frames[mode, "dark"])
                        transmission.append(dict(crop=name, layout=layout, edge=edge, scale=scale, mode=mode, **reading))
            finally:
                if thumb:
                    shell.remove_thumb(thumb)
                surface.close()
                for handle in loaded.values():
                    if handle:
                        shell.destroy_icon(handle)
    root.destroy()
    (output / "result.json").write_text(json.dumps(dict(cases=rows, transmission=transmission), indent=2))
    if verify:
        assert all(min(row["v16"].values()) >= 4.5 and min(row["modeled"]) >= 5.0 for row in rows)
        material = [row for row in transmission if row["crop"] == "ink-free"]
        assert all(row["pass"] and row["wallpaper_retention"] >= .10 for row in material), material


if __name__ == "__main__":
    if sys.argv[1:2] == ["--private-readbacks"]:
        private_readbacks(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        unittest.main()
