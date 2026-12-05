"""Export shelf paths through the Windows OLE drag-and-drop protocol."""

from contextlib import ExitStack
import ctypes as C
from ctypes import wintypes as W
from struct import pack
from uuid import UUID

import v08_native as native


CF_HDROP = 15
TYMED_HGLOBAL = 1
DROPEFFECT_COPY = 1
MK_LBUTTON = 1
DRAGDROP_S_DROP = 0x00040100
DRAGDROP_S_CANCEL = 0x00040101
DRAGDROP_S_USEDEFAULTCURSORS = 0x00040102

_ole, _kernel = C.windll.ole32, C.windll.kernel32
_ptr = C.c_void_p
_result = W.LONG
_initialize = native.bind(_ole, "OleInitialize", _result, _ptr)
_uninitialize = native.bind(_ole, "OleUninitialize", None)
_free_pidl = native.bind(_ole, "CoTaskMemFree", None, _ptr)
_parse_path = native.bind(native.shell, "SHParseDisplayName", _result,
                          W.LPCWSTR, _ptr, C.POINTER(_ptr), W.DWORD, _ptr)
_create_shell_data = native.bind(native.shell, "CIDLData_CreateFromIDArray", _result,
                                 _ptr, W.UINT, C.POINTER(_ptr), C.POINTER(_ptr))
_global_alloc = native.bind(_kernel, "GlobalAlloc", _ptr, W.UINT, C.c_size_t)
_global_lock = native.bind(_kernel, "GlobalLock", _ptr, _ptr)
_global_unlock = native.bind(_kernel, "GlobalUnlock", W.BOOL, _ptr)
_global_free = native.bind(_kernel, "GlobalFree", _ptr, _ptr)
_get_capture = native.bind(native.user, "GetCapture", W.HWND)
_key_state = native.bind(native.user, "GetAsyncKeyState", C.c_short, C.c_int)
_system_metric = native.bind(native.user, "GetSystemMetrics", C.c_int, C.c_int)
_do_drag_drop = native.bind(_ole, "DoDragDrop", _result, _ptr, _ptr,
                            W.DWORD, C.POINTER(W.DWORD))


class _FormatEtc(C.Structure):
    _fields_ = [("format", W.WORD), ("device", _ptr), ("aspect", W.DWORD),
                ("index", W.LONG), ("medium", W.DWORD)]


class _StorageMedium(C.Structure):
    _fields_ = [("kind", W.DWORD), ("handle", _ptr), ("release", _ptr)]


def _check(hr, operation):
    if hr < 0:
        raise OSError(f"{operation} failed (0x{hr & 0xFFFFFFFF:08X})")
    return hr


def _release_data(data):
    native.com_call(data, 2, W.ULONG)(data)  # IUnknown::Release


def _set_hdrop(data, paths):
    # DROPFILES followed by a double-NUL-terminated UTF-16LE path list.
    header = pack("<Iiiii", 20, 0, 0, 0, 1)
    payload = header + ("\0".join(paths) + "\0\0").encode("utf-16-le", "surrogatepass")
    handle = _global_alloc(2, len(payload))  # GMEM_MOVEABLE
    if not handle:
        raise C.WinError()
    try:
        address = _global_lock(handle)
        if not address:
            raise C.WinError()
        try:
            C.memmove(address, payload, len(payload))
        finally:
            _global_unlock(handle)
        format_ = _FormatEtc(CF_HDROP, None, 1, -1, TYMED_HGLOBAL)
        medium = _StorageMedium(TYMED_HGLOBAL, handle, None)
        set_data = native.com_call(data, 7, _result, C.POINTER(_FormatEtc),
                                   C.POINTER(_StorageMedium), W.BOOL)
        _check(set_data(data, C.byref(format_), C.byref(medium), True), "IDataObject::SetData")
        handle = None  # The data object owns the HGLOBAL after SetData succeeds.
    finally:
        if handle:
            _global_free(handle)


def _file_data_object(paths):
    """Create an IDataObject with CIDA and exact CF_HDROP paths. The caller releases it."""
    with ExitStack() as allocations:
        pidls = (_ptr * len(paths))()
        for index, path in enumerate(paths):
            pidl = _ptr()
            _check(_parse_path(path, None, C.byref(pidl), 0, None), "SHParseDisplayName")
            allocations.callback(_free_pidl, pidl)
            pidls[index] = pidl.value
        data = _ptr()
        # Pass the desktop's empty PIDL explicitly so the Shell publishes CIDA.
        desktop = W.WORD(0)
        _check(_create_shell_data(C.byref(desktop), len(paths), pidls, C.byref(data)),
               "CIDLData_CreateFromIDArray")
        try:
            _set_hdrop(data, paths)
        except BaseException:
            _release_data(data)
            raise
    return data


class _DropSource:
    """IDropSource callbacks use only OLE's inputs and keep no UI references."""

    _interfaces = {UUID(value).bytes_le for value in (
        "00000000-0000-0000-c000-000000000046",  # IUnknown
        "00000121-0000-0000-c000-000000000046",  # IDropSource
    )}

    def __init__(self):
        self.refs = 1
        self.callbacks = (
            C.WINFUNCTYPE(_result, _ptr, _ptr, C.POINTER(_ptr))(self.query_interface),
            C.WINFUNCTYPE(W.ULONG, _ptr)(self.add_ref),
            C.WINFUNCTYPE(W.ULONG, _ptr)(self.release),
            C.WINFUNCTYPE(_result, _ptr, W.BOOL, W.DWORD)(self.query_continue_drag),
            C.WINFUNCTYPE(_result, _ptr, W.DWORD)(self.give_feedback),
        )
        self.vtable = (_ptr * len(self.callbacks))(*(C.cast(cb, _ptr) for cb in self.callbacks))
        self.interface = C.pointer(C.cast(self.vtable, _ptr))

    def query_interface(self, this, guid, out):
        if not out:
            return -2147467261  # E_POINTER
        out[0] = None
        if not guid or C.string_at(guid, 16) not in self._interfaces:
            return -2147467262  # E_NOINTERFACE
        out[0] = this
        self.add_ref(this)
        return 0

    def add_ref(self, _this):
        self.refs += 1
        return self.refs

    def release(self, _this):
        self.refs -= 1
        return self.refs

    @staticmethod
    def query_continue_drag(_this, escape, keys):
        if escape:
            return DRAGDROP_S_CANCEL
        return 0 if keys & MK_LBUTTON else DRAGDROP_S_DROP

    @staticmethod
    def give_feedback(_this, _effect):
        return DRAGDROP_S_USEDEFAULTCURSORS


def _has_pressed_capture(hwnd):
    # GetAsyncKeyState reads physical buttons. The surface uses logical left.
    button = 2 if _system_metric(23) else 1  # SM_SWAPBUTTON
    return _get_capture() == hwnd and bool(_key_state(button) & 0x8000)


def start_drag(paths, hwnd):
    """Start a copy-only drag on the UI thread while the source has mouse capture."""
    paths = tuple(paths)
    if not paths or not hwnd or not _has_pressed_capture(hwnd):
        return False
    _check(_initialize(None), "OleInitialize")
    try:
        data = _file_data_object(paths)
        try:
            if not _has_pressed_capture(hwnd):
                return False
            source = _DropSource()
            effect = W.DWORD()
            native.release()
            result = _check(_do_drag_drop(data, source.interface, DROPEFFECT_COPY, C.byref(effect)),
                            "DoDragDrop")
            return result == DRAGDROP_S_DROP and effect.value == DROPEFFECT_COPY
        finally:
            _release_data(data)
    finally:
        _uninitialize()
