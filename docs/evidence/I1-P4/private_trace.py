"""Measure repeated volume keys on an inactive Windows desktop."""

import argparse
import asyncio
from contextlib import ExitStack, nullcontext
import csv
import ctypes as C
from pathlib import Path
from queue import Empty
import subprocess
import sys
from threading import Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
MARKS = ("ui", "endpoint_emit", "endpoint_ui", "paint", "submitted",
         "frame", "motion_target", "hide")


def run(source, pairs, primary, output):
    sys.path[:0] = [str(source / "tests"), str(source / "src")]
    from test_threading import private_desktop

    private_desktop()
    import tkinter as tk

    import island_host
    from island_panels import levels
    import system_levels as system
    from PIL import Image
    from winrt.windows.graphics.capture import Direct3D11CaptureFramePool, GraphicsCaptureItem
    from winrt.windows.graphics.directx import DirectXPixelFormat
    from winrt.windows.graphics.directx.direct3d11.interop import create_direct3d11_device
    from winrt.windows.graphics.imaging import BitmapAlphaMode, SoftwareBitmap
    from winrt.windows.storage.streams import Buffer
    import theme

    native = island_host.native
    native.enable_dpi()
    assert native.gdiplus_ready()
    root = tk.Tk()
    root.withdraw()
    desktop = SimpleNamespace(root=root, cfg={"animation_speed": 100}, scale=1,
                              contrast=False, background=lambda *_: None)
    host = island_host.IslandHost(desktop)
    surface = host.surface
    surface.style("#101820", 65, 24, "#242424", color_mode="dark")
    media = island_host.Panel()
    media.id, media.priority = "media", 0
    media.size = lambda _: (206, 64)
    host.register(media)
    duration = island_host.MORPH_MS / 1000
    accent = theme.color("accent")[:3]
    get_desktop = native.bind(native.user, "GetThreadDesktop", native.P, native.W.DWORD)
    get_thread = native.bind(C.windll.kernel32, "GetCurrentThreadId", native.W.DWORD)
    attach = native.bind(native.user, "SetThreadDesktop", native.BOOL, native.P)
    handle = get_desktop(get_thread())
    errors, keys, callbacks = [], [], []
    primed, open_started = Event(), Event()
    row = None
    owner = None
    trials = iter(
        [("pair", (0, 20, 40, 100)[i % 4]) for i in range(pairs)]
        + [(("first-after-start", *("after-hide",) * 7, "before-mid-morph", "mid-morph")[i % 10],
            40 if i % 10 == 9 else 0) for i in range(primary)]
    )
    original_key = levels.LevelsPanel.volume_pressed
    original_change = levels.LevelsPanel.level_changed
    original_draw = surface.draw_content
    original_expire = host._expire
    original_hook = system._VolumeKeys

    def create_keys(*args):
        observer = original_hook(*args)
        keys.append(observer)
        return observer

    def volume_changes(_endpoint, changed):
        callbacks.append(changed)
        return nullcontext()

    def place():
        size = host.dimensions()
        surface.place(140, 60, *size, 1, True)
        if row and not row.get("preparing") and host.current() == "levels" and size == panel.size(1):
            row.setdefault("motion_target", monotonic())

    def key_down(panel, startup, pressed_at, *args):
        if row and pressed_at >= row.get("key", float("inf")):
            row.setdefault("ui", monotonic())
        original_key(panel, startup, pressed_at, *args)

    def on_change(panel, kind, value, muted):
        if row and value == row["endpoint_value"] and "endpoint_emit" in row:
            row.setdefault("endpoint_ui", monotonic())
        original_change(panel, kind, value, muted)

    def draw(*args, **kwargs):
        sample = row
        if sample and host.current() == "levels":
            at = monotonic()
            fill = panel._bar_level(at)
            qualifies = fill is not None and fill >= sample["threshold"]
        else:
            qualifies = False
        original_draw(*args, **kwargs)
        if qualifies and "key" in sample:
            sample.setdefault("paint", at)
            sample.setdefault("submitted", monotonic())

    def expire(panel_id):
        if row and panel_id == "levels" and "key" in row:
            row["hide"] = monotonic()
            row["final_error_pp"] = abs(panel.level - row["endpoint_value"]) * 100
        original_expire(panel_id)

    async def frame_image(frame):
        with await SoftwareBitmap.create_copy_from_surface_async(
                frame.surface, BitmapAlphaMode.PREMULTIPLIED) as bitmap:
            size = bitmap.pixel_width, bitmap.pixel_height
            buffer = Buffer(size[0] * size[1] * 4)
            bitmap.copy_to_buffer(buffer)
            return Image.frombytes("RGBA", size, bytes(buffer), "raw", "BGRA")

    def readback(sample):
        frame = pool.try_get_next_frame()
        if frame is None:
            return False
        with frame:
            # The frame clock uses the same Windows performance counter.
            composed_at = frame.system_relative_time.total_seconds()
            if composed_at < sample["paint"]:
                return False
            image = asyncio.run(frame_image(frame))
        # Tint bounds at the center are encoded in the captured frame itself,
        # so the denominator follows the captured geometry during the morph.
        window_mid = margin + 24
        width = next((x - margin + 1 for x in range(390, track_x, -1)
                      if image.getpixel((x, window_mid))[3] >= 150), 0)
        height = next((y - margin + 1 for y in range(160, window_mid, -1)
                       if image.getpixel((margin + 100, y))[3] >= 150), 0)
        track = width - levels.PAD - (track_x - margin)
        if track <= 0 or height <= 0:
            return False
        y = margin + height // 2
        filled = sum(max(abs(a - b) for a, b in zip(image.getpixel((x, y)), accent)) <= 8
                     for x in range(track_x, track_x + track))
        if filled >= round(sample["threshold"] * track):
            sample["frame"] = composed_at
            return True
        return False

    def press(vk, sample=None):
        data = system._KeyData(vk=vk)
        if sample is not None:
            sample["key"] = monotonic()
        keys[0].observe(0, 0x100, C.addressof(data))

    def drive(sample):
        try:
            assert attach(handle)
            if sample["case"] == "pair":
                press(0xAF)
                assert open_started.wait(.5)
                start = sample["morph_begin"]
                due = start + (duration * sample["phase"] / 100 if sample["phase"] < 100 else .20)
                first_endpoint = start + .008
                if first_endpoint < due:
                    sleep(max(0, first_endpoint - monotonic()))
                    callbacks[0](.80, False)
                sleep(max(0, due - monotonic()))
                press(0xAF, sample)
                if first_endpoint >= due:
                    sleep(max(0, first_endpoint - monotonic()))
                    callbacks[0](.80, False)
            else:
                sleep(max(0, sample["scheduled"] - monotonic()))
                press(sample["vk"], sample)
            endpoint_due = sample["key"] + .018
            while monotonic() < sample["key"] + .45:
                if "endpoint_emit" not in sample and monotonic() >= endpoint_due:
                    sample["endpoint_emit"] = monotonic()
                    callbacks[0](sample["endpoint_value"], False)
                if "submitted" in sample and "frame" not in sample:
                    readback(sample)
                if "endpoint_emit" in sample and "frame" in sample:
                    return
                sleep(.003)
        except Exception as error:
            errors.append(error)

    def resize():
        resize_original()
        if row and not row.get("preparing") and host.current() == "levels" and "morph_begin" not in row:
            row["morph_begin"] = host._morph.began
            open_started.set()

    def start(writer):
        nonlocal row, owner
        if owner is not None:
            assert not owner.is_alive()
            result = {field: row.get(field, "") for field in writer.fieldnames}
            for mark in MARKS:
                if mark in row:
                    origin = row["morph_begin"] if mark == "motion_target" else row["key"]
                    result[mark + "_ms"] = round((row[mark] - origin) * 1000, 3)
            if row["case"] == "pair":
                result["actual_phase"] = round((row["key"] - row["morph_begin"]) / duration * 100, 2)
            result["backend"] = "composition" if surface.target else "layered"
            writer.writerow(result)
            stream.flush()
        trial = next(trials, None)
        if errors or trial is None:
            root.quit()
            return
        case, phase = trial
        level = .80 if case == "after-hide" and writer.line_num % 2 else .78
        row = {"trial": writer.line_num, "case": case, "phase": phase,
               "vk": 0xAE if level == .80 else 0xAF,
               "threshold": .81 if case == "pair" else .75,
               "endpoint_value": .82 if case == "pair" else .78 if level == .80 else .80}
        panel._volume = (level, False) if case != "first-after-start" else (None, False)
        open_started.clear()
        if case == "mid-morph":
            row["preparing"] = True
            host.show("levels")
            root.after(195, start_during_collapse, row)
        else:
            row["scheduled"] = monotonic()
            owner = Thread(target=drive, args=(row,), daemon=True)
            owner.start()
        writer.line_num += 1
        root.after(2120, start, writer)

    def start_during_collapse(sample):
        nonlocal owner
        host.hide("levels")
        sample["preparing"] = False
        sample["scheduled"] = host._morph.began + .06
        owner = Thread(target=drive, args=(sample,), daemon=True)
        owner.start()

    def poll():
        while True:
            try:
                callback, args = host._actions.get_nowait()
            except Empty:
                break
            callback(*args)
        root.after(25, poll)

    def fail(_type, error, traceback):
        errors.append(error.with_traceback(traceback))
        root.quit()

    root.report_callback_exception = fail
    resize_original = host._resize
    host._resize = resize
    desktop.place_island = place
    host._expire = expire
    surface.draw_content = draw
    place()
    margin = surface.margin
    track_x = margin + levels.PAD + levels.ICON + levels.GAP
    with (
        ExitStack() as stack,
        output.open("w", encoding="utf-8", newline="") as stream,
        patch.object(theme, "_actions", host._actions),
        patch.multiple(system, _com=nullcontext, _audio_devices=lambda: nullcontext("devices"),
                       _endpoint=lambda _: nullcontext("probe"), _default_changes=lambda *_: nullcontext(),
                       _volume_changes=volume_changes, _read_volume=lambda _: (.78, False),
                       _watch_brightness=lambda *_: None),
        patch.object(system._VolumeKeys, "run"),
        patch.object(system, "_VolumeKeys", side_effect=create_keys),
        patch.multiple(levels.LevelsPanel, level_changed=on_change, volume_pressed=key_down),
    ):
        assert surface.target, surface.renderer_error
        # Capture only the composition visual on the inactive desktop.
        surface.root_visual.size = (420, 200)
        item = GraphicsCaptureItem.create_from_visual(surface.root_visual)
        device = stack.enter_context(create_direct3d11_device())
        pool = stack.enter_context(Direct3D11CaptureFramePool.create_free_threaded(
            device, DirectXPixelFormat.B8_G8_R8_A8_UINT_NORMALIZED, 4, item.size))
        session = stack.enter_context(pool.create_capture_session(item))
        session.is_cursor_capture_enabled = False
        session.start_capture()
        panel = levels.LevelsPanel(host)
        host.register(panel)
        system._listener.jobs.put(lambda *_: primed.set())
        assert primed.wait(2)
        writer = csv.DictWriter(stream, ("trial", "case", "phase", "actual_phase", "backend",
                                        *(mark + "_ms" for mark in MARKS), "final_error_pp"))
        writer.writeheader()
        writer.line_num = 1
        root.after(25, poll)
        root.after(250, start, writer)
        try:
            root.mainloop()
            if errors:
                raise errors[0]
        finally:
            host.close()
            surface.close()
            root.destroy()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "--child":
        raise SystemExit(subprocess.call(
            [sys.executable, __file__, "--child", *sys.argv[1:]],
            creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--pairs", type=int, default=30)
    parser.add_argument("--primary", type=int, default=30)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.source, args.pairs, args.primary, args.output)
