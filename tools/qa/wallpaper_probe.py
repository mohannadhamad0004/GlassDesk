"""Measure a real wallpaper change and an isolated manual tint override."""

import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace

from . import run, runtime
from .contrast_run import Capture, wait_for
from .display import Desktop, bind


def switch_wallpaper(desktop, path):
    apply = bind(desktop.user, "SystemParametersInfoW", W.BOOL, W.UINT, W.UINT, W.LPCWSTR, W.UINT)
    started = time.perf_counter()
    if not apply(20, 0, str(path.resolve(strict=True)), 3):
        raise C.WinError()
    return started


def probe(desktop, args, directory, result):
    state, profile = directory / "geometry.json", directory / "settings.json"
    desktop.set_wallpaper(run.fixture_for("dark"))
    runtime.profile(profile, widgets=False)
    values = json.loads(profile.read_text(encoding="utf-8"))
    values.update(dock=False, notch=True, match_wallpaper=True, appearance="System", startup_animation=False)
    profile.write_text(json.dumps(values), encoding="utf-8")

    command = run.app_command(args, profile, geometry=state) + ["--contrast", "--wallpaper-palette"]
    with runtime.launch(desktop, command, args.worktree, run.environment(args), args.out / "app.log") as app:
        hwnd = app.window("GlassDesk Island")
        capture = Capture(desktop, state, args.out)

        def observe():
            row = capture.observe(hwnd)
            return row.get("qa_wallpaper") if row else None

        previous = wait_for(observe, "Initial wallpaper palette unavailable")
        for index, tone in enumerate(("light", "dark", "light")):
            started = switch_wallpaper(desktop, run.fixture_for(tone))
            current = wait_for(lambda: (row := observe()) and row[2] == tone and row[:4] != previous[:4] and row,
                               f"Wallpaper palette did not update for {tone}")
            frame = capture.pair(hwnd, f"step-{index}-{tone}")
            result["changes"].append({"tone": tone, "ms": round((current[4] - started) * 1000, 1),
                                      "previous": previous, "current": current, "frame": frame,
                                      "surface_tint": capture.observe(hwnd)["qa_wallpaper_surface_tint"]})
            previous = current
            if index == 1:
                values = json.loads(profile.read_text(encoding="utf-8"))
                result["requested_tint"] = values["tint"] = "#111317"
                profile.write_text(json.dumps(values), encoding="utf-8")
                register = bind(desktop.user, "RegisterWindowMessageW", W.UINT, W.LPCWSTR)
                message = register("GlassDesk.SettingsChanged")
                if not message or not desktop.post(app.window("GlassDesk Recovery"), message, 0, 0):
                    raise RuntimeError("Unable to deliver the manual tint change")
                previous = wait_for(lambda: (row := observe()) and row[3].get("tint") and row,
                                    "Manual tint override unavailable")
                result["override"] = previous
                result["override_surface_tint"] = capture.observe(hwnd)["qa_wallpaper_surface_tint"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    args = SimpleNamespace(worktree=options.worktree.resolve(strict=True), out=options.out,
                           app_argv=None, scale_env="GLASSDESK_FORCE_SCALE")
    args.out.mkdir()
    desktop = Desktop()
    pointer, foreground = desktop.pointer(), desktop.foreground()
    result = {"commit": run.provenance(args.worktree), "changes": []}
    try:
        with desktop.restore_after(desktop.wallpaper(), scale=desktop.scale()), TemporaryDirectory() as directory:
            probe(desktop, args, Path(directory), result)
    except (OSError, RuntimeError, ValueError) as error:
        result["error"] = str(error)
    finally:
        desktop.move_pointer(*pointer)
        desktop.restore_foreground(foreground)
        (args.out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return int("error" in result)


if __name__ == "__main__":
    raise SystemExit(main())
