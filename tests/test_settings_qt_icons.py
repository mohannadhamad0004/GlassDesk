"""Exercise the shell icon provider and the pin delegate without a desktop window."""

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import call, patch
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@unittest.skipUnless(sys.platform == "win32" and importlib.util.find_spec("PySide6"),
                     "Requires Windows shell icons and PySide6")
class SettingsQtIconTests(unittest.TestCase):
    def test_provider_reuses_premultiplied_pixels_at_each_size(self):
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QImage
        from settings_qt.icons import ShellIconProvider, _load_icon

        path = r"C:\Apps\Paint #1 %20.exe"
        pixel = bytes((16, 32, 64, 128))
        provider = ShellIconProvider()
        size = QSize()
        self.addCleanup(_load_icon.cache_clear)
        first = SimpleNamespace(bitmap=SimpleNamespace(pixels=pixel * 16 ** 2))
        second = SimpleNamespace(bitmap=SimpleNamespace(pixels=pixel * 32 ** 2))
        with (patch("v08_shell.get_icon", side_effect=[first, second]) as get_icon,
              patch("v08_shell.destroy_icon") as destroy):
            for px in (16, 16, 32, 32):
                image_id = f"{quote(path, safe='')}?px={px}"
                image = provider.requestImage(image_id, size, QSize(80, 80))
                self.assertEqual(image.size(), QSize(px, px))
                self.assertEqual(size, image.size())
                self.assertEqual(image.format(), QImage.Format.Format_ARGB32_Premultiplied)
                self.assertEqual(bytes(image.constBits()[:4]), pixel)
            self.assertEqual(get_icon.call_args_list, [call(path, 16), call(path, 32)])
            self.assertEqual(destroy.call_args_list, [call(first), call(second)])

    def test_pin_manager_at_both_device_pixel_ratios(self):
        for dpr in (1, 2):
            for appearance in ("Light", "Dark"):
                with self.subTest(dpr=dpr, appearance=appearance):
                    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
                           "QT_QPA_FONTDIR": str(Path(os.environ["WINDIR"]) / "Fonts"),
                           "QT_SCALE_FACTOR": str(dpr), "QT_SCREEN_SCALE_FACTORS": "1"}
                    result = subprocess.run([sys.executable, __file__, "--exercise", str(dpr), appearance],
                                            env=env, capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(result.stderr, "")

    def exercise_pin_manager(self, dpr, appearance):
        from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPointF, QRect, QSize
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtTest import QTest
        from settings_qt.__main__ import create_window
        import v08_shell
        import v09_settings

        app = QGuiApplication([])
        self.assertEqual(app.platformName(), "offscreen")
        windows = Path(os.environ["WINDIR"])
        with TemporaryDirectory() as folder:
            profile = Path(folder) / "profile.json"
            command = Path(folder) / "Command #1 %20 á.exe"
            shutil.copyfile(windows / "System32" / "cmd.exe", command)
            shortcuts = [{"name": "File Explorer", "path": str(windows / "explorer.exe")},
                         {"name": "Command Prompt", "path": str(command)},
                         {"name": "Website", "path": "https://example.org/#pin"},
                         {"name": "Missing app", "path": str(Path(folder) / "Missing.exe")}]
            v09_settings.save(v09_settings.normalize({"appearance": appearance, "shortcuts": shortcuts}), profile)

            with patch("v08_shell.get_icon", wraps=v08_shell.get_icon) as get_icon:
                engine, window = create_window(app, profile, safe=True)
                try:
                    window.show()
                    get_icon.assert_not_called()
                    window.openPins(False)
                    self.assertEqual(window.devicePixelRatio(), dpr)

                    def visual_items(item):
                        yield item
                        for child in item.childItems():
                            yield from visual_items(child)

                    for _ in range(200):
                        items = {item.objectName(): item for item in visual_items(window.contentItem())
                                 if item.objectName().startswith("pin")}
                        if (all(f"pinFallbackIcon_{i}" in items for i in range(4))
                                and all(items[f"pinShellIcon_{i}"].isVisible() for i in (0, 1))
                                and items["pinShellIcon_3"].property("sourceSize") == QSize(1, 1)):
                            break
                        QTest.qWait(10)
                    else:
                        self.fail(f"Pin icons did not settle: {get_icon.call_args_list}")
                    for i in range(4):
                        self.assertEqual(items[f"pinFallbackIcon_{i}"].isVisible(), i >= 2)
                        self.assertEqual(items[f"pinShellIcon_{i}"].isVisible(), i < 2)
                    self.assertTrue(items["pinShellIcon_2"].property("source").isEmpty())
                    px = round(items["pinShellIcon_0"].width() * dpr)
                    self.assertEqual(items["pinShellIcon_0"].property("devicePixels"), px)
                    for i in (0, 1):
                        self.assertEqual(items[f"pinShellIcon_{i}"].property("sourceSize"), QSize(px, px))
                    self.assertCountEqual(get_icon.call_args_list,
                                          [call(shortcuts[i]["path"], px) for i in (0, 1, 3)])

                    if evidence := os.environ.get("GLASSDESK_SET4_EVIDENCE"):
                        manager = window.findChild(QObject, "pinManager")
                        content = manager.property("contentItem")
                        origin = content.mapToScene(QPointF(0, 0))
                        area = QRect(round(origin.x() * dpr), round(origin.y() * dpr),
                                     round(content.width() * dpr), round(content.height() * dpr))
                        QTest.qWait(200)
                        image = window.grabWindow()
                        self.assertTrue(image.rect().contains(area))
                        self.assertTrue(image.copy(area).save(str(Path(evidence) / f"{appearance.lower()}-{dpr}x.png")))
                finally:
                    window.close()
                    engine.deleteLater()
                    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--exercise"]:
        SettingsQtIconTests().exercise_pin_manager(int(sys.argv[2]), sys.argv[3])
    else:
        unittest.main()
