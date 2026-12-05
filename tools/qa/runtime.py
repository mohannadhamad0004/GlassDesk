"""Run and measure only the child processes started by the harness."""

from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import time

import numpy as np
import psutil

from .display import bind


WIDGETS = ("clock", "date", "calendar", "battery", "performance", "network", "music")
SURFACES = ("dock", "island-compact", "island-expanded", *WIDGETS, "settings")
STARTUP_TITLES = {"GlassDesk Dock", "GlassDesk Island", *(f"GlassDesk {name.title()}" for name in WIDGETS)}
LEAK_LIMITS = {"rss_mib": 0.5, "gdi": 0.5, "user": 0.5, "threads": 0.25, "windows": 0.25}


class JobAccounting(C.Structure):
    _fields_ = [(name, C.c_longlong) for name in ("user", "kernel", "period_user", "period_kernel")] + [
        (name, W.DWORD) for name in ("faults", "processes", "active", "terminated")]


class CpuJob:
    """Account for child CPU even when a child exits between samples."""

    def __init__(self, pid):
        kernel = C.WinDLL("kernel32", use_last_error=True)
        close = bind(kernel, "CloseHandle", W.BOOL, W.HANDLE)
        self.close_handle = close
        self.query = bind(kernel, "QueryInformationJobObject", W.BOOL, W.HANDLE, C.c_int,
                          C.c_void_p, W.DWORD, C.c_void_p)
        self.handle = bind(kernel, "CreateJobObjectW", W.HANDLE, C.c_void_p, W.LPCWSTR)(None, None)
        if not self.handle:
            raise C.WinError(C.get_last_error())
        process = bind(kernel, "OpenProcess", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)(0x101, False, pid)
        try:
            assign = bind(kernel, "AssignProcessToJobObject", W.BOOL, W.HANDLE, W.HANDLE)
            if not process or not assign(self.handle, process):
                raise C.WinError(C.get_last_error())
        except OSError:
            self.close()
            raise
        finally:
            if process:
                close(process)

    def seconds(self):
        accounting = JobAccounting()
        if not self.query(self.handle, 1, C.byref(accounting), C.sizeof(accounting), None):
            raise C.WinError(C.get_last_error())
        return (accounting.user + accounting.kernel) / 10_000_000

    def close(self):
        self.close_handle(self.handle)


def profile(path, *, hidden=False, settings=False, clock=None, only_widget=None, widgets=True, center=None,
            lock_widgets=False):
    values = {"version": 9, "on_demand": hidden or settings, "win_tap": False,
              "clock_topmost": True, "dock_position": "bottom", "island_edge": "top",
              "suppress_fullscreen": False, "monitor": "Primary", "appearance": "Dark",
              "taskbar_mode": "default", "widget": widgets, "widget_layout": {
                  name.title(): {"show": ((not only_widget and not clock) or name == (only_widget or "clock")),
                                 "locked": lock_widgets}
                  for name in WIDGETS}}
    if only_widget and center:
        (left, top, right, bottom), scale = center
        values["widget_layout"][only_widget.title()].update(
            x=round((right - left) / (2 * scale) - 120),
            y=round((bottom - top) / (2 * scale) - 80))
    if clock:
        x, y = clock
        values.update(dock=False, notch=False, media_enabled=False, startup_animation=False)
        values["widget_layout"]["Clock"].update(x=x, y=y, w=218, h=112)
    path.write_text(json.dumps(values), encoding="utf-8")


class Application:
    def __init__(self, desktop, command, cwd, environment, log, track_cpu=False):
        self.desktop = desktop
        self.children = {}
        with log.open("w", encoding="utf-8") as stream:
            self.started = time.perf_counter()
            self.process = subprocess.Popen(command, cwd=cwd, env=environment, stdout=stream,
                                            stderr=subprocess.STDOUT,
                                            creationflags=subprocess.CREATE_NO_WINDOW)
        self.root = psutil.Process(self.process.pid)
        self.cpu_job = None
        if track_cpu:
            try:
                self.cpu_job = CpuJob(self.root.pid)
            except OSError:
                pass  # Managed hosts can disallow a nested job. Use sampled accounting.
        self.log = log
        self.clean_exit = False
        self.orphan_windows = []

    def processes(self):
        try:
            for child in self.root.children(recursive=True):
                self.children[child.pid] = child
        except psutil.NoSuchProcess:
            pass
        return [process for process in (self.root, *self.children.values()) if process.is_running()]

    def windows(self, visible=False):
        return self.desktop.windows({proc.pid for proc in self.processes()}, visible)

    def window(self, title, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.require_running()
            self.desktop.pump()
            matches = [hwnd for hwnd, (_, name) in self.windows(True).items() if title in name]
            if matches:
                return matches[0]
            time.sleep(0.05)
        raise RuntimeError(f"window {title!r} not found (see {self.log.name})")

    def require_running(self):
        if self.process.poll() is not None:
            raise RuntimeError(f"app exited with {self.process.returncode} (see {self.log.name})")

    def snapshot(self, cpu=None, *, process_details=False):
        self.require_running()
        rss = gdi_count = user_count = threads = 0
        processes = []
        handles = bind(self.desktop.user, "GetGuiResources", W.DWORD, W.HANDLE, W.DWORD)
        kernel = C.windll.kernel32
        open_process = bind(kernel, "OpenProcess", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
        close_handle = bind(kernel, "CloseHandle", W.BOOL, W.HANDLE)
        for proc in self.processes():
            try:
                with proc.oneshot():
                    working_set = proc.memory_info().rss
                    rss += working_set
                    threads += proc.num_threads()
                    if cpu is not None:
                        times = proc.cpu_times()
                        cpu[(proc.pid, proc.create_time())] = times.user + times.system
                    if process_details:
                        try:
                            command = proc.cmdline()
                            entry = next((Path(arg).name for arg in command[1:] if arg.endswith(".py")), None)
                            name = proc.name()
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            name, entry = None, None
                        processes.append({"pid": proc.pid, "root": proc.pid == self.root.pid, "name": name,
                                          "entry_point": entry, "rss_mib": working_set / (1024 ** 2)})
                handle = open_process(0x0400, False, proc.pid)
                if handle:
                    try:
                        gdi_count += handles(handle, 0)
                        user_count += handles(handle, 1)
                    finally:
                        close_handle(handle)
            except psutil.NoSuchProcess:
                continue
        windows = len(self.windows())
        snapshot = {"rss_mib": rss / (1024 ** 2), "gdi": gdi_count, "user": user_count,
                    "threads": threads, "windows": windows}
        if process_details:
            snapshot["processes"] = processes
        return snapshot

    def close(self):
        owned = self.windows()
        recovery = [hwnd for hwnd, (_, title) in owned.items() if title == "GlassDesk Recovery"]
        targets = recovery or [hwnd for hwnd, (pid, title) in owned.items()
                               if pid == self.root.pid and title]
        if self.process.poll() is None:
            for hwnd in targets:
                self.desktop.post(hwnd, 0x10, 0, 0)  # WM_CLOSE
            try:
                self.process.wait(timeout=5)
                self.clean_exit = self.process.returncode == 0
            except subprocess.TimeoutExpired:
                pass
        live = self.processes()
        self.orphan_windows = sorted(title or f"HWND {hwnd}" for hwnd, (_, title) in
                                     self.desktop.windows({proc.pid for proc in live}).items())
        # Clean up any surviving test processes after recording the exit result.
        for proc in reversed(live):
            try:
                proc.kill()
            except psutil.NoSuchProcess:
                pass
        psutil.wait_procs(live, timeout=5)
        if self.cpu_job:
            self.cpu_job.close()


@contextmanager
def launch(desktop, command, cwd, environment, log, track_cpu=False):
    app = Application(desktop, command, cwd, environment, log, track_cpu)
    try:
        yield app
    finally:
        app.close()


def expand_island(app, hwnd, geometry=None, request=None):
    desktop = app.desktop
    x, y, right, bottom = desktop.rectangle(hwnd)
    scale = geometry["scale"] if geometry else desktop.dpi(hwnd) / 96
    body_x, body_y, width, _ = geometry["position"] if geometry else (x, y, right - x, bottom - y)
    if request:
        request.touch()
    else:
        dx, dy = width - round(42 * scale), round(20 * scale)
        point = ((body_y - y + dy) << 16) | (body_x - x + dx)
        desktop.post(hwnd, 0x0201, 1, point)
        desktop.post(hwnd, 0x0202, 0, point)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        app.require_running()
        desktop.pump()
        _, current_y, _, current_bottom = desktop.rectangle(hwnd)
        if current_bottom - current_y >= bottom - y + round(50 * scale):
            time.sleep(0.3)
            return
        time.sleep(0.05)
    raise RuntimeError("island did not expand after the expansion request")


def visible_overlays(app):
    return {title: hwnd for hwnd, (_, title) in app.windows(True).items() if title in STARTUP_TITLES}


def stable_open(app, start, timeout=3):
    desktop = app.desktop
    previous, stable_since = None, None
    while time.perf_counter() - start < timeout:
        app.require_running()
        desktop.pump()
        current = visible_overlays(app)
        if current.keys() == STARTUP_TITLES:
            # Observe geometry and pixels for every requested surface. A short
            # confirmation window rejects animation frames without billing it as latency.
            boxes = [desktop.rectangle(current[title]) for title in sorted(current)]
            image = desktop.grab(desktop.box)
            left, top = desktop.box[:2]
            frame = []
            for x, y, right, bottom in boxes:
                crop = image.crop((x - left, y - top, right - left, bottom - top))
                frame.append(((x, y, right, bottom), crop.tobytes()))
            now = time.perf_counter()
            if frame != previous:
                previous, stable_since = frame, now
            elif now - stable_since >= 0.08:
                return (stable_since - start) * 1000
        else:
            previous, stable_since = None, None
        time.sleep(0.01)
    raise RuntimeError(f"All overlay surfaces did not produce a stable frame within {timeout} seconds")


def warm_open_times(app, trials=10):
    desktop = app.desktop
    hwnd = app.window("GlassDesk Recovery")
    time.sleep(6)

    def toggle():
        stamp = time.perf_counter()
        if not desktop.post(hwnd, 0x0312, 1, (0x47 << 16) | 3):  # WM_HOTKEY
            raise C.WinError(C.get_last_error())
        return stamp

    readings = []
    for _ in range(trials):
        toggle()
        deadline = time.monotonic() + 3
        while visible_overlays(app):
            app.require_running()
            if time.monotonic() >= deadline:
                raise RuntimeError("Overlay surfaces did not hide before the warm hotkey trial")
            desktop.pump()
            time.sleep(.01)
        time.sleep(.5)
        readings.append(stable_open(app, toggle()))
    return {"samples_ms": readings, "median_ms": median(readings)}


def idle(app, settle=6, interval=20):
    time.sleep(settle)
    first, ledger = {}, {}
    start = time.monotonic()
    app.snapshot(first if app.cpu_job is None else None)
    cpu_start = app.cpu_job.seconds() if app.cpu_job else None
    ledger.update(first)
    while (remaining := start + interval - time.monotonic()) > 0:
        time.sleep(min(0.5, remaining))
        current = {}
        last = app.snapshot(current if app.cpu_job is None else None, process_details=True)
        ledger.update(current)
    elapsed = time.monotonic() - start
    if app.cpu_job:
        cpu = app.cpu_job.seconds() - cpu_start
    else:
        cpu = sum(max(0, seconds - first.get(identity, 0)) for identity, seconds in ledger.items())
    logical = os.cpu_count() or 1
    return {"cpu_percent": 100 * cpu / (elapsed * logical), "ram_mib": last["rss_mib"],
            "processes": last["processes"],
            "sample_seconds": elapsed, "settle_seconds": settle, "logical_cpus": logical,
            "accounting": "Windows job" if app.cpu_job else "sampled process tree"}


def trends(samples):
    if len(samples) < 4:
        return {}
    elapsed = np.array([entry["seconds"] for entry in samples]) / 60
    halves = np.array_split(np.arange(len(samples)), 2)
    slopes = {}
    for name, limit in LEAK_LIMITS.items():
        series = np.array([entry[name] for entry in samples])
        slope = float(np.polyfit(elapsed, series, 1)[0])
        half_slopes = [float(np.polyfit(elapsed[part], series[part], 1)[0]) for part in halves]
        persistent = all(half_slope > limit / 2 for half_slope in half_slopes)
        slopes[name] = {"per_minute": slope, "half_per_minute": half_slopes,
                        "limit": limit, "leak": bool(slope > limit and persistent)}
    return slopes


def soak(app, minutes, interval=10, progress=None, exercise=None):
    time.sleep(6)
    start = time.monotonic()
    duration = minutes * 60
    samples = []
    error = None
    try:
        for target in (*np.arange(0, duration, interval), duration):
            while (remaining := start + target - time.monotonic()) > 0:
                time.sleep(min(remaining, 1))
                app.require_running()
            sample = {"seconds": time.monotonic() - start, **app.snapshot()}
            samples.append(sample)
            if progress is not None:
                progress.write(json.dumps(sample) + "\n")
            if exercise is not None and target < duration:
                exercise()
    except RuntimeError as failure:
        error = str(failure)
    return {"requested_minutes": minutes, "samples": samples, "trends": trends(samples), "error": error}
