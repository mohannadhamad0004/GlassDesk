"""Refresh-synchronised captures for input-driven motion and widget alignment."""

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
import json
from time import perf_counter, sleep

import numpy as np
from PIL import Image

from . import pixels, review_pixels, runtime
from .display import BitmapInfo, bind
from .widget_checks import geometry, wait_for


class DwmTiming(C.Structure):
    # DWM_TIMING_INFO is packed to one-byte alignment in dwmapi.h.
    _pack_ = 1
    _fields_ = [
        ("size", W.UINT), ("refresh_numerator", W.UINT), ("refresh_denominator", W.UINT),
        ("refresh_period_qpc", C.c_uint64), ("compose_rate", W.UINT * 2),
        ("vblank_qpc", C.c_uint64), ("refresh", C.c_uint64), ("dx_refresh", W.UINT),
        ("compose_qpc", C.c_uint64), ("frame", C.c_uint64), ("dx_present", W.UINT),
        ("refresh_frame", C.c_uint64), ("frame_submitted", C.c_uint64), ("dx_submitted", W.UINT),
        ("frame_confirmed", C.c_uint64), ("dx_confirmed", W.UINT),
        ("refresh_confirmed", C.c_uint64), ("dx_refresh_confirmed", W.UINT),
        ("frames_late", C.c_uint64), ("frames_outstanding", W.UINT),
        ("window_counters", C.c_uint64 * 21),
    ]


@contextmanager
def sampler(desktop, box, frame_clock=perf_counter):
    """Reuse a small screen DIB so capture can keep up with DwmFlush."""
    x, y, right, bottom = box
    size = right - x, bottom - y
    width, height = size
    gdi = desktop.gdi
    get_dc = bind(desktop.user, "GetDC", W.HDC, W.HWND)
    release = bind(desktop.user, "ReleaseDC", C.c_int, W.HWND, W.HDC)
    screen = get_dc(None)
    dc = bind(gdi, "CreateCompatibleDC", W.HDC, W.HDC)(screen)
    bits = C.c_void_p()
    info = BitmapInfo(C.sizeof(BitmapInfo), width, -height, 1, 32)
    bitmap = bind(gdi, "CreateDIBSection", W.HBITMAP, W.HDC, C.POINTER(BitmapInfo), W.UINT,
                  C.POINTER(C.c_void_p), W.HANDLE, W.DWORD)(dc, C.byref(info), 0, C.byref(bits), None, 0)
    select = bind(gdi, "SelectObject", W.HANDLE, W.HDC, W.HANDLE)
    delete_dc = bind(gdi, "DeleteDC", W.BOOL, W.HDC)
    blit = bind(gdi, "BitBlt", W.BOOL, W.HDC, C.c_int, C.c_int, C.c_int, C.c_int,
                W.HDC, C.c_int, C.c_int, W.DWORD)
    old = None
    try:
        if not (screen and dc and bitmap):
            raise OSError("Could not allocate the motion capture region")
        old = select(dc, bitmap)

        def grab():
            desktop.flush()
            # SRCCOPY | CAPTUREBLT includes layered fallback surfaces.
            if not blit(dc, 0, 0, width, height, screen, x, y, 0x40CC0020):
                raise C.WinError(C.get_last_error())
            gdi.GdiFlush()
            stamp = frame_clock()
            return stamp, Image.frombytes("RGB", size, C.string_at(bits, width * height * 4), "raw", "BGRX")

        yield grab
    finally:
        if old:
            select(dc, old)
        if bitmap:
            desktop.delete_bitmap(bitmap)
        if dc:
            delete_dc(dc)
        if screen:
            release(None, screen)


def frame_timing(desktop):
    timing = DwmTiming(size=C.sizeof(DwmTiming))
    get_timing = bind(desktop.dwm, "DwmGetCompositionTimingInfo", C.c_long, W.HWND, C.POINTER(DwmTiming))
    frequency = C.c_int64()
    kernel = C.WinDLL("kernel32")
    if not bind(kernel, "QueryPerformanceFrequency", W.BOOL, C.POINTER(C.c_int64))(C.byref(frequency)):
        raise OSError("Windows performance frequency unavailable")

    def read():
        code = get_timing(None, C.byref(timing))
        if code or not timing.refresh_numerator or not timing.vblank_qpc:
            raise OSError(f"DWM refresh timing unavailable (HRESULT 0x{code & 0xffffffff:08x})")
        return timing.vblank_qpc

    start = read()
    period_ms = 1000 * timing.refresh_denominator / timing.refresh_numerator
    return period_ms, lambda: (read() - start) / frequency.value


def record(grab, action, duration=.48):
    frames = [grab()]
    deadline = perf_counter() + duration
    action()
    while perf_counter() < deadline:
        frames.append(grab())
    return frames


def save_preview(frames, path):
    images = [frame for _, frame in frames]
    durations = [max(10, round((next_stamp - stamp) * 1000 / 10) * 10)
                 for (stamp, _), (next_stamp, _) in zip(frames, frames[1:])]
    images[0].save(path, save_all=True, append_images=images[1:], duration=[*durations, 350], loop=0)


def transition(frames, refresh_ms, path, easing=None):
    # Signed projection along the measured start/end difference rejects
    # independent changes such as a clock tick or cursor hover controls.
    initial, final = (pixels.rgb(frames[index][1]) for index in (0, -1))
    difference = final - initial
    usable = np.max(abs(difference), axis=2) >= 8
    vector = difference[usable]
    energy = float(np.sum(vector ** 2))
    samples = []
    if int(usable.sum()) >= 20 and energy:
        samples = [[(stamp - frames[0][0]) * 1000,
                    float(np.sum((pixels.rgb(frame)[usable] - initial[usable]) * vector) / energy)]
                   for stamp, frame in frames]
    row = review_pixels.motion(samples, refresh_ms, easing=easing)
    row.update(captured_frames=len(frames), changed_pixels=int(usable.sum()), trace=samples)
    for name, index in (("start", 0), ("middle", min(6, len(frames) - 1)), ("end", -1)):
        frames[index][1].save(path.with_name(f"{path.name}-{name}.png"))
    if "duration_ms" in row:
        row["summary"] = (f"{row['duration_ms']:.1f} ms measured, "
                          f"{row['estimated_full_duration_ms']:.1f} ms estimated full duration, "
                          f"{row['stutter_gaps']} stutter gaps, {row['capture_gap_count']} unverified gaps")
    else:
        row["summary"] = f"{len(frames)} frames, {row['reason']}"
    return row


def window_clock(app, state):
    hwnd = app.window("GlassDesk Clock")
    observed = wait_for(lambda: geometry(state, hwnd))
    if not observed:
        raise RuntimeError("Clock observer did not publish geometry")
    return observed["position"]


def probe_motion(desktop, target, command, env, scratch, out, readings, easing=None):
    profile, state = (scratch / name for name in ("motion.json", "motion.geometry.json"))
    runtime.profile(profile, hidden=True, only_widget="clock", center=(desktop.box, 1), lock_widgets=True)
    position = json.loads(profile.read_text(encoding="utf-8"))
    position.update(animation_speed=100, clock_seconds=False, startup_animation=False)
    profile.write_text(json.dumps(position), encoding="utf-8")
    pointer = desktop.pointer()
    try:
        left, top, _, _ = desktop.box
        desktop.move_pointer(left + 5, top + 5)
        fixture = Image.new("RGB", (32, 32), (128, 128, 128))
        with desktop.plate(fixture), runtime.launch(
                desktop, [*command(profile, state), "--positions-only"], target, env, out / "logs/motion.txt") as app:
            def recovery_window():
                return next((hwnd for hwnd, (_, title) in app.windows().items()
                             if title == "GlassDesk Recovery"), None)

            hwnd = wait_for(recovery_window)
            if not hwnd:
                raise RuntimeError("GlassDesk Recovery window was not found")

            def toggle():
                if not desktop.post(hwnd, 0x0312, 1, (0x47 << 16) | 3):  # WM_HOTKEY, Ctrl+Alt+G
                    raise OSError("Could not post Ctrl+Alt+G to GlassDesk Recovery")

            sleep(.5)
            toggle()
            x, y, w, h = window_clock(app, state)
            sleep(.4)
            period, clock = frame_timing(desktop)
            with sampler(desktop, (x - 25, y - 25, x + w + 25, y + h + 25), clock) as grab:
                require_fixture(grab, 128)
                actions = (("close", toggle), ("open", toggle),
                           ("hover", lambda: desktop.move_pointer(x + w // 2, y + h // 2)),
                           ("press", lambda: desktop.button("left-down")))
                for name, action in actions:
                    frames = record(grab, action)
                    readings[name] = transition(frames, period, out / "review" / name, easing)
                    if name in ("open", "close"):
                        save_preview(frames, out / "review" / f"{name}.gif")
    finally:
        desktop.button("left-up")
        desktop.move_pointer(*pointer)


def require_fixture(grab, gray):
    def ready():
        _, frame = grab()
        coordinates = ((0, 0), (frame.width - 1, 0),
                       (0, frame.height - 1), (frame.width - 1, frame.height - 1))
        return sum(all(abs(value - gray) <= 8 for value in frame.getpixel(point)) for point in coordinates) >= 3

    if not wait_for(ready, 3):
        raise RuntimeError("The flat motion fixture is occluded")


def image_box(frame, background):
    # On the neutral fixture both shadow casters change luma only. Detect
    # the blue tint on the Clock card, with headroom for one-level rounding.
    values = pixels.rgb(frame)
    blue_tint = values[:, :, 2] - values[:, :, 0]
    mask = (blue_tint >= 3) & (np.max(abs(values - background), axis=2) >= 8)
    ys = np.flatnonzero(np.sum(mask, axis=1) >= 30)
    xs = np.flatnonzero(np.sum(mask, axis=0) >= 30)
    return [int(xs[0]), int(ys[0]), int(xs[-1] - xs[0] + 1), int(ys[-1] - ys[0] + 1)] if len(xs) and len(ys) else None


def drag_frames(desktop, grab, start, delta):
    desktop.move_pointer(*start)
    sleep(.22)
    desktop.button("left-down")
    try:
        frames = []
        for step in range(1, 13):
            desktop.move_pointer(*(p + round(d * step / 12) for p, d in zip(start, delta)))
            frame = grab()
            end = frame[0] + .022
            while frame[0] < end:
                frames.append(frame)
                frame = grab()
            frames.append(frame)
        return frames
    finally:
        desktop.button("left-up")
        desktop.move_pointer(5, 5)
        sleep(.25)


def probe_alignment(desktop, target, command, env, scratch, out, readings):
    profile, state, trace = (scratch / name for name in ("align.json", "align.geometry.json", "align.jsonl"))
    runtime.profile(profile, only_widget="clock", center=(desktop.box, 1))
    cfg = json.loads(profile.read_text(encoding="utf-8"))
    cfg.update(animation_speed=0, clock_seconds=False, widget_snap=False)
    profile.write_text(json.dumps(cfg), encoding="utf-8")
    pointer = desktop.pointer()
    gray = 128
    try:
        fixture = Image.new("RGB", (32, 32), (gray,) * 3)
        with desktop.plate(fixture), runtime.launch(
                desktop, [*command(profile, state), "--positions-only", "--scene", str(trace)], target, env,
                out / "logs/alignment.txt") as app:
            hwnd = app.window("GlassDesk Clock")
            for name, delta in (("drag", (84, 54)), ("resize", (72, 48))):
                x, y, w, h = window_clock(app, state)
                left, top = x - 34, y - 34
                box = (left, top, x + w + 125, y + h + 110)
                point = (x + 28, y + 15) if name == "drag" else (x + w - 12, y + h - 12)
                with sampler(desktop, box) as grab:
                    require_fixture(grab, gray)
                    frames = drag_frames(desktop, grab, point, delta)
                scenes = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
                stamps = np.array([stamp for stamp, _ in scenes])
                aligned, visual_rows, seen = [], [], []
                for stamp, frame in frames:
                    index = int(np.searchsorted(stamps, stamp, side="right")) - 1
                    candidates = [scenes[i][1] for i in (index, index - 1) if i >= 0 and scenes[i][1]]
                    observed = image_box(frame, gray)
                    # A frame can reflect the scene submitted one compositor
                    # cycle earlier. Use the closest of those two submissions.
                    def screen_edges(box):
                        x, y, width, height = box
                        return x, y, x + width, y + height

                    errors = [max(abs(a - round(b)) for a, b in zip(
                        screen_edges(observed), screen_edges((x-left, y-top, w, h))))
                        for sample in candidates for x, y, w, h in sample[:1]] if observed else []
                    error = min(errors, default=None)
                    matched = candidates[errors.index(error)] if errors else []
                    aligned.append(matched)
                    visual_rows.append([stamp - frames[0][0], observed, error])
                    if observed:
                        seen.append(tuple(observed))
                row = review_pixels.alignment(aligned)
                image_error = max((entry[2] for entry in visual_rows if entry[2] is not None), default=None)
                row.update(raster_frames=len(seen), raster_distinct_boxes=len(set(seen)),
                           max_raster_error_px=image_error, samples=visual_rows)
                row["pass"] = (row["pass"] and len(seen) == len(frames) and len(set(seen)) >= 3
                               and image_error is not None and image_error <= 1)
                row["summary"] = (f"{len(frames)} frames, {len(set(seen))} raster boxes, "
                                  f"{row['max_error_px']} px scene / {image_error} px raster max error")
                readings[name] = row
                for label, index in (("first", 0), ("middle", len(frames) // 2), ("last", -1)):
                    frames[index][1].save(out / "review" / f"{name}-{label}.png")
                if name == "drag":
                    save_preview(frames, out / "review" / "drag.gif")
    finally:
        desktop.move_pointer(*pointer)
