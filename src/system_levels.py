"""Windows endpoint volume and internal-panel brightness for the island."""

from collections import deque
from contextlib import ExitStack, contextmanager
import ctypes as C
from ctypes import wintypes as W
from functools import partial
import logging
from queue import SimpleQueue
from threading import Event, Lock, Thread
from time import monotonic
from uuid import UUID


_log = logging.getLogger(__name__)
_ptr = C.c_void_p
_out = C.POINTER(_ptr)
_long = C.c_long
_ole = C.OleDLL("ole32")
_automation = C.OleDLL("oleaut32")
# CoInitializeEx needs its raw result: an existing STA is usable as-is.
_ole_raw = C.WinDLL("ole32")
_initialize = _ole_raw.CoInitializeEx
_initialize.argtypes = [_ptr, W.DWORD]
_initialize.restype = _long
_uninitialize = _ole_raw.CoUninitialize
_uninitialize.argtypes = []
_uninitialize.restype = None
_render, _multimedia = 0, 1


def _guid(text):
    return (C.c_ubyte * 16).from_buffer_copy(UUID(text).bytes_le)


def _check(result):
    if result < 0:
        raise C.WinError(result)


def _method(interface, slot, *parameters, returns=_long):
    vtable = C.cast(interface, C.POINTER(C.POINTER(_ptr)))[0]
    return partial(C.WINFUNCTYPE(returns, _ptr, *parameters)(vtable[slot]), interface)


def _invoke(interface, slot, parameters, *arguments):
    result = _method(interface, slot, *parameters)(*arguments)
    _check(result)
    return result


@contextmanager
def _com():
    result = _initialize(None, 0)  # COINIT_MULTITHREADED
    if result & 0xffffffff != 0x80010106:  # RPC_E_CHANGED_MODE
        _check(result)
    try:
        yield
    finally:
        if result >= 0:
            _uninitialize()


@contextmanager
def _com_pointer():
    pointer = _ptr()
    try:
        yield pointer
    finally:
        if pointer:
            _method(pointer, 2, returns=W.ULONG)()  # IUnknown::Release


@contextmanager
def _instance(clsid, iid):
    with _com_pointer() as pointer:
        _ole.CoCreateInstance(_guid(clsid), None, 1, _guid(iid), C.byref(pointer))
        yield pointer


def _audio_devices():
    return _instance("bcde0395-e52f-467c-8e3d-c4579291692e",
                     "a95664d2-9614-4f35-a746-de8db63617e6")


@contextmanager
def _endpoint(devices):
    with _com_pointer() as device, _com_pointer() as endpoint:
        result = _method(devices, 4, C.c_int, C.c_int, _out)(
            _render, _multimedia, C.byref(device))
        if result & 0xffffffff != 0x80070490:  # ERROR_NOT_FOUND: no default
            _check(result)
            iid = _guid("5cdf2c82-841e-4546-9722-0cf74078229a")
            _invoke(device, 3, (_ptr, W.DWORD, _ptr, _out), iid, 1, None,
                    C.byref(endpoint))  # IMMDevice::Activate
        yield endpoint


def _read_volume(endpoint):
    scalar, muted = C.c_float(), W.BOOL()
    _invoke(endpoint, 9, (C.POINTER(C.c_float),), C.byref(scalar))
    _invoke(endpoint, 15, (C.POINTER(W.BOOL),), C.byref(muted))
    return scalar.value, bool(muted.value)


def volume() -> tuple[float, bool]:
    """Read the default multimedia render endpoint's master volume and mute."""
    with _com(), _audio_devices() as devices, _endpoint(devices) as endpoint:
        return _read_volume(endpoint) if endpoint else (0.0, False)


def _scalar(level):
    return max(0.0, min(float(level), 1.0))


_volume_write_lock = Lock()


def set_volume(level: float) -> None:
    started = monotonic()
    with _com(), _audio_devices() as devices, _endpoint(devices) as endpoint:
        if endpoint:
            with _volume_write_lock:
                _invoke(endpoint, 7, (C.c_float, _ptr), _scalar(level), None)
                _emit_level_input("volume", None, started)


def set_muted(muted: bool) -> None:
    with _com(), _audio_devices() as devices, _endpoint(devices) as endpoint:
        if endpoint:
            _invoke(endpoint, 14, (W.BOOL, _ptr), bool(muted), None)


class _Callback:
    """A ctypes IUnknown whose vtable stays alive until COM releases it."""

    _live = set()
    _unknown = bytes(_guid("00000000-0000-0000-c000-000000000046"))

    def __init__(self, iid, *methods):
        self.iid = bytes(_guid(iid))
        self.count = 1
        self.lock = Lock()
        self.functions = (
            C.WINFUNCTYPE(_long, _ptr, _ptr, _out)(self.query_interface),
            C.WINFUNCTYPE(W.ULONG, _ptr)(self.add_ref),
            C.WINFUNCTYPE(W.ULONG, _ptr)(self.release),
            *(C.WINFUNCTYPE(_long, _ptr, *types)(handler) for handler, types in methods),
        )
        table = (_ptr * len(self.functions))(
            *(C.cast(function, _ptr) for function in self.functions))
        self.vtable = C.pointer(C.cast(table, C.POINTER(_ptr)))
        self.pointer = C.cast(self.vtable, _ptr)
        self._live.add(self)

    def query_interface(self, this, iid, result):
        if not result:
            return -2147467261  # E_POINTER
        result[0] = None
        if C.string_at(iid, 16) not in (self.iid, self._unknown):
            return -2147467262  # E_NOINTERFACE
        self.add_ref(this)
        result[0] = this
        return 0

    def add_ref(self, _this):
        with self.lock:
            self.count += 1
            return self.count

    def release(self, _this):
        with self.lock:
            self.count -= 1
            if not self.count:
                self._live.remove(self)
            return self.count


@contextmanager
def _registered(interface, register, unregister, listener):
    try:
        _invoke(interface, register, (_ptr,), listener.pointer)
        try:
            yield
        finally:
            _invoke(interface, unregister, (_ptr,), listener.pointer)
    finally:
        listener.release(None)


class _PropertyKey(C.Structure):
    _fields_ = [("format_id", W.DWORD * 4), ("property_id", W.DWORD)]


class _VolumeNotification(C.Structure):
    _fields_ = [("context", C.c_ubyte * 16), ("muted", W.BOOL), ("level", C.c_float)]


def _ignore(*_args):
    return 0


def _default_changes(devices, changed):
    def on_default_changed(_this, flow, role, _id):
        if (flow, role) == (_render, _multimedia):
            changed()
        return 0

    # IMMNotificationClient methods in vtable order.
    listener = _Callback(
        "7991eec9-7e89-4d85-8390-6c703cec60c0",
        (_ignore, (W.LPCWSTR, W.DWORD)),
        (_ignore, (W.LPCWSTR,)),
        (_ignore, (W.LPCWSTR,)),
        (on_default_changed, (C.c_int, C.c_int, W.LPCWSTR)),
        (_ignore, (W.LPCWSTR, _PropertyKey)),
    )
    return _registered(devices, 6, 7, listener)


def _volume_changes(endpoint, changed):
    def on_notify(_this, data):
        if data:
            notification = data.contents
            changed(notification.level, bool(notification.muted))
        return 0

    listener = _Callback("657804fa-d6ad-4496-8a60-352752af4f89",
                         (on_notify, (C.POINTER(_VolumeNotification),)))
    return _registered(endpoint, 3, 4, listener)


def _watch_audio(emit, stopped, jobs):
    """Rebind outside the native callback and discard events for old endpoints."""
    def report(level, muted):
        # Deliver a local slider commit before its endpoint readback.
        with _volume_write_lock:
            emit("volume", level, muted)

    rebind = object()
    with _com(), _audio_devices() as devices, _default_changes(devices, lambda: jobs.put(rebind)):
        report_current = False
        while not stopped.is_set():
            token = object()
            with ExitStack() as binding:
                endpoint = None
                try:
                    endpoint = binding.enter_context(_endpoint(devices))
                    if endpoint:
                        def on_change(level, muted, token=token):
                            jobs.put((token, level, muted))

                        binding.enter_context(_volume_changes(endpoint, on_change))
                        if report_current:
                            report(*_read_volume(endpoint))
                except OSError:
                    _log.debug("Could not bind to the default audio endpoint", exc_info=True)
                while not stopped.is_set():
                    event = jobs.get()
                    if event is rebind or event is None:
                        break
                    if callable(event):
                        if endpoint and not stopped.is_set():
                            try:
                                event(*_read_volume(endpoint))
                            except OSError:
                                _log.debug("Could not sample the initial volume", exc_info=True)
                        continue
                    source, level, muted = event
                    if source is token and not stopped.is_set():
                        report(level, muted)
            report_current = True


# WMI uses BSTRs and VARIANTs, including the underlying 16-byte x64 record union.
_automation_raw = C.WinDLL("oleaut32")
_alloc_string = _automation_raw.SysAllocString
_alloc_string.argtypes = [W.LPCWSTR]
_alloc_string.restype = _ptr
_free_string = _automation_raw.SysFreeString
_free_string.argtypes = [_ptr]
_free_string.restype = None


@contextmanager
def _bstr(value):
    pointer = _alloc_string(value)
    if not pointer:
        raise MemoryError("Could not allocate a BSTR")
    try:
        yield pointer
    finally:
        _free_string(pointer)


class _VariantValue(C.Union):
    _fields_ = [("string", _ptr), ("integer", _long), ("byte", C.c_ubyte),
                ("boolean", C.c_short), ("record", _ptr * 2)]


class _Variant(C.Structure):
    _fields_ = [("type", C.c_ushort), ("reserved", C.c_ushort * 3), ("value", _VariantValue)]


_VT_I4, _VT_BSTR, _VT_BOOL, _VT_UI1, _VT_UI4 = 3, 8, 11, 17, 19
_WBEM_TIMED_OUT = 0x40004


def _property(obj, name):
    value = _Variant()
    try:
        _invoke(obj, 4, (W.LPCWSTR, _long, C.POINTER(_Variant), _ptr, _ptr),
                name, 0, C.byref(value), None, None)
        if value.type == _VT_BSTR:
            return C.wstring_at(value.value.string) if value.value.string else ""
        if value.type == _VT_BOOL:
            return bool(value.value.boolean)
        if value.type == _VT_UI1:
            return value.value.byte
        if value.type in (_VT_I4, _VT_UI4):
            return value.value.integer
        return None
    finally:
        _automation.VariantClear(C.byref(value))


@contextmanager
def _wmi():
    with (_instance("4590f811-1d3a-11d0-891f-00aa004b2e24",
                    "dc12a687-737f-11cf-884d-00aa004b2e24") as locator,
          _com_pointer() as service, _bstr(r"root\wmi") as namespace):
        # IWbemLocator::ConnectServer, with WBEM_FLAG_CONNECT_USE_MAX_WAIT.
        _invoke(locator, 3, (_ptr, _ptr, _ptr, _ptr, _long, _ptr, _ptr, _out),
                namespace, None, None, None, 128, None, None, C.byref(service))
        # WINNT authentication, CALL level, IMPERSONATE on the local WMI proxy.
        _ole.CoSetProxyBlanket(service, 10, 0, None, 3, 3, None, 0)
        yield service


@contextmanager
def _wmi_query(service, query, *, events=False):
    with _bstr("WQL") as language, _bstr(query) as statement, _com_pointer() as rows:
        # IWbemServices::ExecQuery / ExecNotificationQuery; forward-only, semisynchronous.
        _invoke(service, 22 if events else 20, (_ptr, _ptr, _long, _ptr, _out),
                language, statement, 0x30, None, C.byref(rows))
        yield rows


def _wmi_next(rows, obj, timeout):
    count = W.ULONG()
    result = _invoke(rows, 4, (_long, W.ULONG, _out, C.POINTER(W.ULONG)),
                     timeout, 1, C.byref(obj), C.byref(count))
    return result, count.value


def _wmi_rows(service, query, *properties):
    data = []
    with _wmi_query(service, query) as rows:
        while True:
            with _com_pointer() as obj:
                result, count = _wmi_next(rows, obj, 2000)
                if not count:
                    if result == _WBEM_TIMED_OUT:
                        raise TimeoutError("Timed out reading WMI monitor data")
                    return data
                data.append(tuple(_property(obj, name) for name in properties))


class _DisplayDevice(C.Structure):
    _fields_ = [("size", W.DWORD), ("name", W.WCHAR * 32), ("description", W.WCHAR * 128),
                ("flags", W.DWORD), ("id", W.WCHAR * 128), ("key", W.WCHAR * 128)]


def _primary_monitor():
    """Return the PnP path of the Windows primary display's monitor."""
    enum = C.WinDLL("user32").EnumDisplayDevicesW
    enum.argtypes = [W.LPCWSTR, W.DWORD, C.POINTER(_DisplayDevice), W.DWORD]
    enum.restype = W.BOOL
    adapter = _DisplayDevice(size=C.sizeof(_DisplayDevice))
    index = 0
    while enum(None, index, C.byref(adapter), 0):
        if adapter.flags & 4:  # DISPLAY_DEVICE_PRIMARY_DEVICE
            monitor = _DisplayDevice(size=C.sizeof(_DisplayDevice))
            if enum(adapter.name, 0, C.byref(monitor), 1):  # EDD_GET_DEVICE_INTERFACE_NAME
                return monitor.id[4:].split("#{", 1)[0].replace("#", "\\").casefold()
            break
        index += 1
    return ""


def _active_monitor(service):
    connections = _wmi_rows(service, "SELECT * FROM WmiMonitorConnectionParams WHERE Active = TRUE",
                            "InstanceName", "VideoOutputTechnology")
    # LVDS, embedded DisplayPort/UDI, and the generic INTERNAL connector.
    internal = {name for name, connector in connections
                if connector is not None and (connector & 0xffffffff) in (6, 11, 13, 0x80000000)}
    if not internal:
        return None
    levels = _wmi_rows(service, "SELECT * FROM WmiMonitorBrightness WHERE Active = TRUE",
                       "InstanceName", "CurrentBrightness")
    candidates = sorted((name, pct) for name, pct in levels if name in internal and pct is not None)
    if len(candidates) > 1 and (primary := _primary_monitor()):
        for name, pct in candidates:
            if name.casefold().startswith(primary + "_"):
                return name, pct
    return candidates[0] if candidates else None


def brightness() -> float | None:
    """Read the active internal panel's brightness, if Windows exposes it."""
    try:
        with _com(), _wmi() as service:
            monitor = _active_monitor(service)
            return monitor[1] / 100 if monitor else None
    except OSError:
        _log.debug("WMI brightness is unavailable", exc_info=True)
        return None


def _write_brightness(service, path, percent):
    with (_bstr("WmiMonitorBrightnessMethods") as class_name, _bstr(path) as object_path,
          _bstr("WmiSetBrightness") as method, _com_pointer() as cls,
          _com_pointer() as signature, _com_pointer() as params, _com_pointer() as result):
        _invoke(service, 6, (_ptr, _long, _ptr, _out, _ptr),
                class_name, 0, None, C.byref(cls), None)  # GetObject
        _invoke(cls, 19, (W.LPCWSTR, _long, _out, _ptr),
                "WmiSetBrightness", 0, C.byref(signature), None)  # GetMethod
        _invoke(signature, 15, (_long, _out), 0, C.byref(params))  # SpawnInstance
        for name, variant_type, value in (("Timeout", _VT_I4, 0), ("Brightness", _VT_UI1, percent)):
            variant = _Variant(type=variant_type, value=_VariantValue(integer=value))
            _invoke(params, 5, (W.LPCWSTR, _long, C.POINTER(_Variant), _long),
                    name, 0, C.byref(variant), 0)  # Put
        status = _invoke(service, 24, (_ptr, _ptr, _long, _ptr, _ptr, _out, _ptr),
                         object_path, method, 0, None, params, C.byref(result), None)  # ExecMethod
        if result:
            return _property(result, "ReturnValue") == 0
        # Some brightness providers omit the output object after applying the change.
        return status == 0  # WBEM_S_NO_ERROR


_brightness_write_lock = Lock()


def set_brightness(level: float) -> bool:
    started = monotonic()
    percent = round(_scalar(level) * 100)
    try:
        with _com(), _wmi() as service:
            monitor = _active_monitor(service)
            if monitor:
                methods = _wmi_rows(service, "SELECT * FROM WmiMonitorBrightnessMethods",
                                    "InstanceName", "__RELPATH")
                for name, path in methods:
                    if name == monitor[0] and path:
                        with _brightness_write_lock:
                            if _write_brightness(service, path, percent):
                                _emit_level_input("brightness", percent / 100, started)
                                return True
                            return False
    except OSError:
        _log.debug("WMI could not set brightness", exc_info=True)
    return False


def _watch_brightness(emit, stopped):
    def report(percent):
        # A slider commit must reach the UI before WMI reports its value.
        with _brightness_write_lock:
            emit("brightness", percent / 100, None)

    with _com(), _wmi() as service:
        monitor = _active_monitor(service)
        previous = monitor[1] if monitor else None
        try:
            with _wmi_query(service, "SELECT * FROM WmiMonitorBrightnessEvent", events=True) as events:
                while not stopped.is_set():
                    # Wait for an event. A timeout only gives unsubscribe a chance to stop us.
                    with _com_pointer() as row:
                        result, count = _wmi_next(events, row, 1000)
                        if not count:
                            if result == _WBEM_TIMED_OUT:
                                continue
                            break
                        if not _property(row, "Active"):
                            continue
                        current = _active_monitor(service)
                        if current and current[0] == _property(row, "InstanceName"):
                            percent = _property(row, "Brightness")
                            if percent is not None:
                                previous = percent
                                report(percent)
                else:
                    return
        except OSError:
            _log.debug("WMI brightness events are unavailable", exc_info=True)
        if previous is None:
            return
        while not stopped.wait(1):
            monitor = _active_monitor(service)
            current = monitor[1] if monitor else None
            if current is not None and current != previous:
                report(current)
            previous = current


_subscriber_lock = Lock()
_subscribers = set()
_listener = None


def _emit_level_input(kind, level, started):
    with _subscriber_lock:
        for subscription in _subscribers:
            if subscription.on_level_input is not None:
                subscription.actions.put((subscription.deliver_level_input, (kind, level, started)))


def _winapi(library, name, result, *args):
    function = getattr(library, name)
    function.restype, function.argtypes = result, args
    return function


class _KeyData(C.Structure):
    _fields_ = [("vk", W.DWORD), ("scan", W.DWORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("extra", C.c_size_t)]


def _adjust_volume_key(key):
    """Apply one intercepted volume key directly to the default endpoint."""
    with _com(), _audio_devices() as devices, _endpoint(devices) as endpoint:
        if not endpoint:
            raise OSError("Default audio endpoint is unavailable")
        with _volume_write_lock:
            level, muted = _read_volume(endpoint)
            if key == 0xAD or muted:
                _invoke(endpoint, 14, (W.BOOL, _ptr), not muted, None)
            if key != 0xAD:
                _invoke(endpoint, 7, (C.c_float, _ptr), _scalar(level + _VolumeKeys.steps[key]), None)


class _VolumeKeys:
    """Consume only the three volume keys and keep Core Audio off the hook thread."""

    # Windows media keys change the endpoint scalar by two percentage points.
    steps = {0xAD: 0.0, 0xAE: -.02, 0xAF: .02}

    def __init__(self, actions, deliver, pending=None, enabled=lambda: True):
        self.actions, self.deliver = actions, deliver
        self.pending = deque() if pending is None else pending
        self.stopped = Event()
        self.installed = Event()
        self.enabled = enabled
        self.pressed = set()
        self.writes = SimpleQueue()
        self.thread_lock = Lock()
        self.thread_id = None
        self.user = C.WinDLL("user32", use_last_error=True)
        kernel = C.WinDLL("kernel32", use_last_error=True)
        self.current_thread = _winapi(kernel, "GetCurrentThreadId", W.DWORD)
        self.module = _winapi(kernel, "GetModuleHandleW", W.HMODULE, W.LPCWSTR)
        get_desktop = _winapi(self.user, "GetThreadDesktop", W.HANDLE, W.DWORD)
        self.desktop = get_desktop(self.current_thread())
        self.post = _winapi(self.user, "PostThreadMessageW", W.BOOL,
                            W.DWORD, W.UINT, W.WPARAM, W.LPARAM)
        Thread(target=self.run, daemon=True, name="GlassDesk volume keys").start()

    def observe(self, code, message, data):
        if code != 0 or message not in (0x100, 0x101, 0x104, 0x105):
            return False
        key = C.cast(data, C.POINTER(_KeyData)).contents.vk
        if message in (0x101, 0x105):
            if key not in self.pressed:
                return False
            self.pressed.remove(key)
            return True
        if key not in self.steps or self.stopped.is_set() or not self.enabled():
            return False
        if key != 0xAD or key not in self.pressed:
            self.pending.append(None)
            self.actions.put((self.deliver_queued, (monotonic(), self.steps[key])))
            self.writes.put(key)
        self.pressed.add(key)
        return True

    def apply_keys(self):
        while (key := self.writes.get()) is not None and not self.stopped.is_set():
            try:
                _adjust_volume_key(key)
            except Exception:
                _log.warning("Volume key control failed; releasing the keyboard hook", exc_info=True)
                self.close()
                return

    def deliver_queued(self, pressed_at, step):
        self.pending.popleft()
        self.deliver(pressed_at, step)

    def run(self):
        attach = _winapi(self.user, "SetThreadDesktop", W.BOOL, W.HANDLE)
        if not self.desktop or not attach(self.desktop):
            _log.debug("Could not attach volume keys to the island's desktop")
            return
        hook_proc = C.WINFUNCTYPE(C.c_ssize_t, C.c_int, W.WPARAM, W.LPARAM)
        install = _winapi(self.user, "SetWindowsHookExW", W.HANDLE,
                          C.c_int, hook_proc, W.HMODULE, W.DWORD)
        forward = _winapi(self.user, "CallNextHookEx", C.c_ssize_t,
                          W.HANDLE, C.c_int, W.WPARAM, W.LPARAM)
        remove = _winapi(self.user, "UnhookWindowsHookEx", W.BOOL, W.HANDLE)
        read = _winapi(self.user, "GetMessageW", W.BOOL,
                       C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
        peek = _winapi(self.user, "PeekMessageW", W.BOOL,
                       C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT, W.UINT)

        @hook_proc
        def hook(code, message, data):
            try:
                if self.observe(code, message, data):
                    return 1
            except Exception:
                # An observer failure must still let Windows process the key.
                pass
            return forward(None, code, message, data)

        msg = W.MSG()
        peek(C.byref(msg), None, 0, 0, 0)  # Create the queue before publishing the ID.
        with self.thread_lock:
            self.thread_id = self.current_thread()
        try:
            if self.stopped.is_set():
                return
            handle = install(13, hook, self.module(None), 0)  # WH_KEYBOARD_LL
            if not handle:
                _log.debug("Volume key hook unavailable (%d)", C.get_last_error())
                return
            try:
                Thread(target=self.apply_keys, daemon=True, name="GlassDesk volume writes").start()
                self.installed.set()
                while not self.stopped.is_set() and read(C.byref(msg), None, 0, 0) > 0:
                    pass  # GetMessage dispatches low-level hook callbacks.
            finally:
                self.installed.clear()
                remove(handle)
                self.writes.put(None)
        finally:
            with self.thread_lock:
                self.thread_id = None

    def close(self):
        self.stopped.set()
        with self.thread_lock:
            if self.thread_id is not None:
                self.post(self.thread_id, 0x12, 0, 0)  # WM_QUIT


class _Subscription:
    def __init__(self, actions, callback, on_volume_key, on_initial_volume, on_level_input):
        self.actions = actions
        self.callback = callback
        self.on_volume_key = on_volume_key
        self.on_initial_volume = on_initial_volume
        self.on_level_input = on_level_input
        self.initial_volume = None
        self.initial_volume_needed = False

    def deliver(self, *event):
        callback = self.callback
        if callback is not None:
            callback(*event)

    def prime_volume(self, level, muted):
        with _subscriber_lock:
            self.initial_volume = level, muted
            if self.initial_volume_needed and self.on_initial_volume is not None:
                self.actions.put((self.deliver_initial_volume, self.initial_volume))

    def deliver_initial_volume(self, level, muted):
        if self.on_initial_volume is not None:
            self.on_initial_volume(level, muted)

    def deliver_volume_key(self, pressed_at, step):
        with _subscriber_lock:
            callback = self.on_volume_key
            initial_volume = self.initial_volume
            self.initial_volume_needed = callback is not None and initial_volume is None
        if callback is not None:
            callback(initial_volume, pressed_at, step)

    def deliver_level_input(self, kind, level, started):
        if self.on_level_input is not None:
            self.on_level_input(kind, level, started)


class _Listener:
    def __init__(self):
        self.stopped = Event()
        self.jobs = SimpleQueue()
        for name, target, extra_args in (
            ("GlassDesk audio events", _watch_audio, (self.jobs,)),
            ("GlassDesk brightness events", _watch_brightness, ()),
        ):
            Thread(target=self.run, args=(target, extra_args), daemon=True,
                   name=name).start()

    def run(self, target, extra_args):
        try:
            target(self.emit, self.stopped, *extra_args)
        except OSError:
            _log.debug("System level notifications are unavailable", exc_info=True)

    def emit(self, *event):
        with _subscriber_lock:
            if not self.stopped.is_set():
                for subscription in _subscribers:
                    subscription.actions.put((subscription.deliver, event))

    def stop(self):
        self.stopped.set()
        self.jobs.put(None)


def subscribe(callback, *, on_volume_key=None, on_initial_volume=None, on_level_input=None,
              pending_volume_keys=None, volume_enabled=lambda: True) -> callable:
    """Queue level changes and optional key, startup and slider events on the Tk thread."""
    import theme

    global _listener
    # DesktopCore installs the BUG-1 queue before creating the island.
    if theme._actions is None:
        raise RuntimeError("System levels require GlassDesk's Tk action queue")
    subscription = _Subscription(
        theme._actions, callback, on_volume_key, on_initial_volume, on_level_input)
    keys = None
    with _subscriber_lock:
        _subscribers.add(subscription)
        if _listener is None:
            _listener = _Listener()
        if on_initial_volume is not None:
            _listener.jobs.put(subscription.prime_volume)
        if on_volume_key is not None:
            keys = _VolumeKeys(subscription.actions, subscription.deliver_volume_key,
                               pending_volume_keys, volume_enabled)

    def unsubscribe():
        global _listener
        with _subscriber_lock:
            subscription.callback = None
            subscription.on_volume_key = None
            subscription.on_initial_volume = None
            subscription.on_level_input = None
            if keys is not None:
                keys.close()
            _subscribers.discard(subscription)
            if _listener is not None and not _subscribers:
                _listener.stop()
                _listener = None

    unsubscribe.volume_keys_active = lambda: bool(keys and keys.installed.is_set()
                                                   and not keys.stopped.is_set() and volume_enabled())
    return unsubscribe
