"""Windows state and Settings fallbacks for the island's quick controls."""

import asyncio
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import logging
import os
import sys
import winreg


_log = logging.getLogger(__name__)
_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
_THEME_VALUES = "AppsUseLightTheme", "SystemUsesLightTheme"
_RADIO_KINDS = {"wifi": "WI_FI", "bluetooth": "BLUETOOTH"}
_SETTINGS = {
    "wifi": "network-wifi",
    "bluetooth": "bluetooth",
    "dnd": "notifications" if sys.getwindowsversion().build >= 22000 else "quiethours",
    "dark": "colors",
    "night": "nightlight",
}


@dataclass(frozen=True)
class ControlState:
    enabled: bool | None = None
    opens_settings: bool = True


@dataclass(frozen=True)
class PairedDevice:
    id: str
    name: str
    container: object
    connected: bool
    battery: int | None


def paired_devices():
    from winrt.runtime import ApartmentType, init_apartment, uninit_apartment
    from winrt.system import unbox_boolean, unbox_guid, unbox_uint8
    from winrt.windows.devices.enumeration import DeviceInformation, DeviceInformationKind

    def property_value(device, key, unbox):
        value = device.properties.get(key)
        try:
            return unbox(value) if value is not None else None
        except (TypeError, OSError):
            return None

    async def scan():
        classic = "{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}"
        le = "{bb7bb05e-5972-42b5-94fc-76eaa7084d49}"
        protocol = "System.Devices.Aep.ProtocolId"
        query = (f'({protocol}:="{classic}" OR {protocol}:="{le}") '
                 'AND System.Devices.Aep.IsPaired:=System.StructuredQueryType.Boolean#True')
        container, connected, battery = ("System.Devices.Aep.ContainerId",
                                        "System.Devices.Aep.IsConnected", "System.Devices.BatteryLife")
        found = await asyncio.wait_for(DeviceInformation.find_all_async(
            query, [container, connected, battery], DeviceInformationKind.ASSOCIATION_ENDPOINT), 8)
        devices = {}
        for dev in found:
            group = property_value(dev, container, unbox_guid)
            key = str(group) if group and group.int else dev.id
            old = devices.get(key)
            level = property_value(dev, battery, unbox_uint8)
            devices[key] = PairedDevice(key, dev.name or (old.name if old else "Bluetooth device"),
                                        group if group and group.int else None,
                                        bool(property_value(dev, connected, unbox_boolean) or old and old.connected),
                                        level if level is not None and level <= 100 else old.battery if old else None)
        return sorted(devices.values(), key=lambda device: (device.name.casefold(), device.id))

    init_apartment(ApartmentType.MULTI_THREADED)
    try:
        return asyncio.run(scan())
    finally:
        uninit_apartment()


def set_device_connected(device, connected):
    from bluetooth_audio import request_connection
    return request_connection(device.container, connected)


def open_settings(control):
    os.startfile("ms-settings:" + _SETTINGS[control])


def _read_theme(key):
    values = tuple(winreg.QueryValueEx(key, name) for name in _THEME_VALUES)
    if any(kind != winreg.REG_DWORD or value not in (0, 1) for value, kind in values):
        raise OSError("Unexpected Windows theme setting")
    return tuple(value for value, _ in values)


def dark_mode():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE) as key:
            apps, system = _read_theme(key)
    except OSError:
        return ControlState()
    enabled = not bool(apps) if apps == system else None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE, 0, winreg.KEY_SET_VALUE):
            return ControlState(enabled, False)
    except OSError:
        return ControlState(enabled)


def _broadcast_theme():
    notify = ctypes.windll.user32.SendMessageTimeoutW
    notify.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPCWSTR,
                       wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t))
    notify.restype = ctypes.c_ssize_t
    notify(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 0x0002, 100, None)


def set_dark_mode(enabled):
    target = int(not enabled)
    changed = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE, 0,
                            winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
            previous = _read_theme(key)
            try:
                for name, value in zip(_THEME_VALUES, previous):
                    if value != target:
                        winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, target)
                        changed.append((name, value))
            except OSError:
                for name, value in reversed(changed):
                    try:
                        winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)
                    except OSError:
                        _log.exception("Could not restore Windows theme value %s", name)
                raise
    except OSError:
        return False
    if changed:
        _broadcast_theme()
    return True


class SystemControls:
    """Request consent on the UI thread and perform Windows I/O on one worker."""

    def __init__(self):
        self.access_request = None
        self.allowed = False
        self.last_radios = {}

    def request_radio_access(self):
        try:
            from winrt.runtime import ApartmentType, init_apartment, uninit_apartment
            from winrt.windows.devices.radios import Radio

            init_apartment(ApartmentType.SINGLE_THREADED)
            try:
                return Radio.request_access_async()
            finally:
                uninit_apartment()
        except (ImportError, OSError):
            return None

    def read(self):
        states = {key: ControlState() for key in _SETTINGS}
        states["dark"] = dark_mode()
        states.update(self._run_radios(self._read_radios, {}))
        return states

    def set_enabled(self, control, enabled):
        if control == "dark":
            return set_dark_mode(enabled)
        if control in _RADIO_KINDS:
            return self._run_radios(lambda: asyncio.wait_for(self._set_radios(control, enabled), .85), False)
        # Focus sessions do not expose the Do Not Disturb switch. Night light's
        # implementation details also vary across Windows versions.
        return False

    @staticmethod
    def _run_radios(work, fallback):
        try:
            from winrt.runtime import ApartmentType, init_apartment, uninit_apartment

            init_apartment(ApartmentType.MULTI_THREADED)
            try:
                return asyncio.run(work())
            finally:
                uninit_apartment()
        except (ImportError, OSError, TimeoutError):
            return fallback

    async def _radios(self):
        from winrt.windows.devices.radios import Radio, RadioAccessStatus, RadioKind

        if self.access_request is not None:
            request, self.access_request = self.access_request, None
            self.allowed = False
            try:
                self.allowed = await asyncio.wait_for(request, 2) == RadioAccessStatus.ALLOWED
            except (OSError, TimeoutError):
                pass
        radios = await asyncio.wait_for(Radio.get_radios_async(), 0.8)
        return {key: [radio for radio in radios if radio.kind == getattr(RadioKind, kind)]
                for key, kind in _RADIO_KINDS.items()}

    @staticmethod
    def _radio_state(radios, allowed):
        from winrt.windows.devices.radios import RadioState

        states = {r.state for r in radios}
        if not states:
            return ControlState()
        active = True if RadioState.ON in states else None if RadioState.UNKNOWN in states else False
        return ControlState(active, not (allowed and states <= {RadioState.ON, RadioState.OFF}))

    async def _read_radios(self):
        self.last_radios = {}
        self.last_radios = await self._radios()
        return {key: self._radio_state(radios, self.allowed) for key, radios in self.last_radios.items()}

    async def _set_radios(self, control, enabled):
        from winrt.windows.devices.radios import RadioAccessStatus, RadioState

        radios = (self.last_radios or await self._radios())[control]
        if self._radio_state(radios, self.allowed).opens_settings:
            return False
        target = RadioState.ON if enabled else RadioState.OFF
        writes = [radio.set_state_async(target) for radio in radios if radio.state != target]
        results = await asyncio.gather(*writes)
        return all(status == RadioAccessStatus.ALLOWED for status in results)
