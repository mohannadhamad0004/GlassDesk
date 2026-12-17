from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "Windows devices")
class BluetoothTests(unittest.TestCase):
    def test_popup_follows_observed_state_including_external_disconnect(self):
        from island_panels.bluetooth import create
        from system_controls import PairedDevice
        host = Mock()
        panel = create(host)
        headphones = PairedDevice("id", "Headphones", None, False, 0)
        panel.received([headphones])
        host.show.assert_not_called()
        panel.received([PairedDevice("id", "Headphones", None, True, 72)])
        host.show.assert_called_once_with("bluetooth-notice")
        self.assertEqual(panel.notice.text, "Headphones connected")
        panel.received([headphones])
        self.assertEqual(panel.notice.text, "Headphones disconnected")
        self.assertEqual(host.show.call_count, 2)

    def test_unsupported_driver_opens_bluetooth_settings(self):
        from island_panels.bluetooth import create
        from system_controls import PairedDevice
        panel = create(Mock())
        panel.refresh = Mock()
        device = PairedDevice("1", "Device", None, False, None)
        with patch("system_controls.open_settings") as settings:
            panel.requested(device, False)
            settings.assert_called_once_with("bluetooth")
        self.assertIn("Windows", panel.message)
