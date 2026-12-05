"""Windows shell icons, dropped files, and live DWM thumbnails."""

from contextlib import ExitStack
import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
import os
from operator import index
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Lock, Thread
from weakref import WeakValueDictionary

import app_catalog
import v08_native as n
import windows_icons


class FileInfo(C.Structure):
    _fields_ = [("icon", n.P), ("index", n.I), ("attributes", n.D),
                ("display_name", W.WCHAR * 260), ("type_name", W.WCHAR * 80)]


class ThumbnailProperties(C.Structure):
    _fields_ = [("flags", n.D), ("destination", W.RECT), ("source", W.RECT),
                ("opacity", W.BYTE), ("visible", n.BOOL), ("client_only", n.BOOL)]


destroy_icon = n.bind(n.user, "DestroyIcon", n.BOOL, n.P)
register_thumb = n.bind(n.dwm, "DwmRegisterThumbnail", C.c_long, n.P, n.P, C.POINTER(n.P))
remove_thumb = n.bind(n.dwm, "DwmUnregisterThumbnail", C.c_long, n.P)
source_size = n.bind(n.dwm, "DwmQueryThumbnailSourceSize", C.c_long, n.P, C.POINTER(W.SIZE))
update_thumb = n.bind(n.dwm, "DwmUpdateThumbnailProperties", C.c_long, n.P, C.POINTER(ThumbnailProperties))
allow_drop = n.bind(n.shell, "DragAcceptFiles", None, n.P, n.BOOL)
query_drop = n.bind(n.shell, "DragQueryFileW", n.U, n.P, n.U, W.LPWSTR, n.U)
finish_drop = n.bind(n.shell, "DragFinish", None, n.P)
assoc_query = n.bind(C.windll.shlwapi, "AssocQueryStringW", C.c_long,
                     n.D, n.D, W.LPCWSTR, W.LPCWSTR, W.LPWSTR, C.POINTER(n.D))
get_file_info = n.bind(n.shell, "SHGetFileInfoW", C.c_size_t,
                       n.P, n.D, C.POINTER(FileInfo), n.U, n.U)


def builtin_path(action):
    windows = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    if action == "files":
        return str(windows / "explorer.exe")
    if action == "terminal":
        return str(windows / "System32" / "cmd.exe")
    if action == "browser":
        target = C.create_unicode_buffer(32768)
        length = n.D(len(target))
        if assoc_query(0x1000, 2, "https", "open", target, C.byref(length)) == 0:
            return target.value
    return None


def shell_image(info, list_size):
    # ILD_TRANSPARENT, without the Explorer shortcut overlay.
    image_list = n.P()
    iid = n._iid("46eb5926-582e-4017-9fdf-e8998daa0950")
    get_list = n.bind(n.shell, "SHGetImageList", C.c_long, n.I, n.P, C.POINTER(n.P))
    if get_list(list_size, C.byref(iid), C.byref(image_list)) < 0:
        return None
    try:
        icon = n.P()
        get = n.com_call(image_list, 10, C.c_long, n.I, n.U, C.POINTER(n.P))
        if get(image_list, info.index, 1, C.byref(icon)) >= 0:
            return icon.value
    finally:
        n.com_call(image_list, 2, n.U)(image_list)


def _load_bitmap(path, px, *, fixed_size=False):
    info = FileInfo()
    ole = C.windll.ole32
    init = n.bind(ole, "CoInitializeEx", C.c_long, n.P, n.D)
    free = n.bind(ole, "CoTaskMemFree", None, n.P)
    uninit = n.bind(ole, "CoUninitialize", None)
    parse = n.bind(n.shell, "SHParseDisplayName", C.c_long, W.LPCWSTR, n.P, C.POINTER(n.P), n.D, n.P)
    identifier = n.P()
    initialized = init(None, 2) >= 0
    try:
        flags = 0x4000  # SHGFI_SYSICONINDEX
        if app_catalog.is_app_id(path):
            if parse(path, None, C.byref(identifier), 0, None) < 0 or not identifier:
                raise FileNotFoundError(path)
            key = identifier
            flags |= 0x8  # SHGFI_PIDL
        else:
            key = C.cast(C.c_wchar_p(path), n.P)
        if get_file_info(key, 0, C.byref(info), C.sizeof(info), flags):
            with ExitStack() as handles:
                def acquire(list_size):
                    handle = shell_image(info, list_size)
                    if handle:
                        handles.callback(destroy_icon, handle)
                    return handle

                if fixed_size:
                    # Search paints at this exact size. Use the closest shell
                    # lists and keep only the final premultiplied pixels.
                    for list_size in ((0, 2) if px <= 32 else (2, 0)):
                        if handle := acquire(list_size):
                            try:
                                pixels = windows_icons.load_bitmap(handle, px).pixels
                            except OSError:
                                continue
                            return windows_icons.IconBitmap(pixels, px, (pixels, px, px))
                    raise FileNotFoundError(path)

                if jumbo := acquire(4):  # SHIL_JUMBO
                    try:
                        return windows_icons.load_bitmap(jumbo, px, extra_large=lambda: acquire(2))
                    except OSError:
                        pass  # Retry a failed jumbo decode from the extra-large list.
                if alternate := acquire(2):  # SHIL_EXTRALARGE
                    return windows_icons.load_bitmap(alternate, px)
        raise FileNotFoundError(path)
    finally:
        if identifier:
            free(identifier)
        if initialized:
            uninit()


_bitmap_originals = WeakValueDictionary()
_bitmap_originals_lock = Lock()


@lru_cache(maxsize=128)
def _cached_bitmap(path, px):
    bitmap = _load_bitmap(path, px)
    if isinstance(bitmap, windows_icons.IconBitmap):
        # Hover sizes keep their exact pixels but share equal originals. The
        # index does not prolong the lifetime of any cached bitmap.
        with _bitmap_originals_lock:
            previous = _bitmap_originals.get(path)
            if previous is not None and previous.source == bitmap.source:
                if bitmap.pixels is bitmap.source[0]:
                    bitmap.pixels = previous.source[0]
                bitmap.source = previous.source
            _bitmap_originals[path] = bitmap
    return bitmap


def _icon_bitmap(path, px, load):
    px = index(px)
    if px <= 0:
        raise ValueError("icon size must be positive")
    if not path or app_catalog.is_web_link(os.fspath(path)):
        return None
    try:
        return load(os.fspath(path), px)
    except OSError:
        return None


def icon_bitmap(path, px):
    return _icon_bitmap(path, px, _cached_bitmap)


def fixed_icon_bitmap(path, px):
    """Return ready-to-paint pixels without retaining a shell handle or source."""
    return _icon_bitmap(path, px, _load_fixed_bitmap)


def _load_fixed_bitmap(path, px):
    return _load_bitmap(path, px, fixed_size=True)


def get_icon(path, px=48):
    """Return an exact-size HICON that the caller releases with destroy_icon."""
    bitmap = icon_bitmap(path, px)
    return windows_icons.ShellIcon(bitmap) if bitmap is not None else None


class PowerStatus(C.Structure):
    _fields_ = [("ac", C.c_ubyte), ("flags", C.c_ubyte), ("percentage", C.c_ubyte),
                ("saving", C.c_ubyte), ("remaining", n.D), ("full", n.D)]


def power_status():
    power = PowerStatus()
    read = n.bind(C.windll.kernel32, "GetSystemPowerStatus", n.BOOL, C.POINTER(PowerStatus))
    if not read(C.byref(power)) or power.flags in (128, 255):
        return None, None
    return (power.percentage if power.percentage <= 100 else None,
            bool(power.flags & 8) if power.ac in (0, 1) else None)


def network_interface():
    # GetBestInterface performs a route-table lookup and sends no traffic.
    library = C.windll.iphlpapi
    index = W.DWORD()
    best = n.bind(library, "GetBestInterface", W.DWORD, W.DWORD, C.POINTER(W.DWORD))
    if best(0x01010101, C.byref(index)):
        return None
    # MIB_IFROW begins with WCHAR wszName[256], DWORD dwIndex, DWORD dwType.
    row = C.create_string_buffer(2048)
    W.DWORD.from_buffer(row, 512).value = index.value
    if n.bind(library, "GetIfEntry", W.DWORD, n.P)(C.byref(row)):
        return None
    return {6: "Ethernet", 71: "Wi-Fi", 23: "PPP", 131: "Tunnel",
            243: "Cellular", 244: "Cellular"}.get(W.DWORD.from_buffer(row, 516).value)


def network_connected():
    status = n.D()
    query = n.bind(C.windll.wininet, "InternetGetConnectedState", n.BOOL, C.POINTER(n.D), n.D)
    return bool(query(C.byref(status), 0))


def system_status():
    percent, charging = power_status()
    battery = "Battery unavailable" if percent is None else f"Battery {percent}%"
    if charging:
        battery += " · Charging"
    return battery, "Network connected" if network_connected() else "Network disconnected"


def open_setting(page):
    os.startfile("ms-settings:" + page)


def dropped_files(handle):
    try:
        for index in range(min(query_drop(handle, 0xFFFFFFFF, None, 0), app_catalog.MAX_PINS)):
            count = query_drop(handle, index, None, 0)
            name = C.create_unicode_buffer(count + 1)
            if query_drop(handle, index, name, count + 1):
                path = Path(name.value)
                if path.suffix.casefold() in (".exe", ".lnk", ".url"):
                    yield {"name": path.stem, "path": str(path)}
    finally:
        finish_drop(handle)


def thumbnail(destination, source, rect):
    handle = n.P()
    if register_thumb(destination, source, C.byref(handle)) < 0:
        return None
    size = W.SIZE()
    if source_size(handle, C.byref(size)) >= 0 and size.cx and size.cy:
        width, height = rect.right - rect.left, rect.bottom - rect.top
        factor = min(width / size.cx, height / size.cy)
        xpad, ypad = round((width - size.cx * factor) / 2), round((height - size.cy * factor) / 2)
        rect.left += xpad
        rect.right -= xpad
        rect.top += ypad
        rect.bottom -= ypad
    values = ThumbnailProperties(1 | 4 | 8, rect, W.RECT(), 255, True, False)
    if update_thumb(handle, C.byref(values)) >= 0:
        return handle
    remove_thumb(handle)
    return None


def ui_actions(root):
    """The per-desktop queue serviced by Desktop.poll_hotkeys on the Tk thread."""
    if not hasattr(root, "glassdesk_actions"):
        root.glassdesk_actions = SimpleQueue()
    return root.glassdesk_actions


class Worker:
    """Submit from a native window callback and deliver from Tk's action queue."""

    def __init__(self, root):
        self.actions = ui_actions(root)
        self.jobs = SimpleQueue()
        self.results = SimpleQueue()
        self.closed = False
        Thread(target=self.run, daemon=True).start()

    def run(self):
        while (job := self.jobs.get()) is not None:
            work, done, dispose = job
            try:
                value = work()
            except Exception as error:
                value = error
            self.results.put((done, value, dispose))
            if self.closed:
                self.discard()
            else:
                self.actions.put((self.deliver, ()))

    def submit(self, work, done, dispose=None):
        if self.closed:
            return
        self.jobs.put((work, done, dispose))

    def deliver(self):
        if not self.closed:
            done, value, _ = self.results.get_nowait()
            done(value)

    def discard(self):
        while True:
            try:
                _, value, dispose = self.results.get_nowait()
            except Empty:
                break
            if dispose and not isinstance(value, Exception):
                dispose(value)

    def close(self):
        self.closed = True
        while True:
            try:
                self.jobs.get_nowait()
            except Empty:
                break
        self.jobs.put(None)
        self.discard()
