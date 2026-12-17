"""Connect paired audio devices through the driver's Bluetooth audio filter."""
import ctypes as C
from ctypes import wintypes as W
from uuid import UUID

from system_levels import _audio_devices, _com, _com_pointer, _guid, _invoke, _out, _ptr


class _PropertyKey(C.Structure):
    _fields_ = [("set", C.c_ubyte * 16), ("id", W.DWORD)]


class _KsProperty(C.Structure):
    _fields_ = [*_PropertyKey._fields_, ("flags", W.DWORD)]


class _PropVariant(C.Structure):
    # x64 PROPVARIANT contains an eight-byte header and a 16-byte value union.
    _fields_ = [("type", W.WORD), ("reserved", W.WORD * 3), ("value", _ptr), ("extra", _ptr)]


def _container(device):
    key = _PropertyKey(_guid("8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c"), 2)
    value = _PropVariant()
    with _com_pointer() as store:
        _invoke(device, 4, (W.DWORD, _out), 0, C.byref(store))
        _invoke(store, 5, (_ptr, _ptr), C.byref(key), C.byref(value))
        try:
            if value.type == 72 and value.value:  # VT_CLSID
                return UUID(bytes_le=C.string_at(value.value, 16))
        finally:
            C.windll.ole32.PropVariantClear(C.byref(value))


def _send(devices, endpoint, container, connect):
    with _com_pointer() as topology, _com_pointer() as connector, _com_pointer() as adapter:
        activate = (_ptr, W.DWORD, _ptr, _out)
        _invoke(endpoint, 3, activate, _guid("2a07407e-6497-4a18-9787-32f79bd0d98f"),
                1, None, C.byref(topology))
        _invoke(topology, 4, (W.UINT, _out), 0, C.byref(connector))
        adapter_id = C.c_wchar_p()
        _invoke(connector, 10, (C.POINTER(C.c_wchar_p),), C.byref(adapter_id))
        try:
            _invoke(devices, 5, (W.LPCWSTR, _out), adapter_id, C.byref(adapter))
        finally:
            C.windll.ole32.CoTaskMemFree(adapter_id)
        if _container(endpoint) != container and _container(adapter) != container:
            return False
        with _com_pointer() as control:
            _invoke(adapter, 3, activate, _guid("28f54685-06fd-11d2-b27a-00a0c9223196"),
                    1, None, C.byref(control))
            prop = _KsProperty(_guid("7fa06c40-b8f6-4c7e-8556-e8c33a12e54d"), int(not connect), 1)
            length = W.ULONG()
            _invoke(control, 3, (_ptr, W.ULONG, _ptr, W.ULONG, C.POINTER(W.ULONG)),
                    C.byref(prop), C.sizeof(prop), None, 0, C.byref(length))
            return True


def request_connection(container, connect):
    if not container:
        return False
    container = UUID(str(container))
    sent = False
    with _com(), _audio_devices() as devices, _com_pointer() as endpoints:
        # Both render and capture, including unplugged hands-free endpoints.
        _invoke(devices, 3, (C.c_int, W.DWORD, _out), 2, 15, C.byref(endpoints))
        count = W.UINT()
        _invoke(endpoints, 3, (C.POINTER(W.UINT),), C.byref(count))
        for i in range(count.value):
            with _com_pointer() as endpoint:
                try:
                    _invoke(endpoints, 4, (W.UINT, _out), i, C.byref(endpoint))
                    sent |= _send(devices, endpoint, container, connect)
                except OSError:
                    continue  # A disabled endpoint or unsupported driver.
    return sent
