"""Primary display fixture and composited capture for the Windows QA lane."""

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
from functools import cached_property, lru_cache
from pathlib import Path
import time

from PIL import Image, ImageGrab, ImageOps


SPOTLIGHT = Path.home() / (
    "AppData/Local/Packages/MicrosoftWindows.Client.CBS_cw5n1h2txyewy/LocalCache/"
    "Microsoft/IrisService/15843667515808165354/134407124651180311.jpg"
)
SCALES = (100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500)
WALLPAPER_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Wallpapers"


def bind(library, name, result, *arguments):
    function = getattr(library, name)
    function.argtypes = arguments
    function.restype = result
    return function


def check(code):
    if code:
        raise C.WinError(code)


class Luid(C.Structure):
    _fields_ = [("low", W.DWORD), ("high", W.LONG)]


class Source(C.Structure):
    _fields_ = [("adapter", Luid), ("id", W.UINT), ("mode", W.UINT), ("status", W.UINT)]


class PathInfo(C.Structure):
    _fields_ = [("source", Source), ("target", C.c_byte * 48), ("flags", W.UINT)]


class Header(C.Structure):
    _fields_ = [("kind", C.c_int), ("size", W.UINT), ("adapter", Luid), ("id", W.UINT)]


class Name(C.Structure):
    _fields_ = [("header", Header), ("name", W.WCHAR * 32)]


class Scale(C.Structure):
    _fields_ = [("header", Header), ("minimum", C.c_int), ("current", C.c_int), ("maximum", C.c_int)]


class SetScale(C.Structure):
    _fields_ = [("header", Header), ("relative", C.c_int)]


class Monitor(C.Structure):
    _fields_ = [("size", W.DWORD), ("rect", W.RECT), ("work", W.RECT),
                ("flags", W.DWORD), ("device", W.WCHAR * 32)]


class BitmapInfo(C.Structure):
    _fields_ = [("size", W.DWORD), ("width", W.LONG), ("height", W.LONG),
                ("planes", W.WORD), ("depth", W.WORD), ("compression", W.DWORD),
                ("length", W.DWORD), ("x", W.LONG), ("y", W.LONG),
                ("used", W.DWORD), ("important", W.DWORD)]


class GuiThreadInfo(C.Structure):
    _fields_ = [("size", W.DWORD), ("flags", W.DWORD), ("active", W.HWND),
                ("focus", W.HWND), ("capture", W.HWND), ("menu_owner", W.HWND),
                ("move_size", W.HWND), ("caret", W.HWND), ("rect", W.RECT)]


class CharFormat(C.Structure):
    _fields_ = [("size", W.UINT), ("mask", W.DWORD), ("effects", W.DWORD),
                ("height", W.LONG), ("offset", W.LONG), ("color", W.DWORD),
                ("charset", W.BYTE), ("pitch", W.BYTE), ("face", W.WCHAR * 32)]


class Desktop:
    def __init__(self):
        self.user = C.WinDLL("user32", use_last_error=True)
        self.gdi = C.WinDLL("gdi32", use_last_error=True)
        self.dwm = C.WinDLL("dwmapi", use_last_error=True)
        u = self.user
        u.SetProcessDpiAwarenessContext(C.c_void_p(-4))
        self.monitor = bind(u, "MonitorFromPoint", W.HMONITOR, W.POINT, W.DWORD)(W.POINT(0, 0), 1)
        info = self.monitor_info()
        self.device = info.device
        self.box = (info.rect.left, info.rect.top, info.rect.right, info.rect.bottom)
        self.source = self.find_source()
        self.position = bind(u, "SetWindowPos", W.BOOL, W.HWND, W.HWND,
                             C.c_int, C.c_int, C.c_int, C.c_int, W.UINT)
        self.post = bind(u, "PostMessageW", W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        self.dpi = bind(u, "GetDpiForWindow", W.UINT, W.HWND)
        self.delete_bitmap = bind(self.gdi, "DeleteObject", W.BOOL, W.HANDLE)
        self.destroy = bind(u, "DestroyWindow", W.BOOL, W.HWND)

    def monitor_info(self):
        info = Monitor(C.sizeof(Monitor))
        if not bind(self.user, "GetMonitorInfoW", W.BOOL, W.HMONITOR, C.POINTER(Monitor))(
                self.monitor, C.byref(info)):
            raise C.WinError(C.get_last_error())
        return info

    def work_area(self):
        work = self.monitor_info().work
        return work.left, work.top, work.right, work.bottom

    def find_source(self):
        for _ in range(4):
            path_count, mode_count = W.UINT(), W.UINT()
            check(self.user.GetDisplayConfigBufferSizes(2, C.byref(path_count), C.byref(mode_count)))
            paths = (PathInfo * path_count.value)()
            modes = (C.c_uint64 * (8 * mode_count.value))()
            error = self.user.QueryDisplayConfig(2, C.byref(path_count), paths, C.byref(mode_count), modes, None)
            if error == 122:  # Display changed between buffer query and read.
                continue
            check(error)
            for path in paths[:path_count.value]:
                source = path.source
                name = Name(Header(1, C.sizeof(Name), source.adapter, source.id))
                check(self.user.DisplayConfigGetDeviceInfo(C.byref(name)))
                if name.name == self.device:
                    return source
        raise RuntimeError("Primary display source unavailable")

    def scale_info(self):
        source = self.source
        # Windows' per-source DPI requests, used by the S1 display fixture.
        info = Scale(Header(-3, C.sizeof(Scale), source.adapter, source.id))
        check(self.user.DisplayConfigGetDeviceInfo(C.byref(info)))
        return info

    def scale(self):
        info = self.scale_info()
        return SCALES[info.current - info.minimum]

    def set_scale(self, percent):
        info = self.scale_info()
        if percent == SCALES[info.current - info.minimum]:
            return
        relative = SCALES.index(percent) + info.minimum
        if not info.minimum <= relative <= info.maximum:
            raise RuntimeError(f"{self.device} does not support Windows scale {percent}%")
        source = self.source
        change = SetScale(Header(-4, C.sizeof(SetScale), source.adapter, source.id), relative)
        check(self.user.DisplayConfigSetDeviceInfo(C.byref(change)))
        for _ in range(30):
            time.sleep(0.2)
            if self.scale() == percent:
                time.sleep(0.8)
                return
        raise RuntimeError(f"Windows did not apply scale {percent}%")

    def wallpaper(self):
        buffer = C.create_unicode_buffer(32768)
        if not self.user.SystemParametersInfoW(0x73, len(buffer), buffer, 0):
            raise C.WinError(C.get_last_error())
        return Path(buffer.value)

    def set_wallpaper(self, path):
        path = path.resolve(strict=True)
        if self.wallpaper() != path:
            if not self.user.SystemParametersInfoW(20, 0, C.c_wchar_p(str(path)), 3):
                raise C.WinError(C.get_last_error())
            time.sleep(0.7)

    def wallpaper_mode(self):
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WALLPAPER_KEY) as key:
                return winreg.QueryValueEx(key, "BackgroundType")[0]
        except FileNotFoundError:
            return None

    def restore_wallpaper_mode(self, mode):
        import winreg

        if mode is not None and self.wallpaper_mode() != mode:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WALLPAPER_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "BackgroundType", 0, winreg.REG_DWORD, mode)

    @contextmanager
    def restore_after(self, original, *, scale=100):
        original = original.resolve(strict=True)
        original_mode = self.wallpaper_mode()
        try:
            yield
        finally:
            try:
                self.set_scale(scale)
            finally:
                try:
                    self.set_wallpaper(original)
                finally:
                    self.restore_wallpaper_mode(original_mode)
            if (self.scale() != scale or self.wallpaper() != original
                    or (original_mode is not None and self.wallpaper_mode() != original_mode)):
                raise RuntimeError("Could not verify the restored scale, wallpaper and background mode")

    def flush(self):
        check(self.dwm.DwmFlush())

    def grab(self, box):
        self.flush()
        return ImageGrab.grab(bbox=box, all_screens=True, include_layered_windows=True).convert("RGB")

    def backdrop_type(self, hwnd):
        value = C.c_int()
        get_attribute = bind(self.dwm, "DwmGetWindowAttribute", C.c_long, W.HWND, W.DWORD,
                             C.c_void_p, W.DWORD)
        return value.value if not get_attribute(hwnd, 38, C.byref(value), C.sizeof(value)) else None

    def rectangle(self, hwnd, painted=False):
        rect = W.RECT()
        if painted and not bind(self.dwm, "DwmGetWindowAttribute", C.c_long, W.HWND, W.DWORD,
                                C.c_void_p, W.DWORD)(hwnd, 9, C.byref(rect), C.sizeof(rect)):
            return rect.left, rect.top, rect.right, rect.bottom
        if not bind(self.user, "GetWindowRect", W.BOOL, W.HWND, C.POINTER(W.RECT))(hwnd, C.byref(rect)):
            raise C.WinError(C.get_last_error())
        return rect.left, rect.top, rect.right, rect.bottom

    def raise_window(self, hwnd):
        if not self.position(hwnd, W.HWND(-1), 0, 0, 0, 0, 0x13):
            raise C.WinError(C.get_last_error())

    def root_at(self, point):
        hit = bind(self.user, "WindowFromPoint", W.HWND, W.POINT)(W.POINT(*point))
        return bind(self.user, "GetAncestor", W.HWND, W.HWND, W.UINT)(hit, 2) if hit else None

    def foreground(self):
        return bind(self.user, "GetForegroundWindow", W.HWND)()

    def restore_foreground(self, hwnd):
        if hwnd and self.foreground() != hwnd:
            bind(self.user, "SetForegroundWindow", W.BOOL, W.HWND)(hwnd)

    def menu_owner(self, hwnd):
        thread = bind(self.user, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))(
            hwnd, None)
        info = GuiThreadInfo(C.sizeof(GuiThreadInfo))
        if not thread or not bind(self.user, "GetGUIThreadInfo", W.BOOL, W.DWORD,
                                  C.POINTER(GuiThreadInfo))(thread, C.byref(info)):
            raise C.WinError(C.get_last_error())
        return info.menu_owner

    def activate(self, hwnd, point):
        activate = bind(self.user, "SetForegroundWindow", W.BOOL, W.HWND)
        if self.foreground() != hwnd and not activate(hwnd):
            pointer = self.pointer()
            try:
                self.move_pointer(*point)
                self.button("left-down")
                self.button("left-up")
            finally:
                self.move_pointer(*pointer)

    @contextmanager
    def focus_sink(self):
        """Give focus to a QA-owned window outside the Settings measurement strip."""
        x, y = self.box[:2]
        create = bind(self.user, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR,
                      W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p)
        hwnd = create(0x88, "STATIC", "GlassDesk QA focus reference", 0x80000000,
                      x + 2, y + 2, 16, 16, None, None, None, None)
        if not hwnd:
            raise C.WinError(C.get_last_error())
        try:
            if not self.position(hwnd, W.HWND(-1), 0, 0, 0, 0, 0x53):
                raise C.WinError(C.get_last_error())
            self.activate(hwnd, (x + 8, y + 8))
            yield hwnd
        finally:
            self.destroy(hwnd)

    def windows(self, pids, visible=False):
        result = {}
        u = self.user
        callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        pid_for = bind(u, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
        title_for = bind(u, "GetWindowTextW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
        shown = bind(u, "IsWindowVisible", W.BOOL, W.HWND)

        @callback
        def visit(hwnd, _):
            pid = W.DWORD()
            pid_for(hwnd, C.byref(pid))
            if pid.value in pids and (not visible or shown(hwnd)):
                title = C.create_unicode_buffer(256)
                title_for(hwnd, title, len(title))
                result[hwnd] = (pid.value, title.value)
            return True

        bind(u, "EnumWindows", W.BOOL, callback, W.LPARAM)(visit, 0)
        return result

    @contextmanager
    def plate(self, fixture, *, topmost=True):
        """A nonactivating, owned reference image behind test windows only."""
        u = self.user
        x, y, right, bottom = self.box
        width, height = right - x, bottom - y
        image = ImageOps.fit(fixture, (width, height))
        create = bind(u, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR,
                      W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int, W.HWND,
                      W.HMENU, W.HINSTANCE, C.c_void_p)
        style = 0x08000080 | (0x8 if topmost else 0)
        hwnd = create(style, "STATIC", "GlassDesk QA wallpaper fixture", 0x8000000E,
                      x, y, width, height, None, None, None, None)
        if not hwnd:
            raise C.WinError(C.get_last_error())
        bitmap = None
        send = bind(u, "SendMessageW", C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        try:
            info = BitmapInfo(C.sizeof(BitmapInfo), width, -height, 1, 32)
            pixels = C.c_void_p()
            bitmap = bind(self.gdi, "CreateDIBSection", W.HBITMAP, W.HDC, C.POINTER(BitmapInfo),
                          W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD)(
                              None, C.byref(info), 0, C.byref(pixels), None, 0)
            if not bitmap:
                raise C.WinError(C.get_last_error())
            data = image.convert("RGBA").tobytes("raw", "BGRA")
            C.memmove(pixels, data, len(data))
            send(hwnd, 0x172, 0, bitmap)  # STM_SETIMAGE
            if not self.position(hwnd, W.HWND(-1 if topmost else 0), x, y, width, height, 0x50):
                raise C.WinError(C.get_last_error())
            bind(u, "UpdateWindow", W.BOOL, W.HWND)(hwnd)
            self.pump()
            self.flush()
            yield image
        finally:
            attached = send(hwnd, 0x172, 0, 0)
            self.destroy(hwnd)
            if attached and attached != bitmap:
                self.delete_bitmap(attached)
            if bitmap:
                self.delete_bitmap(bitmap)

    def pump(self):
        msg = W.MSG()
        while self.user.PeekMessageW(C.byref(msg), None, 0, 0, 1):
            self.user.TranslateMessage(C.byref(msg))
            self.user.DispatchMessageW(C.byref(msg))

    def hotkey(self):
        # The app registers this system-wide chord. No window is activated for it.
        self.chord((0x11, 0x12, 0x47))

    @cached_property
    def native_input(self):
        from .live_drag import NativePointer

        return NativePointer(self)

    def chord(self, keys):
        self.native_input.chord(keys)

    def pointer(self):
        position = W.POINT()
        if not self.user.GetCursorPos(C.byref(position)):
            raise C.WinError(C.get_last_error())
        return position.x, position.y

    def move_pointer(self, x, y):
        self.native_input.move((x, y))

    def button(self, action):
        flags = {"left-down": 2, "left-up": 4, "right-down": 8, "right-up": 16}
        self.native_input.mouse(flags[action])

    def key(self, key):
        self.native_input.key(key)

    def hotkey_available(self):
        register = bind(self.user, "RegisterHotKey", W.BOOL, W.HWND, C.c_int, W.UINT, W.UINT)
        unregister = bind(self.user, "UnregisterHotKey", W.BOOL, W.HWND, C.c_int)
        if not register(None, 0x4510, 0x4003, 0x47):
            return False
        unregister(None, 0x4510)
        return True

    def contrast_reference(self, text, foreground, background, *, icon=False):
        """Capture an owned, nonactivating native Rich Edit control with and without ink."""
        edit_library = C.WinDLL("msftedit")
        x, y = self.box[0] + 100, self.box[1] + 100
        width, height = 260, 58
        create = bind(self.user, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR,
                      W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int,
                      W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p)
        editor = create(0x08000088, "RICHEDIT50W", text, 0x80000800,
                        x, y, width, height, None, None, None, None)
        if not editor:
            raise C.WinError(C.get_last_error())
        font = None
        send = bind(self.user, "SendMessageW", C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        update = bind(self.user, "UpdateWindow", W.BOOL, W.HWND)
        try:
            font = bind(self.gdi, "CreateFontW", W.HANDLE, *([C.c_int] * 13), W.LPCWSTR)(
                -32, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 4, 0,
                "Segoe MDL2 Assets" if icon else "Segoe UI")
            if not font:
                raise C.WinError(C.get_last_error())
            send(editor, 0x30, font, 0)  # WM_SETFONT
            send(editor, 0x443, 0, int.from_bytes(bytes(background), "little"))  # EM_SETBKGNDCOLOR
            formatting = CharFormat()
            formatting.size = C.sizeof(CharFormat)
            formatting.mask = 0x40000000  # CFM_COLOR
            formatting.color = int.from_bytes(bytes(foreground), "little")
            if not send(editor, 0x444, 4, C.addressof(formatting)):  # EM_SETCHARFORMAT / SCF_ALL
                raise RuntimeError("Rich Edit did not accept the QA text color")
            if not self.position(editor, W.HWND(-1), x, y, width, height, 0x50):
                raise C.WinError(C.get_last_error())
            update(editor)
            self.pump()
            box = self.rectangle(editor)
            ink = self.grab(box)
            empty = C.create_unicode_buffer("")
            send(editor, 0x0C, 0, C.addressof(empty))  # WM_SETTEXT
            update(editor)
            self.pump()
            return ink, self.grab(box)
        finally:
            self.destroy(editor)
            if font:
                self.delete_bitmap(font)

    @lru_cache(maxsize=512)
    def glyph(self, text, size, icon=False, weight=400, *, foreground=None, background=None):
        """Draw a system glyph or same-size text in the native Windows Rich Edit control."""
        gdi = self.gdi
        width, height = size * (len(text) + 2), size * 2
        info = BitmapInfo(C.sizeof(BitmapInfo), width, -height, 1, 32)
        pixels = C.c_void_p()
        dc = bind(gdi, "CreateCompatibleDC", W.HDC, W.HDC)(None)
        select = bind(gdi, "SelectObject", W.HANDLE, W.HDC, W.HANDLE)
        bitmap = font = old_bitmap = old_font = editor = None
        try:
            bitmap = bind(gdi, "CreateDIBSection", W.HBITMAP, W.HDC, C.POINTER(BitmapInfo),
                          W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD)(
                              dc, C.byref(info), 0, C.byref(pixels), None, 0)
            font = bind(gdi, "CreateFontW", W.HANDLE, *([C.c_int] * 13), W.LPCWSTR)(
                -size, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 5 if not icon else 4, 0,
                "Segoe MDL2 Assets" if icon else "Segoe UI")
            if not bitmap or not font or not dc:
                raise RuntimeError("Could not allocate Windows GDI reference")
            old_bitmap, old_font = select(dc, bitmap), select(dc, font)
            if icon:
                data = bytes((*reversed(background or (0, 0, 0)), 0)) * (width * height)
                C.memmove(pixels, data, len(data))
                bind(gdi, "SetBkMode", C.c_int, W.HDC, C.c_int)(dc, 1)
                color = 0xFFFFFF if foreground is None else int.from_bytes(bytes(foreground), "little")
                bind(gdi, "SetTextColor", W.DWORD, W.HDC, W.DWORD)(dc, color)
                bind(gdi, "TextOutW", W.BOOL, W.HDC, C.c_int, C.c_int, W.LPCWSTR, C.c_int)(
                    dc, size // 2, size // 4, text, len(text))
            else:
                edit_library = C.WinDLL("msftedit")
                create = bind(self.user, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR,
                              W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int,
                              W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p)
                editor = create(0, "RICHEDIT50W", text, 0x80000084, 0, 0, width, height,
                                None, None, None, None)
                if not editor:
                    raise C.WinError(C.get_last_error())
                send = bind(self.user, "SendMessageW", C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
                send(editor, 0x30, font, 0)  # WM_SETFONT
                if background is not None:
                    send(editor, 0x443, 0, int.from_bytes(bytes(background), "little"))
                if foreground is not None:
                    formatting = CharFormat()
                    formatting.size = C.sizeof(CharFormat)
                    formatting.mask = 0x40000000  # CFM_COLOR
                    formatting.color = int.from_bytes(bytes(foreground), "little")
                    if not send(editor, 0x444, 4, C.addressof(formatting)):
                        raise RuntimeError("Rich Edit did not accept the QA reference color")
                send(editor, 0x318, dc, 0x0C)  # WM_PRINTCLIENT | PRF_CLIENT | PRF_ERASEBKGND
            gdi.GdiFlush()
            return Image.frombytes("RGB", (width, height), C.string_at(pixels, width * height * 4),
                                   "raw", "BGRX")
        finally:
            if editor:
                self.destroy(editor)
            for old, handle in ((old_font, font), (old_bitmap, bitmap)):
                if old:
                    select(dc, old)
                if handle:
                    self.delete_bitmap(handle)
            if dc:
                bind(gdi, "DeleteDC", W.BOOL, W.HDC)(dc)
