"""Private Win32 timing probe. Run below normal from the repository root."""

from contextlib import contextmanager, nullcontext
import ctypes as C
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
import sys
from threading import Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]


def trace():
    from test_live_contrast import print_window
    from test_threading import private_desktop

    private_desktop()
    import tkinter as tk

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
    host.surface.style("#101820", 65, 24, "#242424", color_mode="dark")
    desktop.place_island = lambda: host.surface.place(140, 60, *host.dimensions(), 1, True)
    media = island_host.Panel()
    media.id = "media"
    media.priority = 0
    media.size = lambda _: (120, 40)
    host.register(media)
    desktop.place_island()

    user = native.user
    current_desktop = native.bind(user, "GetThreadDesktop", native.W.HANDLE, native.W.DWORD)
    current_thread = native.bind(C.windll.kernel32, "GetCurrentThreadId", native.W.DWORD)
    attach = native.bind(user, "SetThreadDesktop", native.W.BOOL, native.W.HANDLE)
    private_handle = current_desktop(current_thread())
    accent = tuple(theme.color("accent")[:3])
    captures = SimpleQueue()
    captured_at = SimpleQueue()
    capture_ready = Event()

    def readback():
        if not attach(private_handle):
            captured_at.put(C.WinError())
            capture_ready.set()
            return
        capture_ready.set()
        while (key_at := captures.get()) is not None:
            until = key_at + .35
            while monotonic() < until:
                image = print_window(native, host.surface.hwnd, (430, 145))
                at = monotonic()
                margin = host.surface.margin
                x = margin + 65
                if any(all(all(abs(a - b) <= 8 for a, b in zip(image.getpixel((col, y)), accent))
                           for col in range(x, x + 30))
                       for y in range(margin + 15, margin + 30)):
                    captured_at.put(at)
                    break
                sleep(.005)
            else:
                captured_at.put(RuntimeError("No accent bar in the private HWND readback"))

    capture_thread = Thread(target=readback, daemon=True)
    capture_thread.start()
    assert capture_ready.wait(2)

    handle_ready = Event()
    audio = []
    registered = system._registered

    @contextmanager
    def register(interface, register_slot, unregister_slot, listener):
        if interface != "probe":
            with registered(interface, register_slot, unregister_slot, listener):
                yield
            return
        audio.append(listener)
        handle_ready.set()
        try:
            yield
        finally:
            listener.release(None)

    def endpoint(value):
        readings.append(monotonic())
        listener = audio[0]
        data = system._VolumeNotification(level=value)
        listener.functions[3](listener.pointer, C.byref(data))

    original_keys = system._VolumeKeys

    def keys(*args):
        key_observer.append(original_keys(*args))
        return key_observer[0]

    key_observer = []
    rows = []
    names = iter(("first-after-start", "after-hide", "repeated"))
    failures = []
    keys_at, readings, timer_at, paints, tracked = [], [], [], [], []
    started = 0.0
    name = ""
    poke, resize = host.poke, host._resize
    paint, changed = levels.LevelsPanel.paint, levels.LevelsPanel.level_changed

    def key():
        keys_at.append(monotonic())
        data = system._KeyData(vk=0xAF)
        key_observer[0].observe(0, 0x100, C.addressof(data))

    def record_poke(panel_id):
        poke(panel_id)
        if panel_id == "levels":
            timer_at.append(monotonic())

    def record_paint(panel, host, canvas):
        paint(panel, host, canvas)
        if keys_at and canvas.width >= 130 and panel.level is not None:
            paints.append(monotonic())

    def record_change(panel, kind, value, muted):
        changed(panel, kind, value, muted)
        if host.current() == "levels":
            assert abs(panel.level - value) < .00001
            tracked.append(monotonic())

    def record_resize():
        collapse = name and keys_at and host.current() == "media"
        at = monotonic()
        resize()
        if collapse:
            assert tracked and len(tracked) == len(readings), (tracked, readings)
            assert paints
            onset = captured_at.get_nowait()
            if isinstance(onset, Exception):
                raise onset
            ms = lambda t: round((t - started) * 1000, 2)
            rows.append((name, [ms(t) for t in keys_at], [ms(t) for t in readings],
                         [ms(t) for t in timer_at], ms(paints[0]), ms(onset), ms(at),
                         round((at - keys_at[-1]) * 1000, 2)))
            root.after(340, trial)

    def poll():
        while True:
            try:
                action, args = host._actions.get_nowait()
            except Empty:
                break
            action(*args)
        root.after(25, poll)

    def trial():
        nonlocal name, started
        name = next(names, "")
        if not name:
            root.quit()
            return
        assert host.current() == "media" and host._morph_timer is None
        for events in (keys_at, readings, timer_at, paints, tracked):
            events.clear()
        started = monotonic()
        key()
        captures.put(keys_at[0])
        root.after(180 if name == "first-after-start" else 70, endpoint, .82)
        if name == "repeated":
            root.after(520, key)
            root.after(690, endpoint, .86)
            root.after(1010, key)
            root.after(1190, endpoint, .90)

    def failed(_type, error, traceback):
        failures.append(error.with_traceback(traceback))
        root.quit()

    root.report_callback_exception = failed
    host.poke, host._resize = record_poke, record_resize
    with (
        patch.object(theme, "_actions", host._actions),
        patch.multiple(system, _com=nullcontext, _audio_devices=lambda: nullcontext("devices"),
                       _endpoint=lambda _: nullcontext("probe"),
                       _default_changes=lambda *_: nullcontext(),
                       _registered=register, _read_volume=lambda _: (.78, False),
                       _watch_brightness=lambda *_: None),
        patch.object(system._VolumeKeys, "run"),
        patch.object(system, "_VolumeKeys", side_effect=keys),
        patch.multiple(levels.LevelsPanel, paint=record_paint, level_changed=record_change),
    ):
        host.register(levels.LevelsPanel(host))
        assert handle_ready.wait(2)
        root.after(5, poll)
        root.after(100, trial)
        root.after(12000, root.quit)
        try:
            root.mainloop()
            if failures:
                raise failures[0]
            assert len(rows) == 3, rows
            for row in rows:
                print(*row, sep=" | ", flush=True)
        finally:
            captures.put(None)
            capture_thread.join(timeout=1)
            host.close()
            host.surface.close()
            root.destroy()


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        trace()
    else:
        for run in range(1, int(sys.argv[1]) + 1):
            print(f"Run {run}", flush=True)
            result = subprocess.run([sys.executable, __file__, "--child"], capture_output=True, text=True,
                                    creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS
                                    | subprocess.CREATE_NO_WINDOW)
            print(result.stdout, end="", flush=True)
            if result.returncode:
                raise SystemExit(result.stderr)
