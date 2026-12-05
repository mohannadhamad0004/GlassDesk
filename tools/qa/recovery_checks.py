"""Isolated, live acceptance checks for the three documented recovery paths."""

import json
from pathlib import Path
import subprocess
import sys

from . import runtime
from .widget_checks import wait_for


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def safe_mode(desktop, target, command, env, scratch, out):
    profile, state = (scratch / name for name in ("safe.json", "safe.geometry.json"))
    runtime.profile(profile, hidden=True, only_widget="clock")
    before = read(profile)
    before["taskbar_mode"] = "GlassDesk Only"
    write(profile, before)
    with runtime.launch(desktop, [*command(profile, state), "--safe", "--positions-only"], target, env,
                        out / "logs/recovery-safe.txt") as app:
        dock = app.window("GlassDesk Dock")
        clock = app.window("GlassDesk Clock")
        settings = app.window("GlassDesk Settings")
        values = wait_for(lambda: state.is_file() and read(state))
        backdrops = [(values or {}).get(str(hwnd), {}).get("backdrop") for hwnd in (dock, clock)]
        retained = read(profile) == before
        from_log = profile.with_suffix(".render.log").read_text(encoding="utf-8").count("(safe mode)")
    return {"pass": backdrops == ["solid", "solid"] and bool(settings) and retained and from_log >= 2,
            "solid_surfaces": backdrops.count("solid"), "safe_mode_reasons": from_log,
            "settings_visible": bool(settings), "profile_unchanged": retained,
            "summary": f"{backdrops.count('solid')}/2 solid overlays, {from_log} safe-mode renderer records, "
                       f"Settings window {int(bool(settings))}/1, profile unchanged {int(retained)}/1"}


def child(target, env, args, log=None, timeout=12):
    result = subprocess.run([sys.executable, "-B", *args], cwd=target / "src", env=env,
                            capture_output=True, text=True, timeout=timeout,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if log:
        log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Recovery subprocess exited {result.returncode}: {result.stderr.strip()}")
    return result.stdout


def taskbar_state(target, env):
    return json.loads(child(target, env, ["-c", (
        "import json, v09_taskbar as t; shell=t.WindowsTaskbar(); "
        "print(json.dumps([shell.state(), {b.key: b.visible for b in shell.bars()}]))")]))


def cleanup_taskbar(target, env, journal, before):
    restore = ["-c", "import v09_taskbar as t; t.restore_now()"]
    if journal.is_file():
        child(target, env, restore)
    after = taskbar_state(target, env)
    if after != before:
        write(journal, {"state": before[0], "bars": before[1], "hide": True})
        child(target, env, restore)
        after = taskbar_state(target, env)
    if journal.exists() or after != before:
        raise RuntimeError("Explorer taskbar did not return to its original state")
    return after


def restore_taskbar(desktop, target, _command, env, scratch, out):
    real_local = Path(env.get("LOCALAPPDATA", str(Path.home() / "AppData/Local")))
    env = dict(env, LOCALAPPDATA=str(scratch / "taskbar-local"))
    base = Path(env["LOCALAPPDATA"]) / "GlassDesk"
    base.mkdir(parents=True)
    profile, journal = base / "settings-v09.json", base / "taskbar-v09-recovery.json"
    real_journal = real_local / "GlassDesk/taskbar-v09-recovery.json"
    if real_journal.is_file():
        raise RuntimeError("An existing GlassDesk taskbar lease is active on the host")
    runtime.profile(profile, widgets=False)
    values = read(profile)
    values.update(taskbar_mode="GlassDesk Only", animation_speed=0)
    write(profile, values)
    before = taskbar_state(target, env)
    if not before[1] or not any(before[1].values()):
        raise RuntimeError("No visible Explorer taskbar for the recovery probe")
    entry = str(target / "src/v11.py")
    log = out / "logs/recovery-taskbar.txt"

    def verify():
        return (not journal.exists() and read(profile)["taskbar_mode"] == "Windows Default"
                and taskbar_state(target, env) == before)

    hotkey_ok = shortcut_ok = False
    staged = 0
    try:
        with runtime.launch(desktop, [sys.executable, "-B", entry], target, env, log) as app:
            app.window("GlassDesk Dock")
            if not wait_for(lambda: journal.is_file() and not any(taskbar_state(target, env)[1].values()), 8):
                raise RuntimeError("Watchdog did not stage a hidden taskbar")
            staged = 1
            desktop.chord((0x11, 0x12, 0x10, 0x47))
            hotkey_ok = bool(wait_for(verify, 8))
        if hotkey_ok:
            write(profile, values)
            # Stage the same reversible lease without the live overlay, then
            # invoke the command used by Restore-GlassDesk-Taskbar.cmd.
            child(target, env, ["-c", ("import v09_taskbar as t; "
                                       "t.Lease(t.WindowsTaskbar(), t.journal_path()).enter(t.ONLY)")])
            staged += int(journal.is_file() and not any(taskbar_state(target, env)[1].values()))
            child(target, env, ["v09.py", "--restore-taskbar"], out / "logs/recovery-shortcut.txt")
            shortcut_ok = verify()
    finally:
        after = cleanup_taskbar(target, env, journal, before)
    return {"pass": staged == 2 and hotkey_ok and shortcut_ok, "staged": staged,
            "hotkey": hotkey_ok, "launcher": shortcut_ok, "before": before, "after": after,
            "summary": f"{staged}/2 hidden taskbar states, hotkey {int(hotkey_ok)}/1, launcher {int(shortcut_ok)}/1"}


def reset_appearance(desktop, target, _command, env, scratch, out):
    profile, state = (scratch / name for name in ("reset.json", "reset.geometry.json"))
    custom = {"theme": "Violet", "tint": "#aa7755", "dock_thickness": 68, "clock_seconds": True}
    runtime.profile(profile, only_widget="clock")
    write(profile, {**read(profile), **custom})
    defaults = json.loads(child(target, env, ["-c", (
        "import json, v09_settings as s; from settings_qt.pages import APPEARANCE_KEYS as k; "
        "d=s.normalize({}); print(json.dumps({key: d[key] for key in k}))")]))
    argv = [sys.executable, "-B", str(Path(__file__).with_name("qt_observer.py")),
            str(target), str(state), str(profile), "--recover"]
    with runtime.launch(desktop, argv, target, env, out / "logs/recovery-reset.txt") as app:
        hwnd = app.window("GlassDesk Settings")
        outcome = wait_for(lambda: state.is_file() and read(state).get(str(hwnd), {}).get("recovery_actions") == 3, 8)
        after = read(profile)
        still_visible = hwnd in app.windows(True)
    return appearance_outcome(after, defaults, 3 if outcome else 0, still_visible)


def appearance_outcome(after, defaults, actions, visible):
    matched = sum(after.get(key) == value for key, value in defaults.items())
    unrelated = after.get("clock_seconds") is True
    return {"pass": bool(defaults and actions == 3 and visible and unrelated and matched == len(defaults)),
            "actions": actions, "matched_defaults": matched, "appearance_keys": len(defaults),
            "unrelated_preserved": unrelated, "settings_visible": visible,
            "summary": f"{matched}/{len(defaults)} defaults restored, {actions}/3 QML actions, "
                       f"unrelated preference retained {int(unrelated)}/1"}
