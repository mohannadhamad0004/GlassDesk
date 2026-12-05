"""Capture the QA-F2a Settings Mica pairs and stock Search smoke check."""

import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from PIL import ImageChops

from . import pixels, run, runtime, settings_checks
from .contrast_run import APPEARANCES, wait_for
from .display import Desktop, GuiThreadInfo, bind


def mica_verdict(light, dark):
    shift = max(abs(a - b) for a, b in zip(light["rgb"], dark["rgb"]))
    verified = all(sample["foreground"] and sample["type"] == 2 and sample["scale_verified"]
                   for sample in (light, dark))
    return {"shift_rgb": shift, "pass": verified and light["box"] == dark["box"] and shift >= 2}


def mica_pair(desktop, args, scratch, tag, percent, scale, mode):
    stem = f"mica-{tag}-{mode.lower()}"
    profile = scratch / f"{stem}.json"
    profile.write_text(json.dumps({"version": 9, "appearance": mode, "taskbar_mode": "default"}),
                       encoding="utf-8")
    state = profile.with_suffix(".geometry.json")
    command = run.app_command(args, profile, True, state)
    samples = {}
    with runtime.launch(desktop, command, args.worktree, run.environment(args, scale == 2),
                        args.out / f"{stem}.log") as app:
        hwnd = app.window("GlassDesk Settings")
        left, top, right, bottom = desktop.work_area()
        margin = round(18 * scale)
        x, y, r, b = desktop.rectangle(hwnd, painted=True)
        if not desktop.position(hwnd, None, left + margin, top + margin,
                                min(r - x, right - left - 2 * margin),
                                min(b - y, bottom - top - 2 * margin), 0x14):
            raise RuntimeError("Settings could not be fitted to the work area")
        observed = wait_for(lambda: run.observed_geometry(state, hwnd), "No Settings draw bounds")
        for tone in ("light", "dark"):
            fixture = run.fixture_for(tone).resolve(strict=True)
            desktop.set_wallpaper(fixture)
            if desktop.wallpaper() != fixture:
                raise RuntimeError(f"Windows did not apply the {tone} wallpaper fixture")
            x, y, r, _ = desktop.rectangle(hwnd, painted=True)
            sample_box = (x + (r - x) // 3, y + round(6 * scale),
                          x + (r - x) // 2, y + round(22 * scale))
            sample_point = ((sample_box[0] + sample_box[2]) // 2, (sample_box[1] + sample_box[3]) // 2)
            settings_checks.activate_settings(desktop, hwnd, sample_point)
            time.sleep(0.65)
            if desktop.root_at(sample_point) != hwnd:
                raise RuntimeError("The Settings caption strip was occluded")
            strip = desktop.grab(sample_box)
            image = f"{stem}-{tone}.png"
            strip.save(args.out / image)
            dpi = desktop.dpi(hwnd)
            samples[tone] = {"dpi": dpi, "render_scale": observed["scale"],
                             "scale_verified": dpi == percent * 96 // 100 and abs(observed["scale"] - scale) < .01,
                             "foreground": desktop.foreground() == hwnd, "type": desktop.backdrop_type(hwnd),
                             "rgb": pixels.rgb(strip).mean(axis=(0, 1)).tolist(), "box": sample_box, "image": image}
    return {**samples, **mica_verdict(samples["light"], samples["dark"])}


def stock_search(desktop, args, scratch):
    profile = scratch / "stock-search.json"
    runtime.profile(profile, widgets=False)
    desktop.set_scale(100)
    desktop.set_wallpaper(run.fixture_for("light"))
    command = run.app_command(args, profile)
    with runtime.launch(desktop, command, args.worktree, run.environment(args),
                        args.out / "stock-search.log") as app:
        recovery = wait_for(lambda: next((hwnd for hwnd, (_, title) in app.windows().items()
                                          if title == "GlassDesk Recovery"), None),
                            "Stock launcher recovery window not found")
        if not desktop.post(recovery, 0x0312, 2, (0x46 << 16) | 3):  # WM_HOTKEY, Ctrl+Alt+F
            raise RuntimeError("Could not deliver the Search hotkey to the QA instance")
        hwnd = app.window("GlassDesk Search")
        find = bind(desktop.user, "FindWindowExW", W.HWND, W.HWND, W.HWND, W.LPCWSTR, W.LPCWSTR)
        edit = wait_for(lambda: find(hwnd, None, "Edit", None), "Stock Search EDIT not found")
        thread_for = bind(desktop.user, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
        get_gui_info = bind(desktop.user, "GetGUIThreadInfo", W.BOOL, W.DWORD, C.POINTER(GuiThreadInfo))

        def focused():
            info = GuiThreadInfo(C.sizeof(GuiThreadInfo))
            return bool(get_gui_info(thread_for(hwnd, None), C.byref(info))
                        and info.focus == edit and desktop.foreground() == hwnd)

        def capture(name):
            time.sleep(0.35)
            x, y, r, b = desktop.rectangle(edit)
            if desktop.root_at(((x + r) // 2, (y + b) // 2)) != hwnd:
                raise RuntimeError(f"Stock Search EDIT was occluded in {name}")
            frame = desktop.grab((x, y, r, b))
            frame.save(args.out / f"stock-search-{name}.png")
            return frame

        x, y, r, b = desktop.rectangle(edit)
        settings_checks.activate_settings(desktop, hwnd, ((x + r) // 2, (y + b) // 2))
        # When activation alone succeeds, click the owned EDIT to give it focus.
        desktop.move_pointer((x + r) // 2, (y + b) // 2)
        if not focused() and desktop.root_at(desktop.pointer()) == hwnd:
            desktop.button("left-down")
            desktop.button("left-up")
        wait_for(focused, "Could not focus the stock Search EDIT")
        empty = capture("empty")
        with desktop.focus_sink() as sink:
            unfocused = capture("unfocused")
            unfocused_verified = desktop.foreground() == sink and not focused()
        x, y, r, b = desktop.rectangle(edit)
        settings_checks.activate_settings(desktop, hwnd, ((x + r) // 2, (y + b) // 2))
        if not desktop.post(edit, 0x0102, ord("z"), 1):
            raise RuntimeError("Could not type into the stock Search EDIT")
        typed = capture("typed")
        if not desktop.post(edit, 0x0102, 8, 1):
            raise RuntimeError("Could not clear the stock Search EDIT")
        cleared = capture("cleared")

        # Ignore the caret and the single typed glyph at the leading edge.
        box = (24, 0, empty.width, empty.height)
        blank = typed.crop(box)
        differences = {name: ImageChops.difference(frame.crop(box), blank).getbbox()
                       for name, frame in (("empty", empty), ("unfocused", unfocused), ("cleared", cleared))}
        stable = all(ImageChops.difference(empty.crop(box), frame.crop(box)).getbbox() is None
                     for frame in (unfocused, cleared))
        return {"dpi": desktop.dpi(hwnd), "mode": "Dark", "wallpaper": "light",
                "prompt_difference_boxes": differences, "unfocused_verified": unfocused_verified,
                "prompt_stable": stable, "pass": unfocused_verified and stable and all(differences.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.set_defaults(app_argv=None, settings_cmd=None, scale_env="GLASSDESK_FORCE_SCALE")
    args = parser.parse_args()
    args.worktree = args.worktree.resolve(strict=True)
    args.out.mkdir(parents=True)
    desktop = Desktop()
    pointer, foreground = desktop.pointer(), desktop.foreground()
    result = {"commit": run.provenance(args.worktree), "mica": [], "errors": []}
    try:
        with (desktop.restore_after(desktop.wallpaper(), scale=desktop.scale()),
              TemporaryDirectory(prefix="glassdesk-f2a-") as directory):
            scratch = Path(directory)
            for tag, percent, scale in run.MATRIX:
                desktop.set_scale(percent)
                for mode in APPEARANCES:
                    print(f"Mica {tag}, {mode}", flush=True)
                    try:
                        row = mica_pair(desktop, args, scratch, tag, percent, scale, mode)
                        result["mica"].append({"scale": tag, "mode": mode, **row})
                    except (OSError, RuntimeError, ValueError) as error:
                        result["errors"].append({"scale": tag, "mode": mode, "error": str(error)})
            result["stock_search"] = stock_search(desktop, args, scratch)
    except (OSError, RuntimeError, ValueError, KeyboardInterrupt) as error:
        result["errors"].append({"error": str(error) or type(error).__name__})
    finally:
        desktop.move_pointer(*pointer)
        desktop.restore_foreground(foreground)
        (args.out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return int(bool(result["errors"]) or not result.get("stock_search", {}).get("pass")
               or not all(row["pass"] for row in result["mica"]))


if __name__ == "__main__":
    raise SystemExit(main())
