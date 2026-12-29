"""Capture the running GlassDesk's own windows, step by step, into try-build-look.

Only windows of the installed GlassDesk copy are captured. Nothing else on the
screen is read. Used with try_build.py while a build is being checked.
"""

import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
from try_build import NEW, PROFILE, say  # noqa: E402
from windows_icons import png_rgba  # noqa: E402

OUT = ROOT / "try-build-look"
user, gdi, kernel, dwm = (C.WinDLL(name) for name in ("user32", "gdi32", "kernel32", "dwmapi"))
P = C.c_void_p


def bind(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype, function.argtypes = result, arguments
    return function


pid_of = bind(user, "GetWindowThreadProcessId", W.DWORD, P, C.POINTER(W.DWORD))
visible = bind(user, "IsWindowVisible", W.BOOL, P)
title_of = bind(user, "GetWindowTextW", C.c_int, P, W.LPWSTR, C.c_int)
rect_of = bind(user, "GetWindowRect", W.BOOL, P, C.POINTER(W.RECT))
post = bind(user, "PostMessageW", W.BOOL, P, W.UINT, W.WPARAM, W.LPARAM)
register = bind(user, "RegisterWindowMessageW", W.UINT, W.LPCWSTR)
print_window = bind(user, "PrintWindow", W.BOOL, P, P, W.UINT)
move = bind(user, "SetCursorPos", W.BOOL, C.c_int, C.c_int)
mouse = bind(user, "mouse_event", None, W.DWORD, W.DWORD, W.DWORD, W.DWORD, P)
open_process = bind(kernel, "OpenProcess", P, W.DWORD, W.BOOL, W.DWORD)
image_name = bind(kernel, "QueryFullProcessImageNameW", W.BOOL, P, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD))
close = bind(kernel, "CloseHandle", W.BOOL, P)


class Header(C.Structure):
    _fields_ = [("size", W.DWORD), ("width", C.c_long), ("height", C.c_long), ("planes", W.WORD), ("bits", W.WORD),
                ("compression", W.DWORD), ("image", W.DWORD), ("xp", C.c_long), ("yp", C.c_long),
                ("used", W.DWORD), ("important", W.DWORD)]


def windows():
    found = []

    @C.WINFUNCTYPE(W.BOOL, P, W.LPARAM)
    def visit(hwnd, _):
        pid = W.DWORD()
        pid_of(hwnd, C.byref(pid))
        process = open_process(0x1000, False, pid.value)
        if process:
            name, size = C.create_unicode_buffer(1024), W.DWORD(1024)
            ours = image_name(process, 0, name, C.byref(size)) and name.value.lower().startswith(str(NEW).lower())
            close(process)
            if ours:
                text, rect = C.create_unicode_buffer(200), W.RECT()
                title_of(hwnd, text, 200)
                rect_of(hwnd, C.byref(rect))
                found.append(dict(hwnd=int(hwnd), title=text.value, visible=bool(visible(hwnd)),
                                  rect=[rect.left, rect.top, rect.right, rect.bottom]))
        return True

    bind(user, "EnumWindows", W.BOOL, type(visit), W.LPARAM)(visit, 0)
    return found


def capture(window, name):
    left, top, right, bottom = window["rect"]
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0 or width * height > 9_000_000:
        return
    screen = bind(user, "GetDC", P, P)(None)
    dc = bind(gdi, "CreateCompatibleDC", P, P)(screen)
    bits = P()
    header = Header(C.sizeof(Header), width, -height, 1, 32)
    bitmap = bind(gdi, "CreateDIBSection", P, P, P, W.UINT, C.POINTER(P), P, W.DWORD)(
        dc, C.byref(header), 0, C.byref(bits), None, 0)
    select, delete = bind(gdi, "SelectObject", P, P, P), bind(gdi, "DeleteObject", W.BOOL, P)
    old = select(dc, bitmap)
    ok = print_window(window["hwnd"], dc, 2)  # PW_RENDERFULLCONTENT
    bind(gdi, "GdiFlush", W.BOOL)()
    data = bytearray(C.string_at(bits, width * height * 4))
    select(dc, old)
    delete(bitmap)
    bind(gdi, "DeleteDC", W.BOOL, P)(dc)
    bind(user, "ReleaseDC", C.c_int, P, P)(None, screen)
    alpha = sum(1 for value in data[3::400] if value)
    data[0::4], data[2::4] = data[2::4], data[0::4]
    data[3::4] = b"\xff" * (len(data) // 4)
    (OUT / f"{name}.png").write_bytes(png_rgba(width, height, bytes(data)))
    window["captured"] = dict(ok=bool(ok), file=f"{name}.png", alpha_samples=alpha)


def screen_capture(window, name, margin=40):
    """The card itself as the screen shows it, with the live backdrop PrintWindow leaves out."""
    left, top, right, bottom = window["rect"]
    left, top, width, height = left + margin, top + margin, right - left - 2 * margin, bottom - top - 2 * margin
    screen = bind(user, "GetDC", P, P)(None)
    dc = bind(gdi, "CreateCompatibleDC", P, P)(screen)
    bits = P()
    header = Header(C.sizeof(Header), width, -height, 1, 32)
    bitmap = bind(gdi, "CreateDIBSection", P, P, P, W.UINT, C.POINTER(P), P, W.DWORD)(
        dc, C.byref(header), 0, C.byref(bits), None, 0)
    old = bind(gdi, "SelectObject", P, P, P)(dc, bitmap)
    bind(gdi, "BitBlt", W.BOOL, P, *[C.c_int] * 4, P, C.c_int, C.c_int, W.DWORD)(
        dc, 0, 0, width, height, screen, left, top, 0x00CC0020)
    bind(gdi, "GdiFlush", W.BOOL)()
    data = bytearray(C.string_at(bits, width * height * 4))
    bind(gdi, "SelectObject", P, P, P)(dc, old)
    bind(gdi, "DeleteObject", W.BOOL, P)(bitmap)
    bind(gdi, "DeleteDC", W.BOOL, P)(dc)
    bind(user, "ReleaseDC", C.c_int, P, P)(None, screen)
    data[0::4], data[2::4] = data[2::4], data[0::4]
    data[3::4] = b"\xff" * (len(data) // 4)
    (OUT / f"{name}.png").write_bytes(png_rgba(width, height, bytes(data)))


def shoot(step, record):
    rows = windows()
    for window in rows:
        if window["visible"] and window["title"].startswith("GlassDesk"):
            label = window["title"].removeprefix("GlassDesk").strip().replace(" ", "-") or "Settings"
            capture(window, f"{step}-{label}")
    record[step] = rows


def action(code):
    hwnd = next((w["hwnd"] for w in windows() if w["title"] == "GlassDesk Recovery"), None)
    if hwnd:
        post(hwnd, register("GlassDesk.SettingsAction"), code, 0)
    return bool(hwnd)


def click(x, y):
    move(x, y)
    time.sleep(.25)
    mouse(2, 0, 0, 0, None)
    time.sleep(.08)
    mouse(4, 0, 0, 0, None)


def drag(start, end):
    move(*start)
    time.sleep(.3)
    mouse(2, 0, 0, 0, None)
    for step in range(1, 13):
        move(round(start[0] + (end[0] - start[0]) * step / 12), round(start[1] + (end[1] - start[1]) * step / 12))
        time.sleep(.03)
    return lambda: mouse(4, 0, 0, 0, None)


def glyphs():
    """Which icon characters each icon font really has on this PC."""
    dc = bind(gdi, "CreateCompatibleDC", P, P)(None)
    make = bind(gdi, "CreateFontW", P, *[C.c_int] * 5, *[W.DWORD] * 8, W.LPCWSTR)
    index = bind(gdi, "GetGlyphIndicesW", W.DWORD, P, W.LPCWSTR, C.c_int, C.POINTER(W.WORD), W.DWORD)
    face = bind(gdi, "GetTextFaceW", C.c_int, P, C.c_int, W.LPWSTR)
    select = bind(gdi, "SelectObject", P, P, P)
    codes = [0xE768, 0xE769, 0xE892, 0xE893, 0xE945, 0xE72C, 0xE8A9, 0xF0E3, 0xE916, 0xE9E9, 0xE8B7, 0xE713, 0xE8BB,
             0xE8D6, 0xE708, 0xE7A1, 0xEA80, 0xE767, 0xE706, 0xE702, 0xE701, 0xE76C, 0xEA8F]
    result = {}
    for font in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        select(dc, make(-24, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 4, 0, font))
        name = C.create_unicode_buffer(64)
        face(dc, 64, name)
        text = "".join(map(chr, codes))
        found = (W.WORD * len(codes))()
        index(dc, text, len(codes), found, 1)
        result[f"{font} -> {name.value}"] = [hex(code) for code, item in zip(codes, found) if item == 0xffff]
    return result


def playback():
    """Position of the current song, to prove that dragging really moved it."""
    import asyncio
    from datetime import datetime, timezone
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager

    async def read():
        session = (await Manager.request_async()).get_current_session()
        if session is None:
            return None, None
        timeline, controls = session.get_timeline_properties(), session.get_playback_info()
        age = (datetime.now(timezone.utc) - timeline.last_updated_time).total_seconds()
        return session, dict(position=timeline.position.total_seconds(), duration=timeline.end_time.total_seconds(),
                             seek=controls.controls.is_playback_position_enabled, state=controls.playback_status.name,
                             age=round(age, 1), app=session.source_app_user_model_id)
    return asyncio.run(read())


def restore_playback(session, seconds):
    import asyncio

    async def write():
        return await session.try_change_playback_position_async(round(seconds * 10_000_000))
    return asyncio.run(write())


def open_island(width):
    """Rest the pointer on the top edge until the control center has settled."""
    trace = []
    move(width // 2 - 30, 200)
    time.sleep(.2)
    move(width // 2, 0)
    began = time.perf_counter()
    while time.perf_counter() - began < 4:
        island = next((w for w in windows() if w["title"] == "GlassDesk Island"), None)
        row = [round((time.perf_counter() - began) * 1000), island and island["visible"], island and island["rect"]]
        if not trace or trace[-1][1:] != row[1:]:
            trace.append(row)
        if island and island["visible"] and row[0] - trace[-1][0] > 600:
            break
        time.sleep(.03)
    return trace


def island_steps(width, record):
    record["island_trace"] = open_island(width)
    island = shown("GlassDesk Island")
    if not island:
        return
    left, top, right, bottom = island["rect"]
    margin = 40  # Shadow gutter around the card
    card = left + margin, top + margin
    unit = (right - left - 2 * margin) / 476

    def at(x, y):
        return round(card[0] + x * unit), round(card[1] + y * unit)

    move(*at(150, 26))
    time.sleep(2)
    shoot("3-controls", record)
    screen_capture(shown("GlassDesk Island"), "3-controls-on-screen")
    screen_capture(shown("GlassDesk Dock"), "3-dock-on-screen")
    session, before = playback()
    record["playback_before"] = before
    if before and before["seek"] and before["duration"] > 0:
        release = drag(at(170, 120), at(290, 123))
        time.sleep(.4)
        shoot("4-seeking", record)
        release()
        time.sleep(1.5)
        record["playback_after"] = playback()[1]
        shoot("5-seeked", record)
        restore_playback(session, before["position"])
    click(*at(330, 27))  # Weather
    time.sleep(1.5)
    shoot("6-weather", record)
    panel = shown("GlassDesk Island")
    if panel:
        click(round(panel["rect"][0] + margin + 25 * unit), at(0, 27)[1])  # Back
        time.sleep(1)
        shoot("7-back", record)


def clear_steps(width, height, record):
    """The glass over the bare wallpaper, then search and Settings. Every window comes back afterwards."""
    tray = bind(user, "FindWindowW", P, W.LPCWSTR, W.LPCWSTR)("Shell_TrayWnd", None)
    post(tray, 0x111, 419, 0)  # Minimize all
    time.sleep(2)
    try:
        if not shown("GlassDesk Dock"):
            action(1)
            time.sleep(1.5)
        shoot("c1-desktop", record)
        for window in windows():
            if window["visible"] and window["title"] in WIDE:
                screen_capture(window, "c1-screen-" + window["title"].split()[-1], 20)
        open_island(width)
        island = shown("GlassDesk Island")
        if island:
            move(island["rect"][0] + 150, island["rect"][1] + 64)
            time.sleep(1.5)
            screen_capture(shown("GlassDesk Island") or island, "c2-screen-Island", 20)
            unit = (island["rect"][2] - island["rect"][0] - 80) / 476
            click(round(island["rect"][0] + 40 + 412 * unit), round(island["rect"][1] + 40 + 24 * unit))  # Settings
            time.sleep(5)
            record["c3-settings"] = windows()
            for window in record["c3-settings"]:
                if window["visible"] and "Settings" in window["title"]:
                    screen_capture(window, "c3-settings", 0)
                    post(window["hwnd"], 0x10, 0, 0)
        move(width // 3, height // 2)
        time.sleep(1.5)
        dock = shown("GlassDesk Dock")
        if dock:
            click(dock["rect"][0] + 40 + 526, dock["rect"][1] + 40 + 36)  # Search
            time.sleep(1.5)
            record["c4-search"] = windows()
            search = shown("GlassDesk Search")
            if search:
                screen_capture(search, "c4-search", 20)
                click(width // 3, height // 2)  # Search closes on a click elsewhere
                time.sleep(1)
                record["search_closed"] = not shown("GlassDesk Search")
    finally:
        post(tray, 0x111, 416, 0)  # Undo minimize


WIDE = ("GlassDesk Dock", "GlassDesk Date", "GlassDesk Battery", "GlassDesk Weather", "GlassDesk Timer")


def shown(title, rows=None):
    return next((w for w in rows or windows() if w["title"] == title and w["visible"]), None)


def main(clear=False):
    bind(user, "SetProcessDpiAwarenessContext", W.BOOL, P)(P(-4))
    OUT.mkdir(exist_ok=True)
    record = {}
    width, height = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    try:
        if not windows():
            say("GlassDesk 3.5 is not running")
            return
        move(width // 3, height // 2)
        if not shown("GlassDesk Dock"):
            action(1)
        time.sleep(2.5)
        shoot("1-desktop", record)
        dock = shown("GlassDesk Dock")
        if dock:
            left, top, right, bottom = dock["rect"]
            move((left + right) // 2, (top + bottom) // 2)
            time.sleep(1)
            shoot("2-dock-hover", record)
        record["glyphs"] = glyphs()
        if clear:
            clear_steps(width, height, record)
            move(width // 3, height // 2)
            time.sleep(2)
        island_steps(width, record)
        move(width // 3, height // 2)
        time.sleep(2)
        shoot("9-after", record)
    finally:
        log = PROFILE / "settings-v09.render.log"
        if log.is_file():
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()[-220:]
            (OUT / "render.txt").write_text("\n".join(lines), encoding="utf-8")
        settings = PROFILE / "settings-v09.json"
        keys = ("dock_look", "island_look", "dock_glass", "island_glass", "widget_glass", "dock_icon", "dock_thickness",
                "dock_spacing", "dock_transparency", "opacity", "intensity", "radius", "island_trigger", "on_demand",
                "taskbar_mode", "widget_layout", "weather_city", "lens_frost", "lens_bend", "lens_width", "lens_light",
                "graphics_policy", "appearance", "material", "animation_speed", "topmost", "clock_topmost",
                "dock_autohide", "windows_behind_dock", "running_mark", "media_enabled", "win_tap", "overlay_hotkey")
        if settings.is_file():
            values = json.loads(settings.read_text(encoding="utf-8-sig"))
            record["settings"] = {key: values.get(key) for key in keys}
        record["screen"] = [width, height]
        (OUT / "windows.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
        say(f"Captured {len(list(OUT.glob('*.png')))} GlassDesk pictures")


if __name__ == "__main__":
    # A step file chooses what to run, so one shortcut serves every check.
    steps = ROOT / "try-build-steps.txt"
    chosen = steps.read_text(encoding="utf-8").split() if steps.is_file() else ["look"]
    if "taskbar" in chosen:
        import taskbar_check
        taskbar_check.main()
    if "dock" in chosen:
        import dock_check
        dock_check.main()
    if "look" in chosen or "clear" in chosen:
        main("clear" in chosen)
