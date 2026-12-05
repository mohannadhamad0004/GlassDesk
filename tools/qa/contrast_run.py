"""Capture GlassDesk text and icon contrast on the interactive Windows desktop."""

import argparse
from itertools import count
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

import numpy as np
from PIL import Image, ImageDraw

from . import contrast, run, runtime, settings_checks
from .display import Desktop


APPEARANCES = ("Light", "Dark")


def wait_for(test, description, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if result := test():
            return result
        time.sleep(0.05)
    raise RuntimeError(description)


def native_validation(desktop, out):
    rows = []
    palettes = (("light", (24, 24, 24), (248, 248, 248), True),
                ("dark", (248, 248, 248), (24, 24, 24), True),
                ("light-low", (200, 200, 200), (248, 248, 248), False),
                ("dark-low", (66, 66, 66), (24, 24, 24), False))
    for palette, ink, background, expected_pass in palettes:
        for kind, text in (("text", "GlassDesk QA"), ("glyph", "\ue713")):
            frame, clean = desktop.contrast_reference(text, ink, background, icon=kind == "glyph")
            name = f"native-{palette}-{kind}"
            frame.save(out / f"{name}.png")
            clean.save(out / f"{name}-background.png")
            expected = float(contrast.ratio(ink, background))
            pixels, _, changed = contrast.paired_pixels(frame, clean)
            reading = contrast.measure_ring(pixels, changed, (0, 0, *frame.size), (*ink, 1))
            secondary = contrast.measure(frame, clean)
            rows.append({"sample": name, "expected_ratio": expected, **reading,
                         "ink_peak_ratio": secondary["ratio"],
                         "calibrated": reading.get("pass") == expected_pass
                         and abs(reading["ratio"] - expected) <= 0.25})
    return rows


def native_reading(desktop, row, size, weight):
    icon = row["kind"] == "glyph"
    text = "\ue713" if icon else "GlassDesk QA"
    foreground = tuple(map(round, row["effective_rgb"]))
    background = tuple(row["background_rgb"])
    frame = desktop.glyph(text, size, icon, weight, foreground=foreground, background=background)
    clean = Image.new("RGB", frame.size, background)
    return {**contrast.measure(frame, clean), "size_px": size, "weight": weight}


def readings(frame, clean, observed, desktop=None):
    draws = [("text", value, (x, y, w, h), metadata)
             for x, y, w, h, value, *metadata in observed["lines"]]
    draws.extend((kind, value, (x, y, w, h), [metadata[0], 400, *metadata[1:]] if metadata else [])
                 for kind, x, y, w, h, value, *metadata in observed["icons"]
                 if kind != "shell")
    draws.extend(("chart", color, (x, y, w, h), []) for x, y, w, h, color in observed.get("charts", []))
    pixels, background, changed = contrast.paired_pixels(frame, clean)
    results = []
    for kind, value, (x, y, w, h), metadata in draws:
        box = (x, y, x + w, y + h)
        minimum = contrast.CHART_MIN_RATIO if kind == "chart" else contrast.MIN_RATIO
        row = {"kind": kind, "value": value, "box": box, "minimum_ratio": minimum}
        if not (0 <= x < x + w <= frame.width and 0 <= y < y + h <= frame.height):
            results.append({**row, "ratio": None, "reason": "draw bounds extend outside the capture"})
            continue
        area = np.s_[y:y + h, x:x + w]
        secondary = contrast.measure(pixels[area], background[area], minimum=minimum)
        row["ink_peak"] = secondary
        if kind == "chart":
            row.update(secondary)
        elif len(metadata) != 3:
            row.update(ratio=None, reason="no observed foreground color")
        else:
            size, weight, rgba = metadata
            row.update(size_px=size, foreground_rgba=rgba)
            row.update(contrast.measure_ring(pixels, changed, box, rgba, minimum=minimum))
            if row["ratio"] is not None and desktop is not None:
                row["native"] = native_reading(desktop, row, size, weight)
        results.append(row)
    return results


class Capture:
    def __init__(self, desktop, geometry, out):
        self.desktop = desktop
        self.geometry = geometry
        self.out = out
        self.revisions = count(1)

    def observe(self, hwnd):
        return run.observed_geometry(self.geometry, hwnd)

    def request(self, hwnd, hidden):
        revision = next(self.revisions)
        path = self.geometry.with_suffix(".contrast")
        temp = path.with_suffix(".contrast.tmp")
        temp.write_text(json.dumps([revision, hwnd, hidden]), encoding="ascii")
        temp.replace(path)

        def acknowledged():
            if (row := self.observe(hwnd)) and row.get("contrast_revision") == revision:
                return row
            return None

        return wait_for(acknowledged, "Contrast observer did not acknowledge redraw")

    def visible_frame(self, hwnd, box, settle):
        self.desktop.raise_window(hwnd)
        time.sleep(settle)
        x, y, right, bottom = box
        center = ((x + right) // 2, (y + bottom) // 2)
        if self.desktop.root_at(center) == hwnd:
            frame = self.desktop.grab(box)
            if self.desktop.root_at(center) == hwnd:
                return frame
        return None

    def pair(self, hwnd, stem, *, settings=False):
        for attempt in range(3):
            row = self.request(hwnd, False)
            if settings:
                box = self.desktop.rectangle(hwnd, painted=True)
            else:
                x, y, width, height = row["position"]
                box = x, y, x + width, y + height
            left, top, right, bottom = self.desktop.box
            if not (left <= box[0] < box[2] <= right and top <= box[1] < box[3] <= bottom):
                raise RuntimeError(f"Surface is outside capture display: {box}")
            settle = 0.12 if settings or attempt else 0.04
            frame = self.visible_frame(hwnd, box, settle)
            if frame is None:
                continue
            try:
                hidden = self.request(hwnd, True)
                clean = self.visible_frame(hwnd, box, settle)
                if settings:
                    stable = hidden["page"] == row["page"] and self.desktop.rectangle(hwnd, painted=True) == box
                else:
                    keys = ("position", "scale", "lines", "icons", "charts")
                    stable = all(hidden[key] == row[key] for key in keys)
            finally:
                self.request(hwnd, False)
            # An occluding window can make both screenshots identical even
            # when the observer has successfully repainted the test surface.
            if clean is not None and stable and (frame != clean or attempt == 2):
                break
        else:
            raise RuntimeError("Surface was occluded or its draw bounds or content changed in three capture attempts")
        frame.save(self.out / f"{stem}.png")
        clean.save(self.out / f"{stem}-background.png")
        return {"capture": stem, "dpi": self.desktop.dpi(hwnd), "render_scale": row["scale"],
                "draws": readings(frame, clean, row, self.desktop)}

    def search_prompt(self, hwnd, stem):
        """Compare the native empty EDIT with a whitespace-only EDIT."""
        def state(query):
            row = self.observe(hwnd)
            return row if row and row.get("query") == query else None

        row = wait_for(lambda: (row := state("")) and row.get("prompt") and row,
                       "Empty Search EDIT metadata unavailable")
        x, y, width, height = row["position"]
        box = x, y, x + width, y + height
        frame = self.visible_frame(hwnd, box, 0.1)
        if frame is None:
            raise RuntimeError("Empty Search EDIT was occluded")
        edit = row["edit"]
        if not self.desktop.post(edit, 0x0102, ord(" "), 1):  # WM_CHAR
            raise RuntimeError("Could not type a space into the Search EDIT")
        try:
            filled = wait_for(lambda: state(" "), "Search EDIT did not accept a space")
            if filled["position"] != row["position"]:
                raise RuntimeError("Search geometry changed after the space")
            clean = self.visible_frame(hwnd, box, 0.1)
            if clean is None:
                raise RuntimeError("Whitespace Search EDIT was occluded")
        finally:
            if not self.desktop.post(edit, 0x0102, 8, 1):  # Backspace
                raise RuntimeError("Could not clear the Search EDIT")
            wait_for(lambda: state(""), "Search EDIT did not return to empty")

        cleared = self.visible_frame(hwnd, box, 0.1)
        if cleared is None:
            raise RuntimeError("Cleared Search EDIT was occluded")
        frame.save(self.out / f"{stem}.png")
        clean.save(self.out / f"{stem}-background.png")
        cleared.save(self.out / f"{stem}-cleared.png")
        left, top, width, height, text, size, weight, color = row["prompt"]
        # The empty and whitespace carets occupy leading pixels of the same
        # native EDIT row. Exclude one em before measuring the remaining text.
        observed = {"lines": [[left + size, top, width - size, height, text, size, weight, color]],
                    "icons": []}
        draw, = readings(frame, clean, observed, self.desktop)
        after_clear, = readings(cleared, clean, observed)
        return [{**draw, "capture": stem, "after_clear": after_clear}]

    def settings_pages(self, hwnd, stem, scale):
        self.desktop.raise_window(hwnd)
        x, y, right, bottom = self.desktop.rectangle(hwnd, painted=True)
        left, top, work_right, work_bottom = self.desktop.work_area()
        margin = round(18 * scale)
        if not (left + margin <= x and top + margin <= y
                and right <= work_right - margin and bottom <= work_bottom - margin):
            width = min(right - x, work_right - left - margin * 2)
            height = min(bottom - y, work_bottom - top - margin * 2 - round(42 * scale))
            if not self.desktop.position(hwnd, None, left + margin, top + margin, width, height, 0x14):
                raise RuntimeError("Settings could not be fitted to the work area")
        x, y, right, _ = self.desktop.rectangle(hwnd, painted=True)
        self.desktop.activate(hwnd, ((x + right) // 2, y + round(14 * scale)))
        time.sleep(0.4)
        initial = wait_for(lambda: self.observe(hwnd), "Settings did not publish its initial page")["page"]
        pages = range(-1 if initial == -1 else 0, 6)
        for page in pages:
            try:
                if page != initial:
                    settings_checks.request(self.geometry, ".page", page)

                def ready():
                    row = self.observe(hwnd)
                    return row and row["page"] == page and row["page_ready"]

                wait_for(ready, f"Settings page {page} did not load")
                time.sleep(0.15)
                yield {"page": page, **self.pair(hwnd, f"{stem}-page-{page}", settings=True)}
            except (RuntimeError, OSError, ValueError) as error:
                yield {"page": page, "error": str(error)}


def capture_group(desktop, paper, args, root, art, group, scale, prefix, appearance):
    stem = f"{prefix}-{group}"
    profile_path = root / f"{stem}.json"
    geometry = profile_path.with_suffix(".geometry.json")
    widget = group if group in runtime.WIDGETS else None
    settings = group == "settings"
    runtime.profile(profile_path, settings=settings, only_widget=widget, widgets=bool(widget),
                    center=(desktop.box, scale))
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    profile.update(appearance=appearance, clock_seconds=False, clock_format="24")
    profile_path.write_text(json.dumps(profile), encoding="utf-8")
    command = run.app_command(args, profile_path, settings, geometry) + ["--contrast"]
    if group == "island-compact":
        command.extend(("--media-art", str(art)))
    capture = Capture(desktop, geometry, args.out)
    log = args.out / "logs" / f"{stem}.txt"
    with (desktop.plate(paper),
          runtime.launch(desktop, command, args.worktree, run.environment(args, scale == 2), log) as app):
        hwnd = app.window(run.title_for(group, args.settings_title))
        wait_for(lambda: capture.observe(hwnd), "No initial draw bounds")
        time.sleep(2.6 if group == "performance" else 0.6)
        if settings:
            for row in capture.settings_pages(hwnd, stem, scale):
                yield {"surface": group, **row}
            return
        if not args.search_only:
            yield {"surface": group, **capture.pair(hwnd, stem)}
        if group == "island-compact" and "island-expanded" in args.surfaces:
            runtime.expand_island(app, hwnd, capture.observe(hwnd), geometry.with_suffix(".expand-island"))
            time.sleep(0.35)
            yield {"surface": "island-expanded", **capture.pair(hwnd, f"{prefix}-island-expanded")}
        if group == "dock":
            geometry.with_suffix(".show-search").touch()
            search = app.window("GlassDesk Search")

            def settled():
                row = capture.observe(search)
                return row and row["result_count"] and not row["busy"]

            wait_for(settled, "Search results did not settle")
            row = capture.pair(search, f"{prefix}-search")
            row["draws"].extend(capture.search_prompt(search, f"{prefix}-search-prompt"))
            yield {"surface": "search", **row}


def capture_matrix(desktop, args, root, result):
    art = root / "media-art.bmp"
    thumbnail = Image.new("RGB", (64, 64), "#394769")
    draw = ImageDraw.Draw(thumbnail)
    draw.rectangle((32, 0, 63, 63), fill="#be825c")
    draw.ellipse((14, 14, 49, 49), fill="#76a7a7")
    thumbnail.save(art)
    for tag, percent, scale in (run.MATRIX[:1] if args.quick else run.MATRIX):
        desktop.set_scale(percent)
        for tone in ("light", "dark"):
            fixture = run.fixture_for(tone)
            desktop.set_wallpaper(fixture)
            with Image.open(fixture) as paper:
                for appearance in APPEARANCES:
                    print(f"Contrast {tag}, {appearance} mode, {tone} wallpaper", flush=True)
                    condition = {"scale": tag, "wallpaper": tone, "appearance": appearance}
                    prefix = f"{tag}-{tone}-mode-{appearance.lower()}"
                    groups = ("dock",) if args.search_only else args.surfaces
                    for group in (item for item in groups if item != "island-expanded"):
                        try:
                            for row in capture_group(desktop, paper, args, root, art, group, scale, prefix, appearance):
                                if "dpi" in row:
                                    row["scale_verified"] = (row["dpi"] == percent * 96 // 100
                                                             and abs(row["render_scale"] - scale) < 0.01)
                                result["captures"].append({**condition, **row})
                        except (RuntimeError, OSError, ValueError) as error:
                            result["errors"].append({**condition, "group": group, "error": str(error)})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--quick", action="store_true", help="capture only Windows 100%%")
    parser.add_argument("--native-only", action="store_true", help="capture only the calibration controls")
    parser.add_argument("--search-only", action="store_true", help="rerun Search without capturing the dock")
    parser.add_argument("--surfaces", nargs="+", choices=runtime.SURFACES, default=runtime.SURFACES)
    parser.add_argument("--restore-wallpaper", type=Path)
    parser.set_defaults(app_argv=None, settings_cmd=None, settings_title="GlassDesk Settings",
                        scale_env="GLASSDESK_FORCE_SCALE")
    args = parser.parse_args(argv)
    if "island-expanded" in args.surfaces and "island-compact" not in args.surfaces:
        parser.error("select island-compact with island-expanded")
    args.worktree = args.worktree.resolve(strict=True)
    args.out.mkdir(parents=True)
    (args.out / "logs").mkdir()
    result = {"commit": run.provenance(args.worktree), "captures": [], "errors": []}
    desktop = Desktop()
    original_wallpaper = desktop.wallpaper().resolve(strict=True)
    if args.restore_wallpaper is not None and args.restore_wallpaper.resolve() != original_wallpaper:
        parser.error("--restore-wallpaper must match the current desktop wallpaper")
    original_scale, pointer, foreground = desktop.scale(), desktop.pointer(), desktop.foreground()
    try:
        with (desktop.restore_after(original_wallpaper, scale=original_scale),
              TemporaryDirectory(prefix="glassdesk-contrast-") as scratch):
            desktop.set_scale(100)
            result["native"] = native_validation(desktop, args.out)
            if not all(row["calibrated"] for row in result["native"]):
                raise RuntimeError("Native contrast calibration failed")
            if not args.native_only:
                x, y = desktop.box[:2]
                desktop.move_pointer(x + 5, y + 5)
                capture_matrix(desktop, args, Path(scratch), result)
    except (RuntimeError, OSError, ValueError, KeyboardInterrupt) as error:
        result["errors"].append({"error": str(error) or type(error).__name__})
    finally:
        desktop.restore_foreground(foreground)
        desktop.move_pointer(*pointer)
        result["restoration"] = {
            "scale": desktop.scale() == original_scale, "wallpaper": desktop.wallpaper() == original_wallpaper,
            "pointer": desktop.pointer() == pointer, "foreground": desktop.foreground() == foreground,
        }
        result["restored"] = all(result["restoration"].values())
        (args.out / "contrast.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return int(not result["restored"] or bool(result["errors"])
               or any(not row.get("scale_verified") or not row.get("draws")
                      or any(not draw.get("pass") for draw in row["draws"]) for row in result["captures"]))


if __name__ == "__main__":
    raise SystemExit(main())
