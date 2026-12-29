"""Exercise island Wi-Fi discovery and switching without changing the test machine's network."""

import asyncio
from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    import wifi_networks as wlan
    from island_panels import toggles, wifi


@unittest.skipUnless(sys.platform == "win32", "Windows Wi-Fi panel")
class WifiTests(unittest.TestCase):
    def setUp(self):
        self.saved = wlan.Network("Office", 75, "Corporate wireless", False, bytes(16), b"Office")

    def test_winrt_scans_before_reading_signal(self):
        radio = SimpleNamespace(scan_async=AsyncMock(), network_report=SimpleNamespace(
            available_networks=[SimpleNamespace(ssid="Office", network_rssi_in_decibel_milliwatts=-65),
                                SimpleNamespace(ssid="")]))
        adapter = SimpleNamespace(request_access_async=AsyncMock(return_value=1),
                                  find_all_adapters_async=AsyncMock(return_value=[radio]))
        projection = SimpleNamespace(WiFiAccessStatus=SimpleNamespace(ALLOWED=1), WiFiAdapter=adapter)
        with patch.dict(sys.modules, {"winrt.windows.devices.wifi": projection}):
            self.assertEqual(asyncio.run(wlan._scan_adapters()), [wlan.Network("Office", 70)])
        radio.scan_async.assert_awaited_once()

    def test_netsh_fallback_merges_access_points_and_preserves_windows_profile(self):
        report = """
SSID 1 : Guest: 5G
    BSSID 1 : 00:00:00:00:00:01
       Signalstärke : 33 %
    BSSID 2 : 00:00:00:00:00:02
       Signalstärke : 87 %
SSID 2 : Office
       Signal : 90%
SSID 3 :
       Signal : 80%
"""
        online = replace(self.saved, connected=True)
        with patch.object(wlan, "_winrt_scan", side_effect=PermissionError), \
             patch.object(wlan.subprocess, "run", return_value=SimpleNamespace(stdout=report)) as run, \
             patch.object(wlan, "_available", return_value=[self.saved, online]):
            self.assertEqual(wlan.scan(), [online, wlan.Network("Guest: 5G", 87)])
        self.assertEqual(run.call_args.args[0], ["netsh.exe", "wlan", "show", "networks", "mode=bssid"])

    def test_saved_profiles_still_available_when_both_scanners_fail(self):
        with patch.object(wlan, "_winrt_scan", side_effect=ImportError), \
             patch.object(wlan, "_netsh_scan", side_effect=FileNotFoundError), \
             patch.object(wlan, "_available", return_value=[self.saved]):
            self.assertEqual(wlan.scan(), [self.saved])

    def test_native_inventory_copies_profile_ssid_and_adapter_before_freeing_lists(self):
        import ctypes
        from ctypes import wintypes

        def listing(record):
            class List(ctypes.Structure):
                _fields_ = [("count", wintypes.DWORD), ("index", wintypes.DWORD),
                            ("record", type(record))]
            buffer = List(1, 0, record)
            def read(*args):
                args[-1]._obj.value = ctypes.addressof(buffer)
                return 0
            return read

        adapter = wlan._Interface()
        adapter.guid[:] = bytes(range(16))
        record = wlan._AvailableNetwork()
        record.profile, record.flags, record.quality, record.bss_type = "Home profile", 3, 88, 1
        raw = "Café".encode()
        record.ssid.length = len(raw)
        record.ssid.data[:len(raw)] = raw
        with patch.object(wlan.C.windll, "wlanapi") as api:
            api.WlanOpenHandle.return_value = 0
            api.WlanEnumInterfaces.side_effect = listing(adapter)
            api.WlanGetAvailableNetworkList.side_effect = listing(record)
            self.assertEqual(wlan._available(), [
                wlan.Network("Café", 88, "Home profile", True, bytes(range(16)), raw)])
            self.assertEqual(api.WlanFreeMemory.call_count, 2)
            api.WlanCloseHandle.assert_called_once()

    def test_saved_profile_request_waits_for_selected_ssid_on_selected_adapter(self):
        api = Mock()
        def request(handle, guid, params, reserved):
            self.assertEqual(bytes(guid._obj), self.saved.interface)
            self.assertEqual(params._obj.profile, "Corporate wireless")
            ssid = params._obj.ssid.contents
            self.assertEqual(bytes(ssid.data[:ssid.length]), b"Office")
            return 0

        api.WlanConnect.side_effect = request
        client = self.enterContext(patch.object(wlan, "_client"))
        client.return_value.__enter__.return_value = api, 1
        online = replace(self.saved, connected=True)
        observations = [[replace(online, interface=bytes(range(16)))], [online]]
        with patch.object(wlan, "_available", side_effect=observations), patch.object(wlan.time, "sleep") as sleep:
            self.assertTrue(wlan.connect(self.saved))
            sleep.assert_called_once()
        with self.assertRaises(ValueError):
            wlan.connect(wlan.Network("New", 60))
        api.WlanConnect.assert_called_once()

    def test_quick_link_scan_select_and_password_handoff(self):
        host = Mock()
        host.current.return_value = "wifi"
        panel = wifi.create(host)
        host._panels = {panel.id: panel}
        host.desktop.cfg = {}
        self.assertTrue(toggles.TogglesPanel._available(SimpleNamespace(host=host), "wifi"))
        factory = self.enterContext(patch.object(wifi, "Worker"))
        worker = factory.return_value
        guest = wlan.Network("Guest", 63)
        scan = self.enterContext(patch.object(wlan, "scan", return_value=[self.saved, guest]))
        connect = self.enterContext(patch.object(wlan, "connect", return_value=True))
        launch = self.enterContext(patch.object(wlan.os, "startfile"))
        self.addCleanup(panel.close)

        def deliver():
            work, done = worker.submit.call_args.args
            done(work())

        panel.on_show(host)
        scan.assert_not_called()
        deliver()
        self.assertEqual(panel.networks, [self.saved, guest])
        canvas = Mock()
        with patch.object(wifi, "content_ink", return_value=(255, 255, 255, 1)):
            panel.paint(host, canvas)
        self.assertIn("75%", [call.args[4] for call in canvas.text.call_args_list])
        actions = {call.args[5]: call.args[6] for call in host.desktop.button.call_args_list}
        actions["Connect"]()
        actions["Connect"]()
        self.assertEqual(worker.submit.call_count, 2)
        connect.assert_not_called()
        deliver()
        connect.assert_called_once_with(self.saved)
        scan.return_value = [replace(self.saved, connected=True), guest]
        deliver()
        self.assertTrue(panel.networks[0].connected)
        actions["Open in Windows"]()
        launch.assert_called_once_with("ms-availablenetworks:")
        host.hide.assert_called_once_with(panel.id)

    def test_unavailable_scan_and_failed_association_are_visible(self):
        host = Mock()
        host.current.return_value = "wifi"
        panel = wifi.create(host)
        panel.worker = Mock()
        panel._received("", PermissionError())
        self.assertIn("unavailable", panel.message)
        panel._connected(False)
        _, done = panel.worker.submit.call_args.args
        done([self.saved])
        self.assertFalse(panel.networks[0].connected)
        self.assertIn("unconfirmed", panel.message)
