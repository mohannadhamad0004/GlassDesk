"""Exercise native widget ink without capturing the desktop.

Set GLASSDESK_WIDGET_EVIDENCE to an output directory to save contact sheets.
"""

from datetime import datetime
from pathlib import Path
from struct import iter_unpack
from types import SimpleNamespace
from unittest.mock import Mock, patch
import os
import sys
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def _linear(channel):
    value = channel / 255
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


_LINEAR = tuple(map(_linear, range(256)))


def _luminance(pixel):
    red, green, blue = pixel[:3]
    return .2126 * _LINEAR[red] + .7152 * _LINEAR[green] + .0722 * _LINEAR[blue]


def _contrast(foreground, background):
    dark, light = sorted((_luminance(foreground), _luminance(background)))
    return (light + .05) / (dark + .05)


class _FixedDate(datetime):
    @classmethod
    def now(cls):
        return cls(2026, 12, 4, 13, 42)


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class WidgetThemeTests(unittest.TestCase):
    def setUp(self):
        import v08_widgets as widgets
        from v08_media import Playback

        self.module = widgets
        self.native = widgets.native
        self.assertTrue(self.native.gdiplus_ready())
        self.flush = self.native.bind(self.native.gdiplus, "GdipFlush",
                                      self.native.I, self.native.P, self.native.I)
        media = SimpleNamespace(
            playback=Playback(session=True, title="Weekend", artist="Juniper Vale",
                              position=36, duration=90, previous=True, toggle=True, next=True,
                              playing=True, seek=True),
            art=SimpleNamespace(image=None),
        )
        desktop = SimpleNamespace(
            cfg=dict(widgets.settings.DEFAULTS, animation_speed=0, clock_mode="expanded",
                     clock_seconds=False, clock_format="24", date_format="short", week_sunday=False),
            island_controller=SimpleNamespace(media=media, samples=(32, 64, 52, None, None, False)),
            background=Mock(),
            defer=Mock(),
        )
        with patch.object(self.native, "Surface", side_effect=lambda *_: SimpleNamespace(
            visible=True, hover=None, animation_speed=0, widget_hover=widgets._WidgetHover(True),
            motion=SimpleNamespace(hover=lambda key: float(key == "widget-lock"), press=lambda _: 0),
        )):
            self.widgets = widgets.Widgets(desktop)
        self.widgets._battery_state = (15, False, "Discharging · 42m")
        self.widgets._network_display = widgets._NetworkDisplay(
            "Home Wi-Fi", widgets._WIFI_GLYPHS[-1], "Connected", ("12 MB/s", "2 MB/s"),
        )
        self.widgets.surfaces["Network"].hover = widgets._NETWORK_SETTINGS
        self.widgets.history.extend([(30, 58, 42), (50, 61, 25), (10, 57, 45),
                                     (16, 63, 23), (32, 64, 52)])

    def pixels(self, canvas, size):
        self.flush(canvas.graphics, 1)
        return Image.frombytes("RGBA", size, bytes(canvas.pixels), "raw", "BGRa")

    def glass(self, size, scale, level):
        theme = self.module.theme
        width, height = size
        margin = self.native.shadow_margin(scale)
        outer = width + 2 * margin, height + 2 * margin
        wallpaper = (level,) * 3
        tint = bytes.fromhex(theme.glass_tint()[1:])
        opacity = theme.tint_opacity("widget", level / 255)
        blended = bytes(round(channel * opacity + base * (1 - opacity))
                        for channel, base in zip(tint, wallpaper))
        skin = self.native.ContentCanvas(None, scale, *outer)
        try:
            radius = self.module._TOKENS["radius"]["widget"]
            self.native.software_skin(skin, margin, width, height, radius, "#" + blended.hex(), None)
            return margin, Image.alpha_composite(Image.new("RGBA", outer, (*wallpaper, 255)),
                                                 self.pixels(skin, outer))
        finally:
            skin.close()

    def render(self, name, scale, level):
        widgets = self.module
        size = tuple(round(dip * scale) for dip in widgets.DIMENSIONS[name])
        margin, glass = self.glass(size, scale, level)
        local_glass = glass.crop((margin, margin, margin + size[0], margin + size[1]))
        canvas = self.native.ContentCanvas(None, scale, *size)
        canvas.text = Mock(side_effect=AssertionError("Unexpected DirectWrite fallback"))
        draw = widgets._widget_text
        measured = {"primary": [], "icon": []}

        def measure(target, bounds, value, font_size, weight, role, **options):
            if not value or min(bounds[2:]) <= 0 or (role != "text_primary" and not options.get("icon")):
                return draw(target, bounds, value, font_size, weight, role, **options)
            x, y, w, h = bounds
            box = canvas.px(x), canvas.px(y), canvas.px(x + w), canvas.px(y + h)
            base = local_glass.crop(box)
            before = Image.alpha_composite(base, self.pixels(canvas, size).crop(box))
            draw(target, bounds, value, font_size, weight, role, **options)
            after = Image.alpha_composite(base, self.pixels(canvas, size).crop(box))
            # The strongest pixel samples the stroke core without measuring its AA fringe.
            ink_pixels = iter_unpack("4B", after.tobytes())
            glass_pixels = iter_unpack("4B", before.tobytes())
            peak = max(_contrast(ink, under) for ink, under in zip(ink_pixels, glass_pixels))
            kind = "icon" if options.get("icon") else "primary"
            self.assertGreaterEqual(peak, 4.5, f"{kind} {value!r} has contrast {peak:.2f}:1")
            measured[kind].append(peak)

        try:
            with patch.object(widgets, "_widget_text", side_effect=measure):
                self.widgets.paint_surface(name, self.widgets.surfaces[name], canvas)
            glass.alpha_composite(self.pixels(canvas, size), (margin, margin))
        finally:
            canvas.close()
        self.assertTrue(all(measured.values()), f"Incomplete ink coverage for {name}")
        return glass, min(measured["primary"]), min(measured["icon"])

    def test_render_every_widget_in_both_modes_and_measure_native_ink(self):
        evidence = os.environ.get("GLASSDESK_WIDGET_EVIDENCE")
        if evidence:
            evidence = Path(evidence)
            evidence.mkdir(parents=True, exist_ok=True)
        for mode in ("light", "dark"):
            for scale in (1, 1.5, 2):
                rows = []
                minima = []
                with (patch.object(self.module.theme, "mode", return_value=mode),
                      patch.object(self.module, "datetime", _FixedDate)):
                    for name in self.module.settings.WIDGETS:
                        panels = []
                        for level in (255, 0):
                            with self.subTest(widget=name, mode=mode, scale=scale, backdrop=level):
                                image, primary, icon = self.render(name, scale, level)
                                panels.append(image)
                                minima.append((primary, icon))
                        if len(panels) == 2:
                            rows.append(panels)
                if evidence and len(rows) == len(self.module.settings.WIDGETS):
                    columns = max(row[0].width for row in rows)
                    sheet = Image.new("RGB", (2 * columns, sum(row[0].height for row in rows)))
                    sheet.paste("white", (0, 0, columns, sheet.height))
                    top = 0
                    for white, black in rows:
                        inset = (columns - white.width) // 2
                        sheet.paste(white, (inset, top))
                        sheet.paste(black, (columns + inset, top))
                        top += white.height
                    sheet.save(evidence / f"widgets-{mode}-{scale:g}x.png")
                    primary, icon = map(min, zip(*minima))
                    print(f"{mode} {scale:g}x: primary {primary:.2f}:1, icon {icon:.2f}:1")

    def test_context_menu_and_size_submenu_use_the_current_theme(self):
        tk = self.module.tk
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.widgets.desktop.root = root
        menu = self.widgets.build_menu("Clock")
        size = menu.nametowidget(menu.entrycget("Size", "menu"))
        for mode in ("dark", "light"):
            with self.subTest(mode=mode), patch.object(self.module.theme, "mode", return_value=mode):
                for item in (menu, size):
                    # Dock's shared popup sets its own colors before Tk runs the postcommand.
                    item.configure(background="#222222", foreground="#999999")
                    item.tk.call("eval", item.cget("postcommand"))
                    self.assertEqual(str(item.cget("background")), self.module.theme.glass_tint())
                    self.assertEqual(str(item.cget("foreground")),
                                     "#" + bytes(self.module.theme.color("text_primary")[:3]).hex())
                    self.assertEqual(str(item.cget("selectcolor")),
                                     "#" + bytes(self.module.theme.color("accent")[:3]).hex())
