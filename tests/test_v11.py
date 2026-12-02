import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v09_settings


class ProfileTests(unittest.TestCase):
    def test_dock_controls_round_trip_independently(self):
        pins = [{"name": "Work", "path": r"C:\Apps\Work.lnk"},
                {"name": "Personal", "path": r"C:\Apps\Personal.lnk"}]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "settings-test.json"
            data = dict(version=9, shortcuts=pins, opacity=23, intensity=90,
                        dock_icon=40, dock_spacing=7, dock_thickness=61, dock_transparency=28)
            v09_settings.save(data, path)
            stored = v09_settings.load(path)
            self.assertEqual({key: stored[key] for key in data}, data)


@unittest.skipUnless(sys.platform == "win32", "Windows desktop")
class WidgetTests(unittest.TestCase):
    def test_media_seek_respects_capability_and_duration(self):
        from v08_media import Media, Playback
        media = Media.__new__(Media)
        media.worker = Mock()
        media.request = Mock()
        media.playback = Playback(duration=90)
        media.seek(.25)
        media.worker.submit.assert_not_called()
        media.playback = Playback(duration=90, seek=True)
        media.seek(.25)
        media.worker.submit.call_args.args[0]()
        media.request.assert_called_once_with("seek 225000000")

    def test_visible_widgets_pack_without_using_hidden_slots(self):
        from v08_widgets import Widgets
        widgets = Widgets.__new__(Widgets)
        widgets.desktop = Mock(area=(0, 0, 1280, 720), scale=1,
                               cfg={"clock_side": "left", "widget_layout": {"Network": {"show": True}}})
        clock, network = (widgets.geometry(name) for name in ("Clock", "Network"))
        self.assertEqual(network["x"], clock["x"])
        self.assertEqual(network["y"], clock["y"] + clock["h"] + 12)
        widgets.desktop.cfg["widget_layout"]["Network"]["x"] = 410
        self.assertEqual(widgets.geometry("Network")["x"], 410)

    def test_large_icons_keep_controls_in_bounds_on_every_edge(self):
        from v08_dock import geometry
        items = [(name, (name, None), "") for name in ("custom", "search", "setup")]
        for vertical in (False, True):
            (width, height), boxes, _ = geometry(items, vertical, 44, 48, 26)
            for x, y, w, h in boxes:
                self.assertLessEqual(x + w, width)
                self.assertLessEqual(y + h, height)
