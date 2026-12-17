"""Measure the painted Settings card radius at 1× and 2×."""

import importlib.util
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]


def corner_radius(frame, x, y, scale):
    """Find the half-coverage boundary and fit a quarter circle in DIP."""
    samples = []
    for row in range(round(3 * scale)):
        previous = 0
        for column in range(round(24 * scale)):
            red = frame.pixelColor(x + column, y + row).red()
            if red >= 128:
                # Pixel centers are half a pixel from their top and left edges.
                dx = max(0, (column - 0.5 + (128 - previous) / (red - previous)) / scale)
                dy = (row + 0.5) / scale
                # For an arc centered at (r, r), r = x + y + sqrt(2xy).
                samples.append(dx + dy + (2 * dx * dy) ** 0.5)
                break
            previous = red
    if len(samples) != round(3 * scale):
        raise AssertionError(f"Could not trace all rows of the painted corner: {samples}")
    return median(samples)


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "PySide6 is not installed")
class SettingsRadiusTests(unittest.TestCase):
    def test_dock_card_radius_in_offscreen_grabs(self):
        for scale in (1, 2):
            with self.subTest(dpr=scale):
                env = {**os.environ, "QT_QPA_PLATFORM": "offscreen",
                       "QT_QUICK_BACKEND": "software", "QT_SCALE_FACTOR": str(scale)}
                if sys.platform == "win32":
                    env["QT_QPA_FONTDIR"] = str(Path(os.environ["WINDIR"]) / "Fonts")
                result = subprocess.run([sys.executable, __file__, str(scale)], env=env,
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def check_grabs(scale):
    sys.path.insert(0, str(ROOT / "src"))
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlProperty
    from PySide6.QtTest import QTest
    import v09_settings
    from settings_qt.__main__ import create_window, navigate

    app = QGuiApplication([])
    check = unittest.TestCase()
    with TemporaryDirectory() as folder:
        profile = Path(folder) / "profile.json"
        v09_settings.save(v09_settings.normalize({"appearance": "Dark"}), profile)
        engine, window = create_window(app, profile, safe=True)
        window.resize(920, 480)
        navigate(window, "dock")
        window.show()
        QTest.qWait(50)

        def items(item):
            yield item
            for child in item.childItems():
                yield from items(child)

        card = next(item for item in items(window.contentItem())
                    if item.property("title") == "Dock dimensions")
        frame = next(item for item in card.childItems() if item.property("radius") is not None)
        # The live preview and personalization controls can put the card below
        # the fold in this deliberately short window. Scroll it into view.
        scroll = card.parentItem()
        while scroll is not None and scroll.property("contentY") is None:
            scroll = scroll.parentItem()
        check.assertIsNotNone(scroll)
        offset = card.mapToItem(scroll, QPointF()).y() - 8
        check.assertTrue(scroll.setProperty("contentY", max(0, offset)))
        # Use a solid fill so the antialiased edge has one color transition.
        check.assertTrue(QQmlProperty.write(frame, "color", "white"))
        check.assertTrue(QQmlProperty.write(frame, "border.width", 0))
        check.assertEqual(window.devicePixelRatio(), scale)

        def measure():
            QTest.qWait(50)
            grab = window.grabWindow()
            check.assertFalse(grab.isNull())
            check.assertEqual(grab.width(), window.width() * scale)
            check.assertEqual(grab.height(), window.height() * scale)
            position = frame.mapToScene(QPointF())
            return corner_radius(grab, round(position.x() * scale), round(position.y() * scale), scale)

        populated = measure()
        # An asynchronously populated group can have a frame before its rows exist.
        check.assertTrue(card.setProperty("rows", []))
        empty = measure()
        print(f"DPR {scale}: populated {populated:.2f} DIP, empty {empty:.2f} DIP", flush=True)
        check.assertAlmostEqual(populated, 8, delta=1, msg="populated Dock dimensions card")
        check.assertAlmostEqual(empty, 8, delta=1, msg="empty Dock dimensions card")
        window.close()


if __name__ == "__main__":
    check_grabs(int(sys.argv[1]))
