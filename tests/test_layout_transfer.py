from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from settings_qt.store import SettingsStore
import v09_settings


class LayoutTransferTests(unittest.TestCase):
    def test_round_trip_every_element_and_reject_invalid_profile(self):
        with TemporaryDirectory() as tmp, patch("settings_qt.store.broadcast_settings_changed"):
            path = Path(tmp) / "export.json"
            store = SettingsStore(Path(tmp) / "active.json")
            store.update(lambda values: {**values, **dict.fromkeys(v09_settings.ELEMENTS, False),
                                         "island_size": 145, "dock_align": "end"})
            expected = store.read()
            store.transfer(path, True)
            store.update(lambda _: {})
            store.transfer(path, False)
            self.assertEqual(store.read(), expected)
            path.write_text("[]")
            with self.assertRaises(ValueError):
                store.transfer(path, False)
            self.assertEqual(store.read(), expected)
