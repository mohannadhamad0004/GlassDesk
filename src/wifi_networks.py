"""Nearby Windows WLAN networks and connections using existing Windows profiles."""

import asyncio
from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
import os
import re
import subprocess
import time


@dataclass(frozen=True)
class Network:
    ssid: str
    strength: int | None
    profile: str = ""
    connected: bool = False
    interface: bytes = b""
    raw_ssid: bytes = b""
    bss_type: int = 1


class _SSID(C.Structure):
    _fields_ = [("length", W.DWORD), ("data", C.c_ubyte * 32)]


class _Interface(C.Structure):
    _fields_ = [("guid", C.c_ubyte * 16), ("description", W.WCHAR * 256), ("state", W.DWORD)]


class _AvailableNetwork(C.Structure):
    _fields_ = [
        ("profile", W.WCHAR * 256), ("ssid", _SSID), ("bss_type", W.DWORD),
        ("bss_count", W.DWORD), ("connectable", W.BOOL), ("reason", W.DWORD),
        ("phy_count", W.DWORD), ("phy_types", W.DWORD * 8), ("more_types", W.BOOL),
        ("quality", W.DWORD), ("secure", W.BOOL), ("auth", W.DWORD),
        ("cipher", W.DWORD), ("flags", W.DWORD), ("reserved", W.DWORD),
    ]


class _Connection(C.Structure):
    _fields_ = [("mode", W.DWORD), ("profile", W.LPCWSTR), ("ssid", C.POINTER(_SSID)),
                ("bssids", C.c_void_p), ("bss_type", W.DWORD), ("flags", W.DWORD)]


def _check(status):
    if status:
        raise C.WinError(status)


@contextmanager
def _client():
    api = C.windll.wlanapi
    handle, version = W.HANDLE(), W.DWORD()
    _check(api.WlanOpenHandle(2, None, C.byref(version), C.byref(handle)))
    try:
        yield api, handle
    finally:
        api.WlanCloseHandle(handle, None)


def _items(function, struct, *args):
    # Both WLAN lists have a two-DWORD header and an inline array owned by wlanapi.
    pointer = C.c_void_p()
    _check(function(*args, C.byref(pointer)))
    try:
        count = W.DWORD.from_address(pointer.value).value
        return (struct * count).from_buffer_copy(C.string_at(
            pointer.value + 2 * C.sizeof(W.DWORD), count * C.sizeof(struct)))
    finally:
        C.windll.wlanapi.WlanFreeMemory(pointer)


def _available():
    rows = []
    with _client() as (api, handle):
        interfaces = _items(api.WlanEnumInterfaces, _Interface, handle, None)
        for interface in interfaces:
            # The profile name and connected flag refer to this specific adapter and SSID.
            try:
                networks = _items(api.WlanGetAvailableNetworkList, _AvailableNetwork,
                                  handle, C.byref(interface.guid), 0, None)
            except OSError:
                if len(interfaces) == 1:
                    raise
                continue
            for network in networks:
                raw = bytes(network.ssid.data[:network.ssid.length])
                if raw:
                    try:
                        name = raw.decode("utf-8")
                    except UnicodeDecodeError:
                        name = "0x" + raw.hex()
                    rows.append(Network(name, network.quality, network.profile,
                                        bool(network.flags & 1), bytes(interface.guid),
                                        raw, network.bss_type))
    return rows


async def _scan_adapters():
    from winrt.windows.devices.wifi import WiFiAccessStatus, WiFiAdapter

    if await WiFiAdapter.request_access_async() != WiFiAccessStatus.ALLOWED:
        raise PermissionError("Windows denied Wi-Fi access")
    adapters = await WiFiAdapter.find_all_adapters_async()
    if not adapters:
        raise OSError("No Wi-Fi adapter")
    rows = []
    for adapter in adapters:
        await adapter.scan_async()
        for network in adapter.network_report.available_networks:
            if network.ssid:
                # Windows defines 0% as -100 dBm and 100% as -50 dBm.
                quality = round(2 * (network.network_rssi_in_decibel_milliwatts + 100))
                rows.append(Network(network.ssid, max(0, min(100, quality))))
    return rows


def _winrt_scan():
    from winrt.runtime import ApartmentType, init_apartment, uninit_apartment

    init_apartment(ApartmentType.MULTI_THREADED)
    try:
        return asyncio.run(asyncio.wait_for(_scan_adapters(), 12))
    finally:
        uninit_apartment()


def _netsh_scan():
    output = subprocess.run(
        ["netsh.exe", "wlan", "show", "networks", "mode=bssid"], check=True,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="oem", errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW, timeout=10,
    ).stdout
    # SSID/BSSID and percent signs survive localization of the surrounding labels.
    rows = []
    name, strength = "", None
    for line in output.splitlines():
        match = re.fullmatch(r"\s*SSID\s+\d+\s*: ?(.*)", line)
        if match:
            if name:
                rows.append(Network(name, strength))
            name, strength = match[1], None
        elif name and (match := re.search(r":\s*(\d{1,3})\s*%\s*$", line)):
            strength = max(strength or 0, min(100, int(match[1])))
    if name:
        rows.append(Network(name, strength))
    return rows


def scan():
    try:
        observed = _winrt_scan()
    except (ImportError, OSError, RuntimeError):
        try:
            observed = _netsh_scan()
        except (OSError, subprocess.SubprocessError):
            # WLAN may still have usable cached results when netsh is unavailable.
            observed = None
    try:
        profiles = _available()
    except OSError:
        if observed is None:
            raise
        profiles = []
    # Several access points, adapters or saved profiles can advertise the same SSID.
    # Prefer a connected row, then a usable saved profile, then the strongest signal.
    best = {}
    for row in profiles + (observed or []):
        rank = (row.connected, bool(row.profile), row.strength if row.strength is not None else -1)
        if row.ssid not in best or rank > best[row.ssid][0]:
            best[row.ssid] = rank, row
    return sorted((row for _, row in best.values()),
                  key=lambda row: (not row.connected, -(row.strength or 0), row.ssid.casefold()))


def connect(network):
    if not network.profile or not network.raw_ssid or len(network.interface) != 16:
        raise ValueError("A saved WLAN profile is required")
    ssid = _SSID(len(network.raw_ssid))
    ssid.data[:ssid.length] = network.raw_ssid
    interface = (C.c_ubyte * 16).from_buffer_copy(network.interface)
    params = _Connection(0, network.profile, C.pointer(ssid), None, network.bss_type, 0)
    with _client() as (api, handle):
        _check(api.WlanConnect(handle, C.byref(interface), C.byref(params), None))
    # WlanConnect only acknowledges submission. Wait for the adapter to confirm association.
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if any(row.connected and row.raw_ssid == network.raw_ssid
               and row.interface == network.interface for row in _available()):
            return True
        time.sleep(.4)
    return False


def open_windows_networks():
    from system_controls import open_settings

    try:
        os.startfile("ms-availablenetworks:")
    except OSError:
        open_settings("wifi")
