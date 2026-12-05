"""Read only test-owned HWNDs on a disposable, non-input desktop."""

import ctypes as C
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))


class WallpaperTests(unittest.TestCase):
    def test_spotlight_uses_current_transcode_with_fit_and_fill(self):
        from PIL import Image
        import v08_native as n

        with TemporaryDirectory() as directory:
            legacy = Path(directory) / "last-picture.png"
            Image.new("RGB", (160, 80), "red").save(legacy)
            active = Path(directory) / "Microsoft/Windows/Themes/TranscodedWallpaper"
            active.parent.mkdir(parents=True)
            image = Image.new("RGB", (160, 80), "black")
            image.paste("white", (80, 0, 160, 80))
            image.save(active, "PNG")
            values = dict(BackgroundType=3, WallPaper=str(legacy), WallpaperStyle="10", TileWallpaper="0")

            def monitor(_, rect):
                rect._obj.monitor = n.W.RECT(100, 50, 200, 150)
                return True

            with (patch.dict(n.os.environ, APPDATA=directory),
                  patch.object(n, "_current_wallpaper", return_value=str(legacy)),
                  patch.object(n.winreg, "OpenKey"),
                  patch.object(n.winreg, "QueryValueEx", side_effect=lambda _, k: (values[k], None)),
                  patch.object(n, "monitor_at", return_value=1),
                  patch.object(n, "get_monitor", side_effect=monitor)):
                self.addCleanup(n.invalidate_wallpaper)
                n.invalidate_wallpaper()
                # Fill crops fifty scaled pixels from each side on a monitor with a nonzero origin.
                self.assertAlmostEqual(n._wallpaper_luma((110, 60, 20, 20)), 0)
                self.assertAlmostEqual(n._wallpaper_luma((170, 60, 20, 20)), 1)
                spanning = (110, 60, 80, 20)
                self.assertAlmostEqual(n._wallpaper_luma(spanning), .5)
                self.assertEqual(n._wallpaper_luma(spanning, "light"), 0)
                self.assertEqual(n._wallpaper_luma(spanning, "dark"), 1)
                values["WallpaperStyle"] = "6"  # Fit leaves 25 pixels of desktop above and below.
                n.invalidate_wallpaper()
                letterbox = n._wallpaper_luma((170, 50, 20, 20))
                self.assertAlmostEqual(n._wallpaper_luma((170, 65, 20, 20)), (letterbox + 1) / 2)
                active.unlink()
                n.invalidate_wallpaper()
                self.assertAlmostEqual(n._wallpaper_luma((170, 80, 20, 20)), .2126)
                self.assertEqual(n._wallpaper_luma((170, 80, 20, 20), "light"), 0)
                self.assertEqual(n._wallpaper_luma((170, 80, 20, 20), "dark"), 1)

    def test_manual_tint_retains_hue_until_the_opacity_ceiling(self):
        import theme

        self.assertEqual(theme._glass_brush("#382b4a", .62, 0, "dark", False), ((56, 43, 74), 158))
        rgb, alpha = theme._glass_brush("#101820", .55, .05, "light", False)
        self.assertEqual(alpha, int(.85 * 255))
        self.assertTrue(16 < rgb[0] <= rgb[1] <= rgb[2])


def print_window(n, hwnd, size):
    from PIL import Image

    w, h = size
    dc, bits = n.make_dc(None), n.P()
    header = (n.I * 10)(40, w, -h, (32 << 16) | 1)
    dib = n.bind(n.gdi, "CreateDIBSection", n.P, n.P, n.P, n.U, C.POINTER(n.P), n.P, n.D)(
        dc, header, 0, C.byref(bits), None, 0)
    if not dib:
        n.delete_dc(dc)
        raise C.WinError()
    old = n.select(dc, dib)
    try:
        if not n.bind(n.user, "PrintWindow", n.BOOL, n.P, n.P, n.U)(hwnd, dc, 2):
            raise C.WinError()
        n.gdi.GdiFlush()
        return Image.frombytes("RGB", size, C.string_at(bits, w * h * 4), "raw", "BGRX")
    finally:
        n.select(dc, old)
        n.delete(dib)
        n.delete_dc(dc)


class CompositedTests(unittest.TestCase):
    def test_private_material_and_stationary_radius(self):
        self.check_private("widget")

    def test_private_dock_transmission_and_contrast(self):
        self.check_private("dock")

    def check_private(self, role):
        # Attach before the process initializes the UI or its composition device.
        result = subprocess.run([sys.executable, __file__, "--private", role], cwd=ROOT, capture_output=True,
                                text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def check_private(surface_role, scale=1, evidence=None):
    from test_threading import private_desktop
    private_desktop()

    import tkinter as tk
    from PIL import Image, ImageTk
    import theme
    import v08_dock
    import v08_native as n
    import v08_shell as shell
    from tools.qa import contrast, pixels

    n.enable_dpi()
    assert n.gdiplus_ready()
    capture_size = round(320 * scale), round(220 * scale)
    root = tk.Tk()
    root.overrideredirect(True)
    root.geometry(f"{capture_size[0]}x{capture_size[1]}+0+0")
    plate = tk.Canvas(root, bd=0, highlightthickness=0)
    plate.pack(fill="both", expand=True)
    root.update()
    destination = n.bind(n.user, "GetParent", n.P, n.P)(root.winfo_id())
    roles = ("text_primary", "label", "icon", "chart.ram")
    dock = surface_role == "dock"
    draws, plates = [], []
    origin = round(60 * scale)
    size = (180, 80)
    if dock:
        items = [(action, (action, None), None) for action in ("files", "search", "setup")]
        controller = v08_dock.Dock.__new__(v08_dock.Dock)
        cfg = dict(dock_position="bottom", animation_speed=0, magnification=True, clock_format="24")
        controller.desktop = SimpleNamespace(cfg=cfg, contrast=False, background=lambda *_: None,
                                             dock_items=lambda: items, app_windows=lambda _: [])
        controller.builtins = {}
        controller.transforms, controller.dragging = {}, False
        controller.hovered = ("search", None)
        app_icon = shell.get_icon(shell.builtin_path("files"), round(controller.icon_size * scale))
        assert app_icon, "Could not load the Explorer icon"
        controller.request_icon = lambda target, _: app_icon if target[0] == "files" else None
        size = controller.geometry(items)[0]

    def paint_dock(surface, canvas):
        text, icon, plate = v08_dock.paint_text, canvas.icon, v08_dock.paint_control_plate

        def draw_text(canvas, bounds, value, style, ink, **options):
            if show_ink:
                draws.append((bounds, style, ink))
                text(canvas, bounds, value, style, ink, **options)

        def draw_icon(glyph, x, y, size, ink=None):
            if show_ink:
                if ink is not None:
                    draws.append(((x, y, size, size), "glyph", ink))
                icon(glyph, x, y, size, ink)

        def draw_plate(surface, canvas, bounds):
            if show_plates:
                plates.append(bounds)
                plate(surface, canvas, bounds)

        draws.clear()
        plates.clear()
        with (patch.object(v08_dock, "paint_text", draw_text), patch.object(canvas, "icon", draw_icon),
              patch.object(v08_dock, "paint_control_plate", draw_plate)):
            controller.paint(surface, canvas)

    def paint(surface, canvas):
        if dock:
            paint_dock(surface, canvas)
            return
        canvas.box(10, 30, 8, 8, "#ff0000")  # Prove that the thumbnail includes the live texture.
        if show_ink:
            for i, role in enumerate(roles):
                r, g, b, alpha = theme.color(role, mode)
                if role == "chart.ram":
                    alpha = theme.color("text_primary", mode)[3]
                canvas.plate(30 + 30 * i, 30, 10, 10, "#" + bytes((r, g, b)).hex(), 1, round(255 * alpha))

    def frame():
        # Check the submitted frame, including the fixture-backed destination.
        until = monotonic() + .10
        while monotonic() < until:
            root.update()
            sleep(.005)
        n.dwm.DwmFlush()
        return print_window(n, destination, capture_size)

    show_ink = show_plates = False
    captures = {}
    surface = n.Surface("Private GlassDesk material probe", paint, role=surface_role)
    thumb = n.P()
    try:
        assert surface.target and surface.can_sample, surface.renderer_error
        surface.adapt_tint = True
        surface.animation_speed = 0
        assert shell.register_thumb(destination, surface.hwnd, C.byref(thumb)) == 0
        for fixture in ("light", "dark"):
            path = ROOT / "tools/qa/fixtures" / f"wallpaper-{fixture}.png"
            with Image.open(path) as image:
                crop = image.crop((0, 0, *capture_size))
            photo = ImageTk.PhotoImage(crop)
            plate.delete("all")
            plate.create_image(0, 0, image=photo, anchor="nw")
            with patch.object(n, "_wallpaper_source", return_value=("0", n._wallpaper_bitmap(path, 0))):
                n._wallpaper_luma.cache_clear()
                for mode in ("light", "dark"):
                    theme._set_appearance(mode.title())
                    style = theme.glass_tint(mode), 55
                    surface.style(*style, 22 if dock else 4, style[0], color_mode=mode)
                    surface.place(origin, origin, *size, scale, True)
                    x, y, w, h = surface.bounds[:4]
                    window = (x, y, x + w, y + h)
                    props = shell.ThumbnailProperties(1 | 4 | 8, n.W.RECT(*window),
                                                      n.W.RECT(), 255, True, False)
                    assert shell.update_thumb(thumb, C.byref(props)) == 0
                    show_ink = show_plates = False
                    surface.redraw()
                    clean = frame()
                    assert clean.getpixel((2, 2)) == crop.getpixel((2, 2))
                    if dock:
                        interior = tuple(origin + round(v * scale) for v in (22, 12, size[0] - 22, size[1] - 12))
                        captures[mode, fixture] = clean.crop(interior), crop.crop(interior)
                        show_plates = True
                        surface.redraw()
                        clean = frame()
                    else:
                        assert clean.getpixel((74, 94)) == (255, 0, 0)
                    show_ink = True
                    surface.redraw()
                    painted = frame()
                    if dock:
                        px, py = surface.position[:2]
                        frame_pixels, _, changed = contrast.paired_pixels(painted, clean)
                        assert sorted(style for _, style, _ in draws) == ["body", "caption", "glyph"], draws
                        assert not plates, ("V19 dock-bar items must draw directly on the glass", plates)
                        for (x, y, w, h), role, ink in draws:
                            box = (px + round(x * scale), py + round(y * scale),
                                   px + round((x + w) * scale), py + round((y + h) * scale))
                            reading = contrast.measure_ring(frame_pixels, changed, box, ink)
                            assert reading.get("pass"), (fixture, mode, role, reading)
                            print(f"Dock {mode} on {fixture}: {role} {reading['ratio']:.2f}:1")
                        if evidence is not None and fixture == mode:
                            painted.crop(window).save(evidence / f"dock-{mode}-{scale:g}x.png")
                        continue
                    for i, role in enumerate(roles):
                        point = (95 + 30 * i, 95)
                        low, high = sorted(theme._luminance(im.getpixel(point)) for im in (clean, painted))
                        ratio = (high + .05) / (low + .05)
                        assert ratio >= (3 if role.startswith("chart.") else 4.5), (fixture, mode, role, ratio)
                    bounds = surface.bounds
                    surface.style(*style, 32, style[0], color_mode=mode)
                    rounded = frame()
                    assert surface.bounds == bounds
                    assert tuple(surface.geometry.corner_radius) == (32, 32)
                    assert tuple(surface.rim_geometry.corner_radius) == (31.5, 31.5)
                    assert rounded.getpixel((65, 65)) != painted.getpixel((65, 65))
        if dock:
            for mode in ("light", "dark"):
                reading = pixels.glass(captures[mode, "light"], captures[mode, "dark"])
                retention = reading["wallpaper_retention"]
                assert reading["pass"] and retention >= .15, (mode, reading)
                light_gain, dark_gain = (reading[fixture]["stripe_gain"] for fixture in ("light", "dark"))
                print(f"Dock {mode}: {retention:.2%} transmission, stripe gain {light_gain:.3f}/{dark_gain:.3f}")
    finally:
        if thumb:
            shell.remove_thumb(thumb)
        surface.close()
        root.destroy()
        if dock:
            shell.destroy_icon(app_icon)


if __name__ == "__main__":
    if "--private" in sys.argv:
        if len(sys.argv) > 3:
            check_private(sys.argv[2], float(sys.argv[3]), Path(sys.argv[4]))
        else:
            check_private(sys.argv[2])
    else:
        unittest.main()
