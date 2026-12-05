"""Exercise the caption, volume/brightness and Quick setup on the QA desktop."""

import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time

from PIL import Image, ImageChops
import numpy as np

from . import run, runtime
from .contrast_run import wait_for
from .display import Desktop, SPOTLIGHT, bind
from .frame_checks import sampler


PRESETS = ("clear", "frosted", "minimal", "vibrant", "wallpaper")
CAPTIONS = {"captionMinimize": "\ue921", "captionMaximize": "\ue922", "captionClose": "\ue8bb"}
SLIDERS = {"transparency": "opacity", "roundness": "radius", "size": "dock_thickness"}


def controls(state, hwnd):
    return (run.observed_geometry(state, hwnd) or {}).get("live_controls", {})


def window_box(desktop, hwnd, control):
    origin = W.POINT()
    client_origin = bind(desktop.user, "ClientToScreen", W.BOOL, W.HWND, C.POINTER(W.POINT))
    if not client_origin(hwnd, C.byref(origin)):
        raise C.WinError(C.get_last_error())
    x, y, width, height = control["box"]
    return origin.x + x, origin.y + y, origin.x + x + width, origin.y + y + height


def point(box, fraction=.5):
    left, top, right, bottom = box
    return round(left + (right - left) * fraction), (top + bottom) // 2


def window_at(desktop, where):
    return bind(desktop.user, "WindowFromPoint", W.HWND, W.POINT)(W.POINT(*where))


def mouse_target(desktop, hwnd, where):
    if desktop.foreground() != hwnd or window_at(desktop, where) != hwnd:
        raise RuntimeError(f"Pointer target {where} is not the foreground QA Settings window")
    desktop.move_pointer(*where)


def click(desktop, hwnd, where):
    mouse_target(desktop, hwnd, where)
    desktop.button("left-down")
    desktop.button("left-up")


def fit_settings(desktop, hwnd, *, quick=False):
    left, top, right, bottom = desktop.work_area()
    x, y, r, b = desktop.rectangle(hwnd, painted=True)
    width = min(r - x, right - left - 40)
    height = min(b - y, bottom - top - 64)
    x = left + (20 if quick else (right - left - width) // 2)
    y = top + (95 if quick else 32)
    desktop.position(hwnd, W.HWND(-1), x, y, width, height, 0x50)
    desktop.activate(hwnd, (x + 28, y + 16))
    time.sleep(.35)
    if desktop.foreground() != hwnd:
        raise RuntimeError("The isolated Settings window did not receive focus")


def snap_frame(desktop, hwnd, control, out, tag):
    x, y = point(window_box(desktop, hwnd, control))
    left, top, right, bottom = desktop.box
    box = max(left, x - 545), max(top, y - 40), min(right, x + 170), min(bottom, y + 410)
    base = desktop.grab(box)
    mouse_target(desktop, hwnd, (x, y))
    time.sleep(2.0)
    shown = desktop.grab(box)
    base.save(out / f"{tag}-snap-before.png")
    shown.save(out / f"{tag}-snap-hover.png")
    desktop.move_pointer(left + 5, bottom - 10)
    time.sleep(.5)
    return f"{tag}-snap-hover.png"


def caption_check(desktop, hwnd, state, out, tag):
    fit_settings(desktop, hwnd)
    u = desktop.user
    zoomed = bind(u, "IsZoomed", W.BOOL, W.HWND)
    iconic = bind(u, "IsIconic", W.BOOL, W.HWND)
    exists = bind(u, "IsWindow", W.BOOL, W.HWND)
    show = bind(u, "ShowWindow", W.BOOL, W.HWND, C.c_int)
    row = wait_for(lambda: controls(state, hwnd), "Missing caption observation")
    x, y, right, _ = desktop.rectangle(hwnd, painted=True)
    desktop.grab((max(x, right - 280), y, right, y + 76)).save(out / f"{tag}-caption.png")
    result = {"dpi": desktop.dpi(hwnd), "app_scale": run.observed_geometry(state, hwnd)["scale"],
              "glyphs": {name: row.get(name) for name in CAPTIONS}}
    result["glyphs_match"] = all(row.get(name, {}).get("glyph") == glyph
                                 for name, glyph in CAPTIONS.items())
    result["snap_capture"] = snap_frame(desktop, hwnd, row["captionMaximize"], out, tag)

    def press(name):
        row = controls(state, hwnd)
        if desktop.foreground() == hwnd:
            click(desktop, hwnd, point(window_box(desktop, hwnd, row[name])))

    press("captionMinimize")
    time.sleep(.25)
    result["minimized"] = bool(iconic(hwnd))
    if iconic(hwnd):
        show(hwnd, 9)
        fit_settings(desktop, hwnd)
    press("captionMaximize")
    time.sleep(.45)
    result["maximized"] = bool(zoomed(hwnd))
    if zoomed(hwnd):
        row = controls(state, hwnd)
        result["restore_glyph"] = row["captionMaximize"]["glyph"]
        x, y, right, _ = desktop.rectangle(hwnd, painted=True)
        desktop.grab((max(x, right - 280), y, right, y + 76)).save(out / f"{tag}-maximized.png")
        press("captionMaximize")
        time.sleep(.45)
        result["restored"] = not zoomed(hwnd)
    press("captionClose")
    time.sleep(.3)
    result["closed"] = not exists(hwnd)
    return result


def bar_fraction(frame, island, box, panel, accent, margin):
    x, y, right, bottom = island
    width, height = right - x - 2 * margin, bottom - y - 2 * margin
    start = x - box[0] + margin + panel.PAD + panel.ICON + panel.GAP
    end = x - box[0] + margin + width - panel.PAD
    mid = y - box[1] + margin + height // 2
    if width != 288 or height != 56 or not (0 <= start < end <= frame.width and 1 <= mid < frame.height - 1):
        return None
    stripe = np.asarray(frame.crop((start, mid - 1, end, mid + 2)), dtype=int)
    matching = np.max(np.abs(stripe - accent), axis=2) <= 12
    return round(float((matching.sum(axis=0) >= 2).mean()), 4)


def island_frames(desktop, hwnd, trigger, out, label, measure_bar, timeout=2.25):
    x, y, right, bottom = desktop.rectangle(hwnd, painted=True)
    left, top, box_right, box_bottom = desktop.box
    middle = (x + right) // 2
    box = max(left, middle - 250), max(top, y - 26), min(box_right, middle + 250), min(box_bottom, bottom + 75)
    onset = collapse = end = None
    first = steady = None
    bar = occluded = None
    stamps = []
    with sampler(desktop, box) as capture:
        _, baseline = capture()
        start = time.perf_counter()
        trigger()
        while time.perf_counter() - start < timeout:
            stamp, frame = capture()
            elapsed = stamp - start
            stamps.append(round(elapsed * 1000, 1))
            difference = np.asarray(ImageChops.difference(baseline, frame))
            changed = np.count_nonzero(difference.max(axis=2) >= 20)
            if changed >= 100:
                if onset is None:
                    onset = elapsed
                    first = frame
                if steady is None and elapsed - onset >= .45:
                    steady = frame
                    island = desktop.rectangle(hwnd, painted=True)
                    occluded = window_at(desktop, point(island)) != hwnd
                    if not occluded:
                        bar = measure_bar(steady, island, box)
            elif onset is not None and elapsed - onset > .4:
                end = elapsed
                if collapse is None:
                    collapse = elapsed
                break
            if steady is not None and collapse is None and elapsed - onset > 1.25:
                after_idle = np.asarray(ImageChops.difference(steady, frame))
                if np.count_nonzero(after_idle.max(axis=2) >= 20) >= 100:
                    collapse = elapsed
    if first is not None:
        first.save(out / f"{label}-first.png")
    if steady is not None:
        steady.save(out / f"{label}-steady.png")
    return {"popup_ms": round(onset * 1000, 1) if onset is not None else None,
            "collapse_ms": round(collapse * 1000, 1) if collapse is not None else None,
            "baseline_again_ms": round(end * 1000, 1) if end is not None else None,
            "bar_fraction": bar, "occluded": occluded, "box": box, "sample_ms": stamps}


def check_levels(desktop, args, root, out, result):
    sys.path.insert(0, str(args.worktree / "src"))
    import system_levels as levels
    import theme
    from island_panels import levels as panel
    from v08_native import shadow_margin

    accent = np.asarray(theme.color("accent", "dark")[:3])

    def measure_bar(frame, island, box):
        return bar_fraction(frame, island, box, panel, accent, shadow_margin(1))

    original_volume, original_mute = levels.volume()
    original_brightness = levels.brightness()
    profile = root / "levels.json"
    runtime.profile(profile, widgets=False)
    command = run.app_command(args, profile)
    env = run.environment(args)
    result.update(original_volume=original_volume, original_mute=original_mute,
                  original_brightness=original_brightness, volume=[], occluded_trials=[])

    def brightness_write(target):
        try:
            reported = {"api_success": levels.set_brightness(target)}
        except (OSError, ValueError) as error:
            reported = {"api_error": str(error)}
        return {**reported, "observed": levels.brightness()}

    try:
        with runtime.launch(desktop, command, args.worktree, env, out / "app.log") as app:
            hwnd = app.window("GlassDesk Island")
            desktop.raise_window(hwnd)
            desktop.move_pointer(desktop.box[2] - 60, desktop.box[3] - 65)
            time.sleep(2)
            direction = (0xAE, 0xAF) if original_volume > .9 else (0xAF, 0xAE)
            for trial in range(13):
                if len(result["volume"]) == 10:
                    break
                desktop.raise_window(hwnd)
                before = levels.volume()
                key = direction[0] if before[0] <= original_volume + .001 else direction[1]
                if original_volume > .9:
                    key = direction[0] if before[0] >= original_volume - .001 else direction[1]
                reading = island_frames(desktop, hwnd, lambda: desktop.key(key), out, f"volume-{trial + 1}", measure_bar)
                group = "occluded_trials" if reading["occluded"] else "volume"
                result[group].append({"attempt": trial + 1, "key": key, "before": before,
                                      "after": levels.volume(), **reading})
                time.sleep(.55)
            # The timed trials capture the island strip. This separate strip
            # series records the Windows flyout without affecting those trials.
            result["windows_flyout_frames_ms"] = flyout_frames(desktop, direction[0], out)
            if original_brightness is not None:
                desktop.raise_window(hwnd)
                target = original_brightness + (.01 if original_brightness < 1 else -.01)
                wmi = {}

                def brightness_step():
                    worker = Thread(target=lambda: wmi.update(brightness_write(target)))
                    worker.start()
                    wmi["thread"] = worker

                reading = island_frames(desktop, hwnd, brightness_step, out, "brightness", measure_bar, timeout=4)
                wmi["thread"].join()
                wmi.pop("thread")
                result["brightness"] = {**reading, **wmi, "target": target}
    finally:
        try:
            if original_brightness is not None and levels.brightness() != original_brightness:
                result["brightness_restore"] = brightness_write(original_brightness)
        finally:
            levels.set_volume(original_volume)
            levels.set_muted(original_mute)
        result["restored_volume"] = levels.volume()
        result["restored_brightness"] = levels.brightness()
        if (abs(result["restored_volume"][0] - original_volume) > .001
                or result["restored_volume"][1] != original_mute
                or result["restored_brightness"] != original_brightness):
            raise RuntimeError("Could not verify restoration of the original system levels")
    observed = [row["popup_ms"] for row in result["volume"] if row["popup_ms"] is not None]
    result["median_popup_ms"] = median(observed) if len(observed) == 10 else None


def flyout_frames(desktop, key, out):
    left, top, right, bottom = desktop.box
    center = (left + right) // 2
    strips = {"bottom": (center - 350, bottom - 300, center + 350, bottom),
              "top-left": (left, top, left + 510, top + 300)}

    def capture(label):
        for name, box in strips.items():
            desktop.grab(box).save(out / f"windows-volume-{name}-{label}.png")

    capture("before")
    start = time.perf_counter()
    desktop.key(key)
    observed = []
    for seconds in (.15, .5, 1, 1.5, 2, 2.5, 3, 4, 5):
        time.sleep(max(0, seconds - (time.perf_counter() - start)))
        observed.append(round((time.perf_counter() - start) * 1000, 1))
        capture(f"{seconds:g}s")
    return observed


def read_profile(profile):
    try:
        return json.loads(profile.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def restyle_time(before, samples):
    """Find when a composited surface first reached its sustained new look."""
    if len(samples) < 2:
        return None
    previous = np.asarray(before, dtype=np.int16)
    frames = [(elapsed, np.asarray(image, dtype=np.int16)) for elapsed, image in samples]
    final = frames[-1][1]
    changed = np.max(np.abs(final - previous), axis=2) >= 8
    changed &= np.max(np.abs(final - frames[-2][1]), axis=2) <= 4
    if changed.sum() < max(25, changed.size * .02):
        return None
    target = final[changed]
    previous_match = None
    for elapsed, frame in frames:
        matching = np.max(np.abs(frame[changed] - target), axis=1) <= 6
        if matching.mean() >= .90:
            if previous_match is not None:
                return round(previous_match, 1)
            previous_match = elapsed
        else:
            previous_match = None
    return None


def check_quick(desktop, args, root, out, result):
    profile = root / "quick.json"
    state = profile.with_suffix(".geometry.json")
    runtime.profile(profile)
    values = read_profile(profile)
    values.update(search_recent=False, clock_seconds=False, startup_animation=False)
    for index, name in enumerate(runtime.WIDGETS):
        x = 1250 + index % 3 * 217
        y = 120 + index // 3 * 275
        values["widget_layout"][name.title()].update(x=x, y=y, w=210, h=205, locked=True)
    profile.write_text(json.dumps(values), encoding="utf-8")
    env = run.environment(args)
    overlay = run.app_command(args, profile)
    command = run.app_command(args, profile, True, state) + ["--live-batch"]
    result.update(presets={}, sliders={}, pages=[])
    with (runtime.launch(desktop, overlay, args.worktree, env, out / "overlay.log") as app,
          runtime.launch(desktop, command, args.worktree, env, out / "settings.log") as settings,
          sampler(desktop, desktop.box) as capture):
        hwnd = settings.window("GlassDesk Settings")
        recovery = wait_for(lambda: next((window for window, (_, title) in app.windows().items()
                                          if title == "GlassDesk Recovery"), None),
                            "The QA overlay did not create a recovery window")
        desktop.post(recovery, 0x0312, 2, 0)  # Target the QA instance's Search hotkey handler.
        app.window("GlassDesk Search")
        time.sleep(.65)
        fit_settings(desktop, hwnd, quick=True)
        wait_for(lambda: controls(state, hwnd).get("preset_clear"), "Quick setup did not load")
        for _ in range(10):
            if len(app.windows(True)) >= 9:
                break
            time.sleep(.1)
        targets = {title: window for window, (_, title) in app.windows(True).items()
                   if title.startswith("GlassDesk ") and title != "GlassDesk Recovery"}
        targets["GlassDesk Settings"] = hwnd
        desktop.grab(desktop.rectangle(hwnd, painted=True)).save(out / "quick-setup.png")
        result["surfaces"] = sorted(targets)

        def control(name):
            return wait_for(lambda: controls(state, hwnd).get(name), f"Control not visible: {name}")

        def screen_box(window):
            x, y, right, bottom = desktop.rectangle(window, painted=True)
            left, top, r, b = desktop.box
            return max(left, x + 20), max(top, y + 20), min(r, right - 20), min(b, bottom - 20)

        def show_preset(key):
            name = f"preset_{key}"
            entry = control(name)
            where = point(window_box(desktop, hwnd, entry))
            mouse_target(desktop, hwnd, where)
            time.sleep(.19)
            _, before = capture()
            boxes = {title: screen_box(window) for title, window in targets.items()}
            # Sample the Settings theme in the caption, away from the hovered card.
            left, top, right, _ = desktop.rectangle(hwnd, painted=True)
            boxes["GlassDesk Settings"] = left + 150, top + 4, right - 160, top + 28
            if "GlassDesk Search" in boxes:
                x, y, r, b = boxes["GlassDesk Search"]
                boxes["GlassDesk Search"] = max(x, right + 12), y, r, b
            frames = {title: before.crop(box) for title, box in boxes.items()}
            samples = {title: [] for title in boxes}
            start = time.perf_counter()
            desktop.button("left-down")
            desktop.button("left-up")
            stamps = []
            while time.perf_counter() - start < .70:
                stamp, frame = capture()
                elapsed = round((stamp - start) * 1000, 1)
                stamps.append(elapsed)
                for title, box in boxes.items():
                    samples[title].append((elapsed, frame.crop(box)))
            first = {title: value for title, readings in samples.items()
                     if (value := restyle_time(frames[title], readings)) is not None}
            saved = read_profile(profile)
            return {"selected": control(name)["selected"], "enabled": entry["enabled"],
                    "appearance": saved.get("appearance"), "material": saved.get("material"),
                    "match_wallpaper": saved.get("match_wallpaper"), "first_change_ms": first,
                    "unchanged_regions": sorted(set(boxes) - first.keys()), "sample_ms": stamps}

        for key in PRESETS:
            trials = []
            result["presets"][key] = trials
            for _ in range(5):
                other = "minimal" if key == "frosted" else "frosted"
                click(desktop, hwnd, point(window_box(desktop, hwnd, control(f"preset_{other}"))))
                time.sleep(.57)
                trials.append(show_preset(key))
            desktop.grab(desktop.rectangle(hwnd, painted=True)).save(out / f"preset-{key}.png")

        for name, setting in SLIDERS.items():
            box = window_box(desktop, hwnd, control(f"quick_{name}"))
            before = read_profile(profile).get(setting)
            dock = targets["GlassDesk Dock"]
            original_bounds = desktop.rectangle(dock, painted=True)
            original_frame = desktop.grab(screen_box(dock))
            mouse_target(desktop, hwnd, point(box, .22))
            desktop.button("left-down")
            try:
                time.sleep(.19)
                mouse_target(desktop, hwnd, point(box, .72))
                time.sleep(.48)
                during = read_profile(profile).get(setting)
                during_bounds = desktop.rectangle(dock, painted=True)
                during_frame = desktop.grab(screen_box(dock))
            finally:
                desktop.button("left-up")
            original_frame.save(out / f"slider-{name}-before.png")
            during_frame.save(out / f"slider-{name}-during.png")
            dock_changed = (original_frame.size != during_frame.size
                            or ImageChops.difference(original_frame, during_frame).getbbox() is not None)
            result["sliders"][name] = {"before": before, "during": during,
                                       "after": read_profile(profile).get(setting),
                                       "dock_bounds_before": original_bounds, "dock_bounds_during": during_bounds,
                                       "dock_pixels_changed": dock_changed}
        click(desktop, hwnd, point(window_box(desktop, hwnd, control("advancedSettings"))))
        for page in range(6):
            click(desktop, hwnd, point(window_box(desktop, hwnd, control(f"page_{page}"))))
            row = wait_for(lambda: (current if (current := run.observed_geometry(state, hwnd))
                                    and current["page"] == page and current["page_ready"] else None),
                           f"Advanced page {page} did not load")
            result["pages"].append(row["page"])
        desktop.grab(desktop.rectangle(hwnd, painted=True)).save(out / "advanced-settings.png")
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=("caption", "levels", "quick"))
    parser.add_argument("--worktree", type=Path, default=Path.cwd())
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--restore-wallpaper", type=Path, default=SPOTLIGHT)
    parser.set_defaults(app_argv=None, settings_cmd=None, scale_env="GLASSDESK_FORCE_SCALE")
    args = parser.parse_args()
    args.worktree = args.worktree.resolve()
    args.out.mkdir(parents=True)
    desktop = Desktop()
    result = {"commit": run.provenance(args.worktree), "check": args.check}
    pointer = desktop.pointer()
    try:
        with desktop.restore_after(args.restore_wallpaper), TemporaryDirectory(prefix="glassdesk-b1-") as scratch:
            root = Path(scratch)
            desktop.set_scale(100)
            with Image.open(run.fixture_for("dark")) as paper, desktop.plate(paper):
                if args.check == "caption":
                    result["scales"] = rows = {}
                    for tag, percent, _ in run.MATRIX:
                        desktop.set_scale(percent)
                        profile = root / f"{tag}.json"
                        state = profile.with_suffix(".geometry.json")
                        runtime.profile(profile, settings=True)
                        command = run.app_command(args, profile, True, state) + ["--live-batch"]
                        try:
                            with runtime.launch(desktop, command, args.worktree, run.environment(args, tag.startswith("app")),
                                                args.out / f"{tag}.log") as app:
                                hwnd = app.window("GlassDesk Settings")
                                rows[tag] = caption_check(desktop, hwnd, state, args.out, tag)
                        except (OSError, RuntimeError, ValueError, KeyError) as error:
                            rows[tag] = {"error": str(error)}
                elif args.check == "levels":
                    check_levels(desktop, args, root, args.out, result)
                else:
                    check_quick(desktop, args, root, args.out, result)
    except (OSError, RuntimeError, ValueError) as error:
        result["error"] = str(error)
        raise
    finally:
        desktop.move_pointer(*pointer)
        result["scale_after"] = desktop.scale()
        result["wallpaper_restored"] = desktop.wallpaper() == args.restore_wallpaper.resolve()
        (args.out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
