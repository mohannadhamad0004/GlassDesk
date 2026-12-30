"""Measure first foreground ink in the production off-screen card textures."""

from functools import partial
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native card rendering is Windows-only")
class PaddingGateTests(unittest.TestCase):
    def setUp(self):
        from v08 import PALETTES
        import v08_native as native

        self.native = native
        self.assertTrue(native.gdiplus_ready())
        self.desktop = Mock(background=Mock(), colors=PALETTES[False], contrast=False,
                            cfg={"animation_speed": 0, "clock_format": "24", "media_enabled": True})
        self.surface = SimpleNamespace(visible=True, hover=None)

    def assert_first_ink(self, paint, size, scale, *, rows=None):
        native = self.native
        width, height = (round(dip * scale) for dip in size)
        canvas = native.ContentCanvas(None, scale, width, height)
        try:
            paint(self.surface, canvas)
            native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)(canvas.graphics, 1)
            start, stop = (canvas.px(y) for y in rows) if rows else (0, height)
            alpha = canvas.pixels[(start * width * 4 + 3):(stop * width * 4):4]
            ink = [divmod(index, width) for index, value in enumerate(alpha, start * width) if value >= 16]
        finally:
            canvas.close()
        self.assertTrue(ink, "The card must contain visible foreground")
        inset = min(min(x, y, width - 1 - x, height - 1 - y) for y, x in ink) / scale
        self.assertGreaterEqual(inset, 16, f"First ink at {inset:g} DIP")

    def test_expanded_island(self):
        import v08_island as island

        playback = island.v08_media.Playback(session=True, title="Track", artist="Artist",
                                             position=36, duration=90, playing=True)
        media = SimpleNamespace(playback=playback, art=SimpleNamespace(image=None))
        with (patch.object(self.native, "Surface", return_value=self.surface),
              patch.object(island.v08_media, "Media", return_value=media),
              patch.object(island.telemetry, "Telemetry"), patch.object(island.shell, "Worker")):
            controller = island.Island(self.desktop)
        controller.expanded = True
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                self.assert_first_ink(controller.paint, island.EXPANDED, scale)

    def test_search_input_outline(self):
        import v09_search as search

        panel = search.SearchPanel.__new__(search.SearchPanel)
        panel.desktop = self.desktop
        panel.results = []
        panel.query = ""
        panel.loading = False
        panel.offset = panel.page_size = 0
        panel.index_available = True
        for scale in (1, 1.5, 2):
            for contrast in (False, True):
                self.desktop.contrast = contrast
                with self.subTest(scale=scale, contrast=contrast):
                    self.assert_first_ink(panel.paint, (524, search.CHROME_HEIGHT + 2 * search.ROW_STRIDE),
                                          scale, rows=(0, search.ROWS_TOP))

    def test_search_with_selected_result(self):
        import v09_search as search
        from v09_search_model import Result

        panel = search.SearchPanel.__new__(search.SearchPanel)
        panel.desktop = self.desktop
        panel.query = 'Result'
        panel.results = [Result("Result", "example.exe", "Desktop apps")]
        panel.offset = panel.selected = 0
        panel.page_size = 1
        panel.row_motion = {}
        panel.icons = {}
        panel.index_available = True
        # The input chrome above the result row has its own independent outline.
        rows = (search.ROWS_TOP - search.GRID, search.ROWS_TOP + search.ROW_HEIGHT + search.GRID)
        for scale in (1, 1.5, 2):
            for contrast in (False, True):
                self.desktop.contrast = contrast
                for motion in (None, (.987, -1.1)):
                    with self.subTest(scale=scale, contrast=contrast, motion=motion):
                        panel.row_motion = {panel.results[0]: Mock(sample=Mock(return_value=motion))} if motion else {}
                        self.assert_first_ink(panel.paint, (524, search.CHROME_HEIGHT + search.ROW_STRIDE),
                                              scale, rows=rows)

    def test_battery_gauge_and_network_pill(self):
        import v08_widgets as widgets

        with patch.object(self.native, "Surface", return_value=self.surface):
            controller = widgets.Widgets(self.desktop)
        controller._battery_state = (100, True, "Fully charged")
        controller._network_display = widgets._NETWORK_OFFLINE
        for name in ("Battery", "Network"):
            for scale in (1, 1.5, 2):
                with self.subTest(widget=name, scale=scale):
                    self.assert_first_ink(partial(controller.paint, name), (204, 106), scale)
        controller._network_motion = Mock(sample=Mock(return_value=(.987, -1.1)))
        for scale in (1, 1.5, 2):
            with self.subTest(widget="Network", scale=scale, animated=True):
                self.assert_first_ink(partial(controller.paint, "Network"), (204, 106), scale)
