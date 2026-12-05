"""Trace key delivery, retarget and private HWND readback without switching desktops."""

from contextlib import nullcontext
import ctypes as C
import csv
from pathlib import Path
from queue import Empty
import subprocess
import sys
from threading import Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]
FIELDS = ("case", "phase", "actual_phase", "show_ms", "target_ms", "endpoint_ms",
          "dispatch_ms", "paint_ms", "onset_ms", "hide_ms", "max_flush_ms", "backend")


def trace(repeats):
    from test_threading import private_desktop

    private_desktop()
    import tkinter as tk

    from test_live_contrast import print_window
    import island_host
    from island_panels import levels
    import system_levels as system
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
    desktop.place_island = lambda: surface.place(140, 60, *host.dimensions(), 1, True)
    media = island_host.Panel()
    media.id, media.priority = "media", 0
    media.size = lambda _: (176, 40)
    host.register(media)
    desktop.place_island()

    get_desktop = native.bind(native.user, "GetThreadDesktop", native.P, native.W.DWORD)
    get_thread = native.bind(C.windll.kernel32, "GetCurrentThreadId", native.W.DWORD)
    attach = native.bind(native.user, "SetThreadDesktop", native.BOOL, native.P)
    rect = native.bind(native.user, "GetWindowRect", native.BOOL, native.P, C.POINTER(native.W.RECT))
    handle = get_desktop(get_thread())
    accent = tuple(theme.color("accent")[:3])
    margin = surface.margin
    bar_x = margin + levels.PAD + levels.ICON + levels.GAP
    duration = island_host.TOKENS["motion"]["open_close_ms"] / 1000
    trials = iter([("startup", 0), ("after-hide", 0)] +
                  [(case, phase) for _ in range(repeats) for phase in (0, 30, 60, 90)
                   for case in ("collapse", "opening")])
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    observers, callbacks, errors = [], [], []
    primed = Event()
    row = {}
    show, poke, resize, expire = host.show, host.poke, host._resize, host._expire
    flush = native.flush_compositor
    original_keys = system._VolumeKeys
    paint = levels.LevelsPanel.paint
    volume_pressed = levels.LevelsPanel.volume_pressed
    level_changed = levels.LevelsPanel.level_changed

    def fail(_type, error, traceback):
        errors.append(error.with_traceback(traceback))
        root.quit()

    def record_resize():
        at = monotonic()
        if host.current() == "levels" and "delivered" in row:
            row.setdefault("target", at)
        resize()

    def record_request(panel_id, request, *args, **kwargs):
        if panel_id == "levels" and "delivered" in row:
            row.setdefault("show", monotonic())
        return request(panel_id, *args, **kwargs)

    def record_expire(panel_id):
        if panel_id == "levels" and "key" in row:
            row["hide"] = monotonic()
        expire(panel_id)
        if panel_id == "levels" and "hide" in row:
            root.after(220, finish)

    def record_flush():
        started = monotonic()
        result = flush()
        row["max_flush_ms"] = max(row.get("max_flush_ms", 0), (monotonic() - started) * 1000)
        return result

    def record_paint(panel, host, canvas):
        sufficient = row.get("case") != "opening" or panel._bar_level(monotonic()) >= .81
        if "key" in row and sufficient:
            row.setdefault("paint", monotonic())
        paint(panel, host, canvas)

    def record_change(panel, kind, value, muted):
        if "endpoint" in row and abs(value - .82) < .001:
            row.setdefault("dispatch", monotonic())
        level_changed(panel, kind, value, muted)

    def record_key(panel, startup, pressed_at):
        row["delivered"] = pressed_at
        volume_pressed(panel, startup, pressed_at)

    def create_keys(*args):
        observers.append(original_keys(*args))
        return observers[-1]

    def volume_changes(_endpoint, changed):
        callbacks.append(changed)
        return nullcontext()

    def readback(sample):
        bounds = native.W.RECT()
        assert rect(surface.hwnd, C.byref(bounds))
        width = bounds.right - bounds.left - 2 * margin
        height = bounds.bottom - bounds.top - 2 * margin
        image = print_window(native, surface.hwnd, (470, 170))
        after = native.W.RECT()
        assert rect(surface.hwnd, C.byref(after))
        # During opening the actual texture may have been captured anywhere
        # between the two bounds samples. Use the wider denominator so the
        # readback cannot mistake the old level for the new one.
        width = max(width, after.right - after.left - 2 * margin)
        height_after = after.bottom - after.top - 2 * margin
        usable = width - levels.PAD - (bar_x - margin)
        ys = {margin + h // 2 for h in (height, height_after)}
        filled = max(sum(max(abs(a - b) for a, b in zip(image.getpixel((x, y)), accent)) <= 8
                         for x in range(bar_x, bar_x + usable)) for y in ys)
        # QA's two-percent endpoint step is visible when the bar crosses 81%.
        return filled >= (round(.81 * usable) if sample["case"] == "opening" else 20)

    def drive(sample, delay):
        try:
            assert attach(handle)
            sleep(max(0, sample["began"] + delay - monotonic()))
            sample["key"] = monotonic()
            data = system._KeyData(vk=0xAF)
            observers[0].observe(0, 0x100, C.addressof(data))
            due = sample["key"] + .035
            while monotonic() < sample["key"] + .6:
                if "endpoint" not in sample and monotonic() >= due:
                    sample["endpoint"] = monotonic()
                    callbacks[0](.82, False)
                if "onset" not in sample and "paint" in sample and readback(sample):
                    sample["onset"] = monotonic()
                if "onset" in sample and "endpoint" in sample:
                    return
                sleep(.003)
        except Exception as error:
            errors.append(error)

    def start():
        nonlocal row
        trial = next(trials, None)
        if trial is None:
            root.quit()
            return
        case, phase = trial
        row = {"case": case, "phase": phase}
        panel._last_activity = None
        if case == "collapse":
            host.show("levels")
            root.after(230, begin, host.hide, "levels")
        elif case == "opening":
            panel.level = .78
            panel._duration = 0
            panel.kind = "volume"
            begin(host.show, "levels")
            root.after(12, callbacks[0], .80, False)
        else:
            begin()

    def begin(action=None, *args):
        row["began"] = monotonic()
        thread = Thread(target=drive, args=(row, duration * row["phase"] / 100), daemon=True)
        # Launch at the start so a zero-percent key queues during the first frame.
        thread.start()
        if action:
            action(*args)

    def finish():
        key = row["delivered"]
        result = {field: row.get(field, "") for field in FIELDS}
        for field in ("show", "target", "paint", "onset", "hide", "endpoint", "dispatch"):
            if field in row:
                result[field + "_ms"] = round((row[field] - key) * 1000, 2)
        result["actual_phase"] = round((key - row["began"]) / duration * 100, 1)
        result["max_flush_ms"] = round(row.get("max_flush_ms", 0), 2)
        result["backend"] = "composition" if surface.target else "layered"
        writer.writerow(result)
        sys.stdout.flush()
        start()

    def poll():
        while True:
            try:
                action, args = host._actions.get_nowait()
            except Empty:
                break
            action(*args)
        root.after(25, poll)

    root.report_callback_exception = fail
    host.show = lambda panel_id, **kw: record_request(panel_id, show, **kw)
    host.poke = lambda panel_id: record_request(panel_id, poke)
    host._resize, host._expire = record_resize, record_expire
    with (
        patch.object(theme, "_actions", host._actions),
        patch.object(native, "flush_compositor", record_flush),
        patch.multiple(system, _com=nullcontext, _audio_devices=lambda: nullcontext("devices"),
                       _endpoint=lambda _: nullcontext("probe"),
                       _default_changes=lambda *_: nullcontext(),
                       _volume_changes=volume_changes, _read_volume=lambda _: (.78, False),
                       _watch_brightness=lambda *_: None),
        patch.object(system._VolumeKeys, "run"),
        patch.object(system, "_VolumeKeys", side_effect=create_keys),
        patch.multiple(levels.LevelsPanel, paint=record_paint, level_changed=record_change,
                       volume_pressed=record_key),
    ):
        panel = levels.LevelsPanel(host)
        host.register(panel)
        for subscription in system._subscribers:
            system._listener.jobs.put(lambda *_: primed.set())
        assert primed.wait(2)
        root.after(1, poll)
        root.after(250, start)
        root.after(round((10 + (2 + repeats * 8) * 2.4) * 1000), root.quit)
        try:
            root.mainloop()
            if errors:
                raise errors[0]
            assert next(trials, None) is None
        finally:
            host.close()
            surface.close()
            root.destroy()


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        trace(int(sys.argv[2]))
    else:
        result = subprocess.run([sys.executable, __file__, "--child", sys.argv[1]],
                                capture_output=True, text=True,
                                creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS
                                | subprocess.CREATE_NO_WINDOW)
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        raise SystemExit(result.returncode)
