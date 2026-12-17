"""Run on the Windows desktop after exiting GlassDesk. Uses the ZIP and a temporary profile."""

import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def check(bundle, local, result):
    sys.path.insert(0, str(bundle / "src"))
    import v08_native as native
    import v09_settings
    import v09_taskbar as taskbar
    from settings_qt.windows import EXIT_GLASSDESK, overlay_action

    native.enable_dpi()
    shell = taskbar.WindowsTaskbar()

    def inventory():
        windows = {}
        @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
        def visit(hwnd, _):
            if shell.kind(hwnd).startswith("GlassDesk.") and shell.owner(hwnd) != os.getpid():
                title = C.create_unicode_buffer(160)
                native.user.GetWindowTextW(W.HWND(hwnd), title, len(title))
                windows[hwnd] = (shell.owner(hwnd), title.value)
            return True
        if not native.user.EnumWindows(visit, 0):
            raise C.WinError()
        return windows

    existing = inventory()
    result["existing_overlay_pids"] = sorted({pid for pid, title in existing.values()})
    if existing:
        raise RuntimeError(f"Exit the existing GlassDesk instance first (PIDs {result['existing_overlay_pids']}).")

    def shell_state():
        return dict(areas=shell.monitor_areas(), taskbar_state=shell.state(),
                    taskbars={bar.key: bar.visible for bar in shell.bars()})

    def pump(seconds):
        end = time.monotonic() + seconds
        msg = W.MSG()
        while time.monotonic() < end:
            while native.user.PeekMessageW(C.byref(msg), None, 0, 0, 1):
                native.user.TranslateMessage(C.byref(msg))
                native.user.DispatchMessageW(C.byref(msg))
            time.sleep(.01)

    received = []
    def observe(message, wp, lp):
        if message == 0x1A and wp == 0x2F:
            received.append(time.monotonic())
            return 0

    observer = native._Window("Work area notification counter", None, message_hook=observe)
    profile = local / "GlassDesk/settings-v09.json"
    v09_settings.save(dict(dock=True, notch=True, on_demand=False, dock_autohide=False, win_tap=False,
                           monitor="Primary", windows_behind_dock=False, taskbar_mode=taskbar.ONLY), profile)
    journal = profile.with_name("taskbar-v09-recovery.json")
    log = journal.with_name("taskbar-v09-watchdog.log")
    env = {**os.environ, "LOCALAPPDATA": str(local)}
    env.pop("GLASSDESK_VERSION", None)
    result["before"] = shell_state()
    process = None
    recovery = None
    try:
        native.user.SendMessageW(W.HWND(observer.hwnd), 0x1A, 0x2F, 0)
        assert len(received) == 1, "The observer did not receive its control message."
        process = subprocess.Popen([str(bundle / "GlassDesk.exe")], env=env, cwd=local)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            pump(.1)
            windows = inventory()
            recovery = next((h for h, (_, title) in windows.items() if title == "GlassDesk Recovery"), None)
            dock = next((h for h, (_, title) in windows.items() if title == "GlassDesk Dock"), None)
            if process.poll() is not None:
                raise RuntimeError(f"Launcher exited at startup with {process.returncode}.")
            if recovery and dock and shell.is_visible(dock) and log.exists():
                break
        assert recovery and dock and shell.is_visible(dock), "The packaged dock did not become visible."
        pump(2)
        result["single_overlay_at_start"] = len({pid for pid, _ in inventory().values()}) == 1
        received.clear()
        start = time.monotonic()
        active = journal.exists()
        while time.monotonic() - start < 120:
            pump(.1)
            assert process.poll() is None and shell.is_visible(dock), "The idle dock disappeared."
            active = active and journal.exists()
        events = [json.loads(line)["event"] for line in log.read_text().splitlines()] if log.exists() else []
        result.update(seconds=round(time.monotonic()-start, 3), work_area_notifications=len(received),
                      watchdog_active=active and "active" in events, watchdog_events=events,
                      single_overlay_at_end=len({pid for pid, _ in inventory().values()}) == 1)
    finally:
        if process and process.poll() is None:
            if recovery:
                overlay_action(recovery, EXIT_GLASSDESK)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=10)
        observer.close()
        end = time.monotonic() + 8
        while time.monotonic() < end and (inventory() or journal.exists() or shell_state() != result["before"]):
            time.sleep(.1)
        result.update(exit_code=process.returncode if process else None, after=shell_state(),
                      remaining_overlay_pids=sorted({pid for pid, _ in inventory().values()}),
                      recovery_journal_remaining=journal.exists())
    assert result["single_overlay_at_start"] and result["single_overlay_at_end"]
    assert result["watchdog_active"], "The GlassDesk Only watchdog could not acquire the taskbar."
    assert result["work_area_notifications"] <= 1, "Exceeded one work-area notification in two minutes."
    assert result["exit_code"] == 0 and not result["remaining_overlay_pids"]
    assert not result["recovery_journal_remaining"] and result["before"] == result["after"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", nargs="?", type=Path, default=ROOT / "dist/GlassDesk-v3.2.2-portable.zip")
    args = parser.parse_args()
    result = {"passed": False}
    try:
        with args.zip.open("rb") as file:
            result["sha256"] = hashlib.file_digest(file, "sha256").hexdigest()
        with TemporaryDirectory(prefix="gd322-") as temp:
            with ZipFile(args.zip) as archive:
                archive.extractall(temp)
            check(Path(temp) / "GlassDesk-v3.2.2", Path(temp) / "local", result)
        result["passed"] = True
    except Exception as error:
        result["error"] = str(error)
        raise
    finally:
        report = json.dumps(result, indent=2)
        (HERE / "portable-idle.json").write_text(report + "\n", encoding="utf-8")
        print(report)
