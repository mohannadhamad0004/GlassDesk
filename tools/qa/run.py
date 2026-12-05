"""GlassDesk's interactive Windows QA harness."""

import argparse
from functools import lru_cache, partial
import json
import os
from pathlib import Path
import shutil
from struct import unpack_from
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zlib import decompress

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
from PIL import Image, ImageDraw

from tools.qa.display import Desktop, SPOTLIGHT
from tools.qa import pixels, review_pixels, runtime, settings_checks


HERE = Path(__file__).resolve().parent
MATRIX = (("100", 100, 1), ("150", 150, 1.5), ("175", 175, 1.75), ("app2x-win100", 100, 2))
CRITERIA = (
    "400% corner, icon and text crops at 100% and D4 2× substitute",
    "Crisp corners, icons and text without fringe or halo",
    "Wallpaper transmission and blur on both fixtures",
    "Depth recipe across all surfaces", "Design corner radii",
    "Real, crisp icons", "120–180 ms motion without stutter",
    "Widget drag and resize without drift", "Modern Settings across scales",
    "Idle CPU under 1%, with working set reported", "Hotkey open time under 300 ms",
    "Passing unit tests and 30-minute stable soak", "Safe mode, taskbar restore and appearance reset",
    "Direct widget drag, position persistence and optional snapping",
    "Widget hover controls, context menu and tray/dock restore",
)


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="new or empty evidence directory")
    parser.add_argument("--surfaces", nargs="+", choices=runtime.SURFACES, default=runtime.SURFACES)
    parser.add_argument("--quick", action="store_true", help="run only 100%% captures and unit tests")
    parser.add_argument("--soak", type=float, default=0, metavar="MINUTES")
    parser.add_argument("--soak-result", type=Path, help="completed soak.json from the same target commit")
    parser.add_argument("--restore-wallpaper", type=Path, default=SPOTLIGHT)
    parser.add_argument("--settings-cmd", nargs=argparse.REMAINDER,
                        help="place this option last, followed by the external Settings command")
    parser.add_argument("--settings-title", default="GlassDesk Settings")
    parser.add_argument("--scale-env", default="GLASSDESK_FORCE_SCALE", help="branch's verified 2× environment switch")
    parser.add_argument("--app-argv", type=json.loads, help="overlay command as a JSON argv array")
    parser.add_argument("--review-file", type=Path, help="manual Settings evidence (criterion 9) for the same commit")
    args = parser.parse_args(argv)
    args.worktree = args.worktree.resolve(strict=True)
    args.out = args.out.resolve()
    if args.soak and args.soak_result:
        parser.error("choose either --soak or --soak-result")
    if args.soak < 0 or not args.soak < float("inf"):
        parser.error("--soak must be a finite non-negative number")
    if args.settings_cmd == []:
        parser.error("--settings-cmd requires an executable")
    if args.settings_cmd and len(args.settings_cmd) == 1 and args.settings_cmd[0].startswith("["):
        try:
            args.settings_cmd = json.loads(args.settings_cmd[0])
        except ValueError as error:
            parser.error(f"invalid JSON Settings argv: {error}")
    for command in (args.app_argv, args.settings_cmd):
        if command is not None and (not isinstance(command, list) or not command
                                    or not all(isinstance(token, str) for token in command)):
            parser.error("commands supplied as JSON must be nonempty arrays of strings")
    if args.out.exists() and any(args.out.iterdir()):
        parser.error("--out must be empty")
    return args


def fixture_for(tone):
    return HERE / "fixtures" / f"wallpaper-{tone}.png"


def app_command(args, settings, show_settings=False, geometry=None):
    command = args.app_argv or [sys.executable, "-B", str(args.worktree / "src" / "v11.py")]
    if show_settings and (custom := args.settings_cmd):
        return [token.replace("{settings}", str(settings)) for token in custom]
    if geometry is not None and show_settings:
        return [sys.executable, "-B", str(HERE / "qt_observer.py"), str(args.worktree),
                str(geometry), str(settings)]
    if geometry is not None and not args.app_argv:
        command = [sys.executable, "-B", str(HERE / "geometry.py"), str(args.worktree),
                   str(geometry), str(settings)]
        return [*command, *(["--show-settings"] if show_settings else [])]
    return [*command, "--settings", str(settings), *(["--show-settings"] if show_settings else [])]


def environment(args, force=False):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("GLASSDESK_SPIKE_CLOCK", None)
    env.pop(args.scale_env, None)
    env.pop("QT_SCALE_FACTOR", None)
    if force:
        env[args.scale_env] = "2"
        env["QT_SCALE_FACTOR"] = "2"
    return env


def title_for(surface, settings_title):
    if surface.startswith("island"):
        return "GlassDesk Island"
    return settings_title if surface == "settings" else f"GlassDesk {surface.title()}"


# Relative to the content bounds. Font sizes are device-independent pixels.
# The 1.1 layout has a dock clock at the right, and the widget variants use
# distinct layouts. These regions deliberately omit neighbouring controls.
DETAILS = {
    "island-compact": ((16, 9, 38, 31, 16), (50, 4, 130, 20, 13)),
    "island-expanded": ((16, 40, 73, 97, 16), (85, 52, 218, 69, 15)),
    "clock": ((13, 70, 32, 91, 13), (12, 31, 124, 70, 32)),
    "date": ((12, 5, 33, 25, 12), (14, 29, 136, 60, 23)),
    "calendar": ((159, 20, 185, 47, 14), (15, 13, 145, 43, 18)),
    "battery": ((12, 5, 33, 25, 12), (35, 5, 110, 24, 11)),
    "performance": ((12, 5, 33, 25, 12), (35, 5, 125, 24, 11)),
    "network": ((12, 5, 33, 25, 12), (35, 5, 125, 24, 11)),
    "music": ((14, 14, 66, 66, 22), (77, 14, 207, 42, 14)),
}


def details(surface, size, scale):
    width, height = [int(length / scale) for length in size]
    if surface == "dock":
        return ((9, 8, 55, height - 8, 30), (width - 64, 9, width - 6, height - 7, 14))
    if surface == "settings":
        return ((10, 7, 34, 31, 16), (40, 7, 160, 31, 13))
    return DETAILS[surface]


def tokens(worktree):
    path = worktree / "contracts" / "tokens.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def radius_for(surface, design):
    group = "island" if surface.startswith("island") else surface if surface == "dock" else "widget"
    # A checkout predating the token contract has the same frozen DESIGN values.
    return design.get("radius", {}).get(group, {"dock": 22, "island": 18, "widget": 20}[group])


def crop_surface(desktop, fixture, body, scale, margin_dip=44):
    left, top, right, bottom = body
    margin = round(margin_dip * scale)
    dl, dt, dr, db = desktop.box
    capture_box = (max(dl, left - margin), max(dt, top - margin),
                   min(dr, right + margin), min(db, bottom + margin))
    image = desktop.grab(capture_box)
    background = fixture.crop((capture_box[0] - dl, capture_box[1] - dt,
                               capture_box[2] - dl, capture_box[3] - dt))
    x, y = left - capture_box[0], top - capture_box[1]
    return image, background, (x, y, x + right - left, y + bottom - top)


def glass_insets(surface, height, scale, design):
    inset = round(12 * scale)
    if surface == "island-compact":
        return round(radius_for(surface, design) * scale), min(inset, max(0, (height - 24) // 2))
    return inset, inset


def measure(desktop, frame, background, body, surface, scale, out, stem, design, detail_boxes=None,
            *, icon_draw=None, window_dpi=None, observed=None, geometry=None):
    x, y, x2, y2 = body
    width, height = x2 - x, y2 - y
    # Qt's system shadow can reach both lower reference patches after fitting
    # the window. The two clean exterior patches still verify the fixture.
    required = 2 if surface == "settings" else None
    exterior = pixels.exterior_error(frame, background, (x, y), (width, height), required)
    within = 0 <= x < x2 <= frame.width and 0 <= y < y2 <= frame.height
    evidence = {"size": [width, height], "exterior_error": exterior,
                "valid": within and exterior is not None and exterior < 10}
    if not within:
        evidence["error"] = "surface extends beyond the test display"
    elif not evidence["valid"]:
        evidence["error"] = "outside pixels do not match the expected fixture or lack safe margin"
    inset_x, inset_y = glass_insets(surface, height, scale, design)
    evidence["glass_inset_px"] = [inset_x, inset_y]
    interior = (x + inset_x, y + inset_y, x2 - inset_x, y2 - inset_y)
    enough_interior = interior[2] > interior[0] and interior[3] > interior[1]
    paired = (frame.crop(interior), background.crop(interior)) if evidence["valid"] and enough_interior else None
    if not enough_interior:
        evidence.update(valid=False, error="surface too small for the requested-scale interior")
    missing = bool(paired and pixels.wallpaper_match(*paired))
    if missing:
        evidence.update(valid=False, error="surface interior matches the unoccluded fixture")
        paired = None
    if out is None or not within or not enough_interior or missing:
        return evidence, paired
    # A Qt render-scale override does not resize the physical Windows frame.
    radius = (round(8 * window_dpi / 96) if surface == "settings" and window_dpi is not None
              else round(radius_for(surface, design) * scale))
    effective_radius = min(radius, width // 2, height // 2)
    evidence["corner"] = pixels.corner(frame, background, (x, y), effective_radius)
    paths = {}
    corner_crop = frame.crop((x - round(6 * scale), y - round(6 * scale),
                              x + radius + round(6 * scale), y + radius + round(6 * scale)))
    paths["corner"] = write_crop(corner_crop, out, stem, "corner")
    regions = detail_boxes or details(surface, (width, height), scale)
    for label, (l, t, r, b, font_size) in zip(("icon", "text"), regions):
        region = (x + round(l * scale), y + round(t * scale),
                  min(x2, x + round(r * scale)), min(y2, y + round(b * scale)))
        value = None
        font_px = round(font_size * scale)
        reading, reference = None, None
        kind, weight = "glyph", 400
        if observed:
            def overlap(rectangle):
                left, top, w, h = rectangle
                return max(0, min(region[2], x + left + w) - max(region[0], x + left)) * max(
                    0, min(region[3], y + top + h) - max(region[1], y + top))

            if label == "icon" and not icon_draw:
                icon_draw = max(observed.get("icons", []), key=lambda draw: overlap(draw[1:5]), default=None)
            if label == "text":
                reading = max(observed.get("lines", []), key=lambda draw: overlap(draw[:4]), default=None)
        if label == "icon" and icon_draw:
            kind, left, top, w, h, value, font_px, *source = icon_draw
            region = (max(0, x + left - 2), max(0, y + top - 2),
                      min(frame.width, x + left + w + 2), min(frame.height, y + top + h + 2))
        elif label == "text" and reading:
            left, top, w, h, value, font_px, weight = reading
            region = (max(x, x + left), max(y, y + top), min(x2, x + left + w), min(y2, y + top + h))
        if region[0] >= region[2] or region[1] >= region[3]:
            evidence[label] = {"pass": False, "reason": "detail region clipped"}
            continue
        crop = frame.crop(region)
        if label == "icon" and kind == "shell" and geometry and source:
            edge = icon_edge(crop, kind, "", font_px, source[0], geometry, out)
            if reference_path := edge.get("reference"):
                reference = area_reference(out / reference_path, font_px)
                evidence[label] = pixels.shell_sharpness(crop, reference)
        elif (label == "text" and reading) or (label == "icon" and icon_draw):
            native = desktop.glyph(value, font_px, label == "icon", weight)
            reference = pixels.match_reference_contrast(native, crop, dark_reference=label == "text")
            evidence[label] = pixels.sharpness(crop, reference)
            evidence[label]["reference_crop"] = write_crop(reference, out, stem, f"{label}-native")
        if reference is None:
            evidence[label] = {"pass": False, "sample": pixels.edge_profile(crop),
                               "reason": "matched native reference unavailable"}
        evidence[label].update(region_in_frame=region, reference_value=value, reference_size_px=font_px,
                               reference_kind="Windows Shell artwork" if kind == "shell" else
                               "Windows system glyph" if label == "icon" else "Windows Rich Edit")
        paths[label] = write_crop(crop, out, stem, label)
    evidence["crops"] = paths
    return evidence, paired


def write_crop(image, out, stem, label):
    path = out / "crops" / f"{stem}-{label}-400.png"
    path.parent.mkdir(exist_ok=True)
    pixels.zoom(image).save(path)
    return path.relative_to(out).as_posix()


def observed_geometry(path, hwnd):
    if path is not None:
        for _ in range(3):
            try:
                return json.loads(path.read_text(encoding="utf-8")).get(str(hwnd))
            except FileNotFoundError:
                break
            except PermissionError:
                time.sleep(0.03)
    return None


@lru_cache(maxsize=128)
def area_reference(path, size):
    raw = decompress(path.read_bytes())
    width, height = unpack_from("<II", raw)
    source = np.frombuffer(raw, dtype=np.uint8, offset=8).reshape(height, width, 4)
    return pixels.shell_reference(source, size)


def icon_edge(crop, kind, tone, size, source_id, geometry, out):
    if kind != "shell":
        return {"method": "glyph-contour", **pixels.icon_fringe(crop, tone)}
    root = out / "icon-sources"
    if not (source_id and geometry and size > 0):
        return {"pass": False, "reason": "original premultiplied shell artwork unavailable"}
    name = f"{source_id}.bgra.z"
    destination = root / name
    if not destination.is_file():
        root.mkdir(exist_ok=True)
        source = geometry.with_suffix(".icon-sources") / name
        shutil.copyfile(source, destination)
    reference = area_reference(destination, size)
    return {"reference": destination.relative_to(out).as_posix(), **pixels.shell_fringe(crop, reference)}


def icon_evidence(frame, origin, observed, tone, out, stem, surface, geometry):
    x, y = origin[:2]
    icons = observed.get("icons", [])
    if surface == "dock":
        # Dock fallback glyphs run through GDI directly. The hit bounds cover
        # those slots without including the running marker below the slot.
        slots = [hit for hit in observed["hits"]
                 if hit[4] and hit[4][0] not in {"setup", "search", "dock_page"}]
        icons = []
        scale = observed["scale"]
        for left, top, right, bottom, key, *_ in slots:
            box = [round(p * scale) for p in (left, top, right, bottom)]
            shell = next((icon for icon in observed["icons"] if icon[0] == "shell"
                          and box[0] <= icon[1] + icon[3] / 2 < box[2]
                          and box[1] <= icon[2] + icon[4] / 2 < box[3]), None)
            icons.append(shell or ("glyph", box[0] + 4, box[1] + 4,
                                   box[2] - box[0] - 8, box[3] - box[1] - 8))
    if surface == "search":
        # Search's header magnifier is not a result. The other recorded draws
        # include shell icons and the glyph fallbacks drawn inside result rows.
        icons = [icon for icon in icons if icon[2] >= round(65 * observed["scale"])]
    readings = []
    for index, (kind, left, top, width, height, *metadata) in enumerate(icons, observed.get("offset", 0) + 1):
        box = (x + left - 2, y + top - 2, x + left + width + 2, y + top + height + 2)
        if not (0 <= box[0] < box[2] <= frame.width and 0 <= box[1] < box[3] <= frame.height):
            readings.append({"pass": False, "index": index, "reason": "icon crop clipped"})
            continue
        crop = frame.crop(box)
        readings.append({"index": index, "kind": kind, "region_in_frame": box,
                         "crop": write_crop(crop, out, stem, f"app-icon-{index:02d}"),
                         **icon_edge(crop, kind, tone, width, metadata[2] if len(metadata) > 2 else None,
                                     geometry, out)})
    return readings


def review_icons(desktop, frame, origin, observed, tone, out, geometry=None):
    readings = []
    x, y = origin[:2]
    for kind, left, top, w, h, value, size, *source in (observed or {}).get("icons", []):
        box = (x + left - 2, y + top - 2, x + left + w + 2, y + top + h + 2)
        real = kind == "shell" or review_pixels.private_use(value)
        row = {"kind": kind, "value": value, "bounds": box, "size_px": size, "real": real, "pass": False}
        if real and 0 <= box[0] < box[2] <= frame.width and 0 <= box[1] < box[3] <= frame.height and size > 0:
            crop = frame.crop(box)
            row["fringe"] = icon_edge(crop, kind, tone, size, source[0] if source else None, geometry, out)
            if kind == "glyph":
                reference = pixels.match_reference_contrast(desktop.glyph(value, size, True), crop)
                native_fringe = pixels.icon_fringe(reference, tone)
                edge = row["fringe"]
                edge["native"] = native_fringe
                if "worst_luma" in edge and "worst_luma" in native_fringe:
                    edge["pass"] = (edge["edge_samples"] > 0 and
                                    edge["worst_luma"] <= max(edge["threshold_luma"], native_fringe["worst_luma"] + 2))
                row["sharpness"] = pixels.sharpness(crop, reference)
            elif reference := row["fringe"].get("reference"):
                row["sharpness"] = pixels.shell_sharpness(crop, area_reference(out / reference, size))
            row["pass"] = row["fringe"]["pass"] and row.get("sharpness", {}).get("pass", False)
        readings.append(row)
    return readings


def overlay_depth(frame, reference, origin, scale, design, observed, surface, geometry, hwnd, out, stem):
    x, y, right, bottom = origin
    ink = observed.get("ink")
    padding = min(ink[0], ink[1], right - x - ink[2], bottom - y - ink[3]) / scale if ink else None
    draws = observed.get("type", [])
    typography = review_pixels.type_contrast(draws, design)
    if surface == "clock":
        typography["clock_contract"] = review_pixels.clock_type(draws, design)
        typography["pass"] &= typography["clock_contract"]
    mask = None
    if geometry:
        try:
            with Image.open(geometry.with_suffix(f".ink-{hwnd}.png")) as image:
                mask = np.array(image)
        except OSError:
            pass
    radius = round(radius_for(surface, design) * scale)
    depth = review_pixels.depth(frame, reference, origin, scale, design, padding, typography["pass"],
                                ink_mask=mask, radius=radius)
    if ink and mask is not None and mask.shape == (bottom - y, right - x):
        ys, xs = np.nonzero(mask >= 16)
        if len(xs):
            distances = np.stack((xs, ys, right - x - 1 - xs, bottom - y - 1 - ys))
            inset, index = np.unravel_index(distances.argmin(), distances.shape)
            px, py = int(xs[index]) + x, int(ys[index]) + y
            margin = round(20 * scale)
            crop = frame.crop((max(0, px - margin), max(0, py - margin),
                               min(frame.width, px + margin + 1), min(frame.height, py + margin + 1)))
            depth.update(ink_box_px=ink, first_ink_edge=("left", "top", "right", "bottom")[inset],
                         first_ink_in_frame=[px, py], first_ink_crop=write_crop(crop, out, stem, "first-ink"))
    return {"depth": depth, "typography": typography, "type_draws": draws}


def capture_search(desktop, fixture, app, geometry, args, tag, tone, dock, interiors, design):
    geometry.with_suffix(".show-search").touch()
    hwnd = app.window("GlassDesk Search", timeout=4)
    readings, captures = {}, []
    offset = -1
    while True:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            search = observed_geometry(geometry, hwnd)
            if search and search["offset"] > offset and not search["busy"]:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("Search results or icons did not settle on the next page")
        x, y, width, height = search["position"]
        frame, reference, origin = crop_surface(desktop, fixture, (x, y, x + width, y + height), search["scale"])
        if tone == "flat":
            path = args.out / "captures" / f"{tag}-flat-search.png"
            frame.save(path)
            dock["search_flat"] = {"image": path.relative_to(args.out).as_posix(),
                                   "radii": [overlay_radius(search, "search", design)]}
            if tag == "100":
                dock["search_flat"].update(overlay_depth(
                    frame, reference, origin, search["scale"], design, search, "search", geometry, hwnd,
                    args.out, f"{tag}-flat-search"))
            return
        if offset < 0:
            inset = round(12 * search["scale"])
            l, t, r, b = origin
            interior = (l + inset, t + inset, r - inset, b - inset)
            interiors[tag, "search", tone] = (frame.crop(interior), reference.crop(interior))
            dock["search_dpi"] = desktop.dpi(hwnd)
            dock["search_app_scale"] = search["scale"]
        offset = search["offset"]
        stem = f"{tag}-{tone}-search-{offset + 1:02d}"
        path = args.out / "captures" / f"{stem}.png"
        path.parent.mkdir(exist_ok=True)
        frame.save(path)
        captures.append(path.relative_to(args.out).as_posix())
        inventory = review_icons(desktop, frame, origin, search, tone, args.out, geometry)
        dock.setdefault("search_inventory", []).extend({**row, "image": captures[-1]} for row in inventory)
        for icon in icon_evidence(frame, origin, search, tone, args.out, stem, "search", geometry):
            readings.setdefault(icon["index"], icon)
        dock.update(search_images=captures, search_icons=list(readings.values()),
                    search_result_count=search["result_count"])
        if set(readings) == set(range(1, search["result_count"] + 1)):
            break
        geometry.with_suffix(".next-search").touch()


def overlay_radius(observed, surface, design):
    observed = observed or {}
    expected = radius_for(surface, design)
    return review_pixels.clip_radius(observed.get("geometry_radius_px"), observed.get("scale", 1),
                                     expected, observed.get("requested_radius_dip"))


def settings_controls(origin, observed, scale, design):
    x, y, right, bottom = origin
    return [review_pixels.clip_radius([min(requested * scale, w / 2, h / 2)] * 2,
                                      scale, design["radius"]["control"], requested)
            for l, t, w, h, requested in observed.get("control_geometry", [])
            if 0 <= l < l + w <= right - x and 0 <= t < t + h <= bottom - y]


def settings_pages(desktop, fixture, geometry, hwnd, observed, tone, scale, stem, out, design):
    pages = []
    if not observed:
        return pages
    if observed.get("page") == -1:
        from tools.qa.widget_checks import wait_for

        settings_checks.request(geometry, ".page", 0)

        def advanced_ready():
            row = observed_geometry(geometry, hwnd)
            return row if row and row.get("page") == 0 and row.get("page_ready") else None

        observed = wait_for(advanced_ready)
        if not observed:
            return [{"error": "Advanced settings did not open"}]
    for page in observed.get("visible_pages", []):
        if page == 0:
            continue
        settings_checks.request(geometry, ".page", page)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            reading = observed_geometry(geometry, hwnd) or {}
            if reading.get("page") == page and reading.get("page_ready"):
                break
            time.sleep(.05)
        else:
            pages.append({"page": page, "error": "Settings page did not load"})
            continue
        # Let QML paint once after the loader hands over the live item tree.
        desktop.flush()
        body = desktop.rectangle(hwnd, painted=True)
        frame, _, origin = crop_surface(desktop, fixture, body, scale, 18)
        path = out / "captures" / f"{stem}-page-{page}.png"
        frame.save(path)
        row = {"page": page, "image": path.relative_to(out).as_posix()}
        if tone == "flat":
            row["radii"] = settings_controls(origin, reading, scale, design)
        else:
            row["inventory"] = review_icons(desktop, frame, origin, reading, tone, out)
        pages.append(row)
    return pages


def evidence_for(desktop, fixture, app, args, tag, tone, scale, surface, design, geometry=None):
    title = title_for(surface, args.settings_title)
    hwnd = app.window(title, timeout=4)
    observed = observed_geometry(geometry, hwnd)
    if surface == "island-expanded":
        request = geometry.with_suffix(".expand-island") if geometry else None
        runtime.expand_island(app, hwnd, observed, request)
        observed = observed_geometry(geometry, hwnd)
    if surface in ("settings", "island-compact"):
        if surface == "settings":
            desktop.raise_window(hwnd)
            left, top, right, _ = desktop.rectangle(hwnd, painted=True)
            desktop.activate(hwnd, ((left + right) // 2, top + round(14 * scale)))
        time.sleep(0.3)
    body = desktop.rectangle(hwnd, painted=surface == "settings")
    placement = {}
    if surface == "settings":
        left, top, right, bottom = desktop.work_area()
        margin = round(18 * scale)
        width, height = body[2] - body[0], body[3] - body[1]
        placement["natural_size"] = [width, height]
        if not (left + margin <= body[0] and top + margin <= body[1]
                and body[2] <= right - margin and body[3] <= bottom - margin):
            width = min(width, right - left - margin * 2)
            height = min(height, bottom - top - margin - round(42 * scale))
            if not desktop.position(hwnd, None, left + margin, top + margin, width, height, 0x14):
                raise RuntimeError("Settings could not be fitted to the Windows work area")
            time.sleep(0.5)
            body = desktop.rectangle(hwnd, painted=True)
            placement["fitted_to_display"] = True
    if surface == "settings":
        observed = observed_geometry(geometry, hwnd)
    if observed and "position" in observed:
        x, y, width, height = observed["position"]
        body = (x, y, x + width, y + height)
    render_scale = observed["scale"] if observed else scale
    for _ in range(3):
        margin = 18 if placement.get("fitted_to_display") else 44
        frame, background, origin = crop_surface(desktop, fixture, body, render_scale, margin)
        error = pixels.exterior_error(frame, background, origin[:2], (body[2] - body[0], body[3] - body[1]),
                                      2 if surface == "settings" else None)
        if error is not None and error < 10:
            break
        time.sleep(0.25)
    stem = f"{tag}-{tone}-{surface}"
    calendar_chevron = None
    if surface == "calendar" and observed:
        calendar_chevron = next((icon for icon in observed.get("icons", [])
                                 if icon[0] == "glyph" and icon[5] == "\ue76b"), None)
    dpi = desktop.dpi(hwnd)
    row, paired = measure(desktop, frame, background, origin, surface, render_scale,
                          args.out if tone != "flat" and tag in ("100", "app2x-win100") else None, stem, design,
                          icon_draw=calendar_chevron, window_dpi=dpi, observed=observed, geometry=geometry)
    if observed and observed.get("artwork"):
        row["artwork"] = True
    if tone == "flat":
        row["depth"], row["radii"] = {}, []
        if surface == "settings":
            row["radii"] = settings_controls(origin, observed or {}, render_scale, design)
        else:
            row["radii"] = [overlay_radius(observed, surface, design)]
            if tag == "100":
                row.update(overlay_depth(frame, background, origin, render_scale, design, observed or {},
                                         surface, geometry, hwnd, args.out, stem))
    else:
        row["inventory"] = review_icons(desktop, frame, origin, observed, tone, args.out, geometry)
    if surface == "settings" and tone != "flat":
        row["mica_type"] = desktop.backdrop_type(hwnd)
        row["mica_foreground"] = desktop.foreground() == hwnd
        x, y, r, b = origin
        strip_box = (x + (r - x) // 3, y + round(6 * render_scale),
                     x + (r - x) // 2, min(b, y + round(22 * render_scale)))
        strip = frame.crop(strip_box)
        row["mica_rgb"] = list(map(float, pixels.rgb(strip).mean(axis=(0, 1))))
        with desktop.focus_sink() as sink:
            time.sleep(.35)
            row["mica_inactive_verified"] = desktop.foreground() == sink
            inactive, _, _ = crop_surface(desktop, fixture, body, render_scale, margin)
            row["mica_inactive_type"] = desktop.backdrop_type(hwnd)
            row["mica_inactive_rgb"] = list(map(float, pixels.rgb(inactive.crop(strip_box)).mean(axis=(0, 1))))
            if row["mica_inactive_verified"]:
                inactive_dir = args.out / "settings"
                inactive_dir.mkdir(exist_ok=True)
                inactive_path = inactive_dir / f"{stem}-inactive.png"
                inactive.save(inactive_path)
                row["mica_inactive_image"] = inactive_path.relative_to(args.out).as_posix()
        desktop.activate(hwnd, ((body[0] + body[2]) // 2, body[1] + round(14 * scale)))
    path = args.out / "captures" / f"{stem}.png"
    path.parent.mkdir(exist_ok=True)
    frame.save(path)
    row["image"] = path.relative_to(args.out).as_posix()
    if surface == "settings" and geometry:
        try:
            pages = settings_pages(desktop, fixture, geometry, hwnd, observed, tone,
                                   render_scale, stem, args.out, design)
        except (OSError, RuntimeError, ValueError) as error:
            pages = [{"error": str(error)}]
        row["settings_pages"] = pages
        if tone == "flat":
            row["radii"].extend(arc for page in pages for arc in page.get("radii", []))
        else:
            row["inventory"].extend(icon for page in pages for icon in page.get("inventory", []))
    if surface == "dock" and observed and tone != "flat":
        row["dock_icons"] = icon_evidence(frame, origin, observed, tone, args.out, stem, "dock", geometry)
    return {"scale": tag, "wallpaper": tone, "surface": surface, "dpi": dpi,
            "app_scale": observed["scale"] if observed else None,
            "backdrop": observed.get("backdrop") if observed else None,
            "body_screen": list(body), "body_in_image": list(origin), **placement, **row}, paired


def capture_matrix(desktop, args, temporary, result):
    interiors = {}
    designs = tokens(args.worktree)
    art = temporary / "media-art.bmp"
    thumbnail = Image.new("RGB", (64, 64))
    draw = ImageDraw.Draw(thumbnail)
    draw.rectangle((0, 0, 31, 63), fill="#394769")
    draw.rectangle((32, 0, 63, 63), fill="#be825c")
    draw.ellipse((14, 14, 49, 49), fill="#76a7a7")
    thumbnail.save(art)
    for tag, percent, scale in (MATRIX[:1] if args.quick else MATRIX):
        if tag == "app2x-win100":
            # Check later against physical 100% geometry before accepting it as 2× evidence.
            result["app_scale_env"] = args.scale_env
        desktop.set_scale(percent)
        tones = ("light", "dark", "flat") if tag in ("100", "app2x-win100") else ("light", "dark")
        for tone in tones:
            path = fixture_for(tone)
            if tone == "flat":
                paper = Image.new("RGB", (32, 32), (128, 128, 128))
                path = temporary / "wallpaper-flat.png"
                paper.save(path)
            desktop.set_wallpaper(path)
            print(f"Capture {tag}, {tone}", flush=True)
            with Image.open(path) as image:
                paper = image.convert("RGB")
                island = [name for name in ("island-compact", "island-expanded") if name in args.surfaces]
                groups = ([island] if island else []) + [[name] for name in args.surfaces if name not in island]
                for surfaces in groups:
                    group = surfaces[0]
                    settings = group == "settings"
                    widget = group if group in runtime.WIDGETS else None
                    profile_path = temporary / f"{tag}-{tone}-{group}.json"
                    runtime.profile(profile_path, settings=settings, only_widget=widget,
                                    widgets=bool(widget), center=(desktop.box, scale), lock_widgets=tone == "flat")
                    if settings:
                        profile = json.loads(profile_path.read_text(encoding="utf-8"))
                        profile.update(clock_seconds=False, clock_format="24")
                        profile_path.write_text(json.dumps(profile), encoding="utf-8")
                    log = args.out / "logs" / f"{tag}-{tone}-{group}.txt"
                    use_observer = not args.app_argv and (not settings or not args.settings_cmd)
                    geometry = profile_path.with_suffix(".geometry.json") if use_observer else None
                    if tone == "flat":
                        profile = json.loads(profile_path.read_text(encoding="utf-8"))
                        profile.update(clock_mode="expanded")
                        if group == "dock":
                            # Expose the entire ambient falloff on the flat fixture.
                            profile.update(dock_position="top", notch=False)
                        profile_path.write_text(json.dumps(profile), encoding="utf-8")
                    command = app_command(args, profile_path, settings, geometry)
                    if use_observer and not settings and tone == "flat" and tag == "100":
                        command.append("--review")
                    if use_observer and group == "island-compact":
                        command.extend(("--media-art", str(art)))
                    # Raise Settings after launch so the fixture covers other
                    # windows but stays beneath the test-owned HWND.
                    with (desktop.plate(paper) as fixture,
                          runtime.launch(desktop, command, args.worktree,
                                         environment(args, scale == 2), log) as app):
                        try:
                            ready_title = title_for(group, args.settings_title)
                            app.window(ready_title)
                            time.sleep(1.2)
                        except RuntimeError as error:
                            result["errors"].append(f"{tag}/{tone}: {error}")
                        order = [name for name in surfaces if name != "island-expanded"]
                        if "island-expanded" in surfaces:
                            order.append("island-expanded")
                        for surface in order:
                            try:
                                row, pair = evidence_for(desktop, fixture, app, args, tag, tone, scale, surface,
                                                         designs, geometry)
                                result["captures"].append(row)
                                interiors[tag, surface, tone] = pair
                            except (OSError, RuntimeError, ValueError) as error:
                                result["errors"].append(f"{tag}/{tone}/{surface}: {error}")
                        if settings and geometry and tone == "light":
                            review = result.setdefault("settings_interaction", {})
                            try:
                                review[tag] = settings_checks.check(
                                    desktop, app.window(args.settings_title), geometry, profile_path,
                                    args.out / "settings", tag, observed_geometry)
                            except (OSError, RuntimeError, ValueError) as error:
                                review[tag] = {"pass": False, "error": str(error)}
                        dock = next((row for row in reversed(result["captures"])
                                     if (row["scale"], row["wallpaper"], row["surface"]) == (tag, tone, "dock")), None)
                        if "dock" in surfaces and dock and geometry:
                            try:
                                capture_search(desktop, fixture, app, geometry, args, tag, tone, dock, interiors, designs)
                            except (OSError, RuntimeError, ValueError) as error:
                                result["errors"].append(f"{tag}/{tone}/search: {error}")
    for tag, _, _ in (MATRIX[:1] if args.quick else MATRIX):
        for surface in [*(name for name in args.surfaces if name != "settings"), "search"]:
            pair = [interiors.get((tag, surface, tone)) for tone in ("light", "dark")]
            result["glass"].append({"scale": tag, "surface": surface, **pixels.glass(*pair)})


def benchmarks(desktop, args, temporary, result):
    settings = temporary / "performance.json"
    runtime.profile(settings)
    with runtime.launch(desktop, app_command(args, settings), args.worktree, environment(args),
                        args.out / "logs" / "performance.txt", track_cpu=True) as app:
        try:
            result["cold_start_ms"] = runtime.stable_open(app, app.started, timeout=15)
            result["warm_open"] = runtime.warm_open_times(app)
            result["open_ms"] = result["warm_open"]["median_ms"]
            render_log = settings.with_suffix(".render.log")
            if render_log.is_file():
                shutil.copyfile(render_log, args.out / "logs" / "performance-render.txt")
        except (OSError, RuntimeError) as error:
            result["errors"].append(str(error))
        app.window("GlassDesk Dock")
        result["idle"] = runtime.idle(app)
    if args.soak:
        runtime.profile(settings)
        print(f"Soak {args.soak:g} minutes", flush=True)
        with runtime.launch(desktop, app_command(args, settings), args.worktree, environment(args),
                            args.out / "logs" / "soak.txt") as app:
            with (args.out / "logs" / "soak-samples.jsonl").open("w", encoding="utf-8", buffering=1) as samples:
                result["soak"] = runtime.soak(app, args.soak, progress=samples)
        result["soak"].update(clean_exit=app.clean_exit, orphan_windows=app.orphan_windows)
        if error := result["soak"]["error"]:
            result["errors"].append(f"Soak ended early: {error}")


def test_branch(args, result):
    command = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"]
    with (args.out / "logs" / "unittest.txt").open("w", encoding="utf-8") as file:
        run = subprocess.run(command, cwd=args.worktree, stdout=file, stderr=subprocess.STDOUT,
                             env=environment(args))
    result["tests_exit_code"] = run.returncode


def provenance(worktree):
    return subprocess.check_output(["git", "-C", str(worktree), "rev-parse", "HEAD"], text=True).strip()


def soak_matches(worktree, commit, soak):
    tested = soak.get("commit", "")
    if not soak.get("restored") or len(tested) != 40 or any(c not in "0123456789abcdef" for c in tested):
        return False
    if tested == commit:
        return True
    # Permit later test/docs-only commits when the actual app and tokens are identical.
    paths = ["src", "contracts"]
    command = ["git", "-C", str(worktree), "diff", "--quiet", tested, commit, "--", *paths]
    return subprocess.run(command, check=False).returncode == 0


def manual_review(path, commit):
    if path is None:
        return {}
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("commit") != commit:
        raise ValueError("manual acceptance evidence is for a different commit")
    reviews = value.get("criteria", {})
    if not isinstance(reviews, dict):
        raise ValueError("manual review criteria must be a JSON object")
    for number, review in reviews.items():
        if (number not in {"4", "5", "6", "7", "8", "9", "13"}
                or not isinstance(review, dict) or type(review.get("pass")) is not bool
                or not isinstance(review.get("evidence"), str) or not review["evidence"].strip()):
            raise ValueError(f"invalid manual review entry for criterion {number}")
    return reviews


def assess(result):
    checks = {n: (False, "This criterion has no measured evidence.")
              for n in range(1, len(CRITERIA) + 1)}
    captures = {(r["scale"], r["wallpaper"], r["surface"]): r for r in result["captures"]}
    wanted = ("dock", "island-compact", "settings")
    widget = next((name for name in runtime.WIDGETS if name in result["surfaces"]), "clock")
    gate = [captures.get((tag, tone, surface)) for tag in ("100", "app2x-win100")
            for tone in ("light", "dark") for surface in (*wanted, widget)]
    all_gate = [r for r in result["captures"] if r["scale"] in ("100", "app2x-win100") and r["wallpaper"] in ("light", "dark")]
    raster = {}
    for surface in result["surfaces"]:
        a, b = [captures.get((tag, "light", surface)) for tag in ("100", "app2x-win100")]
        # Compare height: fractional dock width and compact text may legitimately change.
        raster[surface] = bool(a and b and b["dpi"] == 96 and b.get("app_scale", 2) in (None, 2)
                               and 1.85 <= b.get("natural_size", b["size"])[1] /
                               a.get("natural_size", a["size"])[1] <= 2.15)
    result["app2x_geometry_verified"] = raster
    complete = [r for r in gate if r and r["valid"] and r["dpi"] == 96 and len(r.get("crops", {})) == 3
                and all(r.get(kind, {}).get("sample", {}).get("edges", 0) > 0 for kind in ("icon", "text"))
                and (r["scale"] == "100" or raster[r["surface"]])]
    high_dpi = [captures.get(("175", tone, surface)) for tone in ("light", "dark")
                for surface in (*wanted, widget)]
    verified_175 = sum(bool(row and row["valid"] and row["dpi"] == 168) for row in high_dpi)
    icon_groups = [((captures.get((tag, tone, "dock")) or {}).get(key) or [])
                   for tag in ("100", "app2x-win100") for tone in ("light", "dark")
                   for key in ("dock_icons", "search_icons")]
    icon_crops = sum("crop" in icon for group in icon_groups for icon in group)
    icon_total = sum(map(len, icon_groups))
    search_complete = all(len(row.get("search_icons", [])) == row.get("search_result_count")
                          for tag in ("100", "app2x-win100") for tone in ("light", "dark")
                          if (row := captures.get((tag, tone, "dock"))))
    icon_coverage = all(icon_groups) and icon_crops == icon_total and search_complete
    checks[1] = (len(complete) == len(gate) and verified_175 == len(high_dpi) and icon_coverage,
                 f"{len(complete)}/{len(gate)} mandatory verified crop sets, "
                 f"{verified_175}/{len(high_dpi)} physical 175% companions, "
                 f"{icon_crops}/{icon_total} observed app/result crops across "
                 f"{sum(map(bool, icon_groups))}/{len(icon_groups)} required groups.")
    pixel_pass = sum(r["valid"] and (r["scale"] == "100" or raster[r["surface"]])
                     and all(r.get(k, {}).get("pass", False) for k in ("corner", "icon", "text"))
                     for r in all_gate)
    expected_pixels = len(runtime.SURFACES) * 4
    measured_icons = [icon for group in icon_groups for icon in group]
    icon_pass = sum(icon["pass"] for icon in measured_icons)
    shell_sources = sum(icon.get("method") == "area-source-over" for icon in measured_icons)
    checks[2] = (checks[1][0] and pixel_pass == expected_pixels and icon_pass == icon_total,
                 f"{pixel_pass}/{expected_pixels} required sets pass all three detail checks. "
                 f"{icon_pass}/{icon_total} dock/Search icons pass fringe, {shell_sources} with source alpha.")
    physical_dpi = {tag: round(percent * 96 / 100) for tag, percent, _ in MATRIX}
    overlay_glass = [*(surface for surface in runtime.SURFACES if surface != "settings"), "search"]

    def glass_verified(item):
        tag, surface = item["scale"], item["surface"]
        source = "dock" if surface == "search" else surface
        dpi_key = "search_dpi" if surface == "search" else "dpi"
        scale_ok = (tag != "app2x-win100" or (raster[source] and
                    (surface != "search" or all(captures.get((tag, tone, source), {}).get("search_app_scale") == 2
                                               for tone in ("light", "dark")))))
        return (item["pass"] and scale_ok and all(captures.get((tag, tone, source), {}).get(dpi_key) == physical_dpi[tag]
                        for tone in ("light", "dark")))

    measured_glass = {(row["scale"], row["surface"]): row for row in result["glass"]}
    expected_pairs = [(tag, surface) for tag in physical_dpi for surface in overlay_glass]
    glass_pass = sum(glass_verified(measured_glass[tag, surface]) for tag, surface in expected_pairs
                     if (tag, surface) in measured_glass)
    expected_glass = len(expected_pairs)
    checks[3] = (glass_pass == expected_glass,
                 f"{glass_pass}/{expected_glass} required overlay surface/scale pairs show blur and transmission.")
    result["mica"] = []
    for tag, _, _ in MATRIX:
        light, dark = [captures.get((tag, tone, "settings"), {}) for tone in ("light", "dark")]
        backdrop = [row.get("mica_type") for row in (light, dark)]
        rgb_pair = [row.get("mica_rgb") for row in (light, dark)]
        shift = (max(abs(a - b) for a, b in zip(*rgb_pair)) if all(rgb_pair) else None)
        foreground = [row.get("mica_foreground", False) for row in (light, dark)]
        inactive_rgb = [row.get("mica_inactive_rgb") for row in (light, dark)]
        inactive_shift = (max(abs(a - b) for a, b in zip(*inactive_rgb)) if all(inactive_rgb) else None)
        result["mica"].append({"scale": tag, "backdrop_types": backdrop, "wallpaper_shift_rgb": shift,
                               "active_verified": foreground, "active_rgb": rgb_pair,
                               "inactive_verified": [row.get("mica_inactive_verified", False) for row in (light, dark)],
                               "inactive_rgb": inactive_rgb, "inactive_wallpaper_shift_rgb": inactive_shift,
                               "pass": all(foreground) and backdrop == [2, 2] and shift is not None and shift >= 2
                               and all(row["dpi"] == physical_dpi[tag] for row in (light, dark))
                               and (tag != "app2x-win100" or raster.get("settings", False))})
    overlay_surfaces = [name for name in runtime.SURFACES if name != "settings"]
    flat = [captures.get(("100", "flat", surface), {}).get("depth") or {} for surface in overlay_surfaces]
    flat.append(captures.get(("100", "flat", "dock"), {}).get("search_flat", {}).get("depth", {}))
    parts = ("border", "sheen", "shadow", "padding", "typography")
    totals = [sum(row.get(part + "_pass", False) for row in flat) for part in parts]
    checks[4] = (min(totals) == len(flat),
                 f"{len(flat)} overlay surfaces, " +
                 ", ".join(f"{part} {count}/{len(flat)}" for part, count in zip(parts, totals)) +
                 ". [Readings](summary.json)")
    radius_surfaces = (*runtime.SURFACES, "search")
    radius_groups = []
    for tag in ("100", "app2x-win100"):
        for surface in radius_surfaces:
            source = "dock" if surface == "search" else surface
            row = captures.get((tag, "flat", source), {}) if tag == "100" or raster.get(source) else {}
            if surface == "search":
                row = row.get("search_flat", {})
            radius_groups.append(row.get("radii", []))
    radius_pass = 0
    for index, group in enumerate(radius_groups):
        scale_index, surface_index = divmod(index, len(radius_surfaces))
        surface = radius_surfaces[surface_index]
        if surface == "settings":
            tag = ("100", "app2x-win100")[scale_index]
            pages = captures.get((tag, "flat", surface), {}).get("settings_pages", [])
            if len({row["page"] for row in pages if row.get("radii")}) != 5:
                continue
        radius_pass += bool(group) and all(row["pass"] for row in group)
    fitted = [row for group in radius_groups for row in group if "radius_dip" in row]
    worst = max((abs(row["radius_dip"] - row["expected_dip"]) for row in fitted), default=None)
    checks[5] = (radius_pass == len(radius_groups),
                 f"{radius_pass}/{len(radius_groups)} surface/scale groups within 1 DIP, "
                 f"{len(fitted)} fitted arcs, max error {worst if worst is None else round(worst, 2)} DIP.")
    inventories = [r.get(key, []) if r and r["dpi"] == physical_dpi[tag]
                   and (tag != "app2x-win100" or raster.get(surface)) else []
                   for tag, _, _ in MATRIX for tone in ("light", "dark")
                   for surface in runtime.SURFACES
                   for r in [captures.get((tag, tone, surface))]
                   for key in (("inventory", "search_inventory") if surface == "dock" else ("inventory",))]
    observed_icons = [row for group in inventories for row in group]
    standins = sum(not row["real"] for row in observed_icons)
    crisp = sum(row["pass"] for row in observed_icons)
    covered = sum(map(bool, inventories))
    settings_runs = [captures.get((tag, tone, "settings"), {}).get("settings_pages", [])
                     for tag, _, _ in MATRIX for tone in ("light", "dark")]
    settings_pages_read = sum(len(set(page["page"] for page in run if page.get("inventory")))
                              for run in settings_runs)
    expected_pages = 5 * len(settings_runs)
    checks[6] = (covered == len(inventories) and crisp == len(observed_icons) and search_complete
                 and settings_pages_read == expected_pages,
                 f"{covered}/{len(inventories)} runtime inventories, "
                 f"{settings_pages_read}/{expected_pages} additional Settings pages, {standins} stand-ins, "
                 f"{crisp}/{len(observed_icons)} draws pass fringe and sharpness.")
    for number, key, names in ((7, "motion", ("hover", "press", "open", "close")),
                               (8, "alignment", ("drag", "resize")),
                               (13, "recovery", ("safe", "taskbar", "reset"))):
        entries = result.get(key, {})
        count = sum(entries.get(name, {}).get("pass", False) for name in names)
        checks[number] = (count == len(names), f"{count}/{len(names)} checks pass. " +
                          "; ".join(f"{name} {entries.get(name, {}).get('summary', '0 samples')}"
                                    for name in names) + ". [Readings](summary.json)")
    checks[9] = (False, "Settings interaction and toolkit review required.")
    if settings := result.get("settings_interaction"):
        passed = sum(bool((row := settings.get(tag, {})).get("pass") and row["dpi"] == round(percent * .96)
                          and abs(row["qt_scale"] - scale) < .01) for tag, percent, scale in MATRIX)
        checks[9] = (passed == len(MATRIX), f"{passed}/{len(MATRIX)} scale passes. "
                     "Keyboard focus, keyboard and pointer toggle persistence, and styled dropdown selection. "
                     "[Captures](settings/)")
    if idle := result.get("idle"):
        checks[10] = (idle["cpu_percent"] < 1,
                      f"{idle['cpu_percent']:.3f}% of {idle['logical_cpus']} logical CPUs, "
                      f"{idle['ram_mib']:.1f} MiB total working set over {idle['sample_seconds']:.1f} s.")
    if (opened := result.get("open_ms")) is not None:
        checks[11] = (opened < 300,
                      f"{opened:.1f} ms median of {len(result['warm_open']['samples_ms'])} warm WM_HOTKEY opens. "
                      f"{result['cold_start_ms']:.1f} ms cold startup. [Readings](summary.json)")
    soak = result.get("soak", {})
    samples = soak.get("samples", [])
    clean = (soak.get("requested_minutes", 0) >= 30 and bool(samples)
             and set(soak.get("trends", {})) == set(runtime.LEAK_LIMITS)
             and soak.get("clean_exit") and not soak.get("orphan_windows")
             and not soak.get("error") and soak["samples"][-1]["seconds"] >= 30 * 60
             and all(not trend["leak"] for trend in soak["trends"].values()))
    tests = result.get("tests_exit_code") == 0
    check12 = (f"Unit test exit {result.get('tests_exit_code', 'unmeasured')}. "
               f"Soak samples {len(samples)}, clean 30-minute soak {'yes' if clean else 'no'}.")
    if soak.get("error"):
        check12 += f" App ended early after {samples[-1]['seconds']:.1f} s. {soak['error']}." if samples else " App ended before sampling."
    if soak.get("commit") and soak["commit"] != result.get("commit"):
        check12 += f" Soak on `{soak['commit'][:7]}` with identical src/ and contracts/."
    if trends := soak.get("trends"):
        slopes = ", ".join(f"{name} {entry['per_minute']:+.3f}/min" for name, entry in trends.items())
        check12 += f" Slopes {slopes}. Orphaned windows {len(soak['orphan_windows'])}."
    checks[12] = (tests and clean, check12)
    widget = result.get("widget_interactions", {})
    if by_widget := widget.get("by_widget"):
        for number, label in ((14, "direct drag, persistence and snapping"),
                              (15, "hover controls, hide, tray and dock restore")):
            passed = [name for name in runtime.WIDGETS if by_widget.get(name, {}).get(str(number), {}).get("pass")]
            checks[number] = (len(passed) == len(runtime.WIDGETS),
                              f"{len(passed)}/{len(runtime.WIDGETS)} widgets pass {label}. "
                              f"Passes: {', '.join(passed) or 'none'}. [Frames](widgets/)")
    if drag := widget.get("14"):
        checks[14] = (drag.get("pass", False),
                      f"Clock positions before drag {drag['before'][:2]}, after release {drag['after'][:2]}, "
                      f"after restart {(drag.get('restart') or [])[:2]}. "
                      f"Saved drag position {drag.get('persisted', False)}. "
                      f"Snap enabled {drag['snap_enabled']}, observed {drag['snap']}. [Frames](widgets/)")
    if controls := widget.get("15"):
        checks[15] = (controls["pass"],
                      f"Clock hover hide {controls['hover_controls']['hide']}, lock {controls['hover_controls']['lock']}. "
                      f"Context menu {', '.join(controls['widget_menu']) or 'unobserved'}. "
                      f"Hide {controls['hide']}, tray restore {controls['tray_restore']}, "
                      f"dock restore {controls['dock_restore']}. [Hover frame]({controls['hover_image']})")
    for key, review in result.get("manual_review", {}).items():
        number = int(key)
        if number == 9:
            checks[number] = (review["pass"], review["evidence"])
    return [{"criterion": n, "label": CRITERIA[n - 1], "status": "PASS" if checks[n][0] else "FAIL",
             "evidence": checks[n][1]} for n in range(1, len(CRITERIA) + 1)]


def contact_sheet(rows, out):
    cell_w, cell_h = 276, 166
    columns = min(4, len(rows))
    canvas = Image.new("RGB", (cell_w * columns, cell_h * ((len(rows) + columns - 1) // columns)), "#20252d")
    draw = ImageDraw.Draw(canvas)
    for index, row in enumerate(rows):
        x, y = (index % columns) * cell_w, (index // columns) * cell_h
        with Image.open(out / row["image"]) as source:
            source.thumbnail((cell_w - 12, cell_h - 27))
            canvas.paste(source, (x + (cell_w - source.width) // 2, y + 21))
        draw.text((x + 8, y + 4), f"{row['surface']} / {row['wallpaper']}", fill="white")
    return canvas


def build_key(result, out):
    import shutil

    key = out / "key"
    key.mkdir(exist_ok=True)
    for tag, _, _ in MATRIX:
        rows = [row for row in result["captures"] if row["scale"] == tag and row["valid"]]
        if rows:
            contact_sheet(rows, out).save(key / f"sheet-{tag}.png")
    for label in ("corner", "halo", "fringe", "icon", "text"):
        category = "corner" if label in ("halo", "fringe") else label
        candidates = [row for row in result["captures"] if category in row.get("crops", {}) and row["valid"]]
        if not candidates:
            continue
        def severity(row):
            values = row[category]
            if label in ("halo", "fringe"):
                return values.get("halo_luma" if label == "halo" else "fringe_rgb", -1)
            if label == "corner":
                return (not values["pass"], values.get("longest_hard_run_px", 0),
                        -values.get("intermediate_fraction", 0))
            return (not values["pass"], values.get("sample", {}).get("rise_px", 0))
        worst = max(candidates, key=severity)
        shutil.copyfile(out / worst["crops"][category], key / f"worst-{label}.png")
    captured = {(row["scale"], row["surface"], row["wallpaper"]): row
                for row in result["captures"] if row["valid"]}
    glass_pairs = []
    for item in result["glass"]:
        pair = [captured.get((item["scale"], item["surface"], tone)) for tone in ("light", "dark")]
        if not all(pair) or "wallpaper_retention" not in item:
            continue
        retention = item["wallpaper_retention"]
        gain = max((abs(item[tone]["stripe_gain"]) for tone in ("light", "dark") if item[tone]), default=1)
        shortfall = max(0.07 - retention, retention - 0.80, gain - 0.55)
        glass_pairs.append((shortfall, pair))
    if glass_pairs:
        worst_pair = max(glass_pairs, key=lambda candidate: candidate[0])[1]
        contact_sheet(worst_pair, out).save(key / "worst-glass.png")


def review_tables(result):
    flat = {(row["scale"], row["surface"]): row for row in result["captures"] if row["wallpaper"] == "flat"}

    def reading(value, precision):
        return "—" if value is None else f"{value:.{precision}f}"

    rows = ["", "### C4 flat-fixture depth", "",
            "| Surface | Border alpha top / bottom | Sheen alpha start / end | Shadow luma 2 / 24 DIP | First ink DIP | Type |",
            "|---|---|---|---|---:|---|"]
    search = flat.get(("100", "dock"), {}).get("search_flat", {})
    depth_rows = {name: flat.get(("100", name), {}) for name in runtime.SURFACES if name != "settings"}
    for surface, row in {**depth_rows, "search": search}.items():
        depth = row.get("depth", {})
        border = " / ".join(reading(depth.get(key), 3) for key in ("border_top_alpha", "border_bottom_alpha"))
        sheen = " / ".join(reading(depth.get(key), 3) for key in ("sheen_top_alpha", "sheen_end_alpha"))
        shadow = " / ".join(reading(depth.get(key), 2) for key in ("shadow_contact_luma", "shadow_24dip_luma"))
        padding = reading(depth.get("padding_dip"), 1)
        type_result = "PASS" if depth.get("typography_pass") else "FAIL"
        rows.append(f"| {surface} | {border} | {sheen} | {shadow} | {padding} | {type_result} |")
    rows.extend(["", "### C5 fitted radii", "",
                 "| Surface | Expected DIP | 100% fit / requested DIP | 2× fit / requested DIP |", "|---|---:|---:|---:|"])
    for surface in (*runtime.SURFACES, "search"):
        groups = [(flat.get((tag, "dock"), {}).get("search_flat", {}) if surface == "search"
                   else flat.get((tag, surface), {})).get("radii", []) for tag in ("100", "app2x-win100")]
        fitted = []
        for group in groups:
            radii = [item["radius_dip"] for item in group if "radius_dip" in item]
            requested = sorted({item["requested_dip"] for item in group if "requested_dip" in item})
            request = ", ".join(f"{value:g}" for value in requested) or "—"
            if len(radii) > 1:
                fitted.append(f"{min(radii):.2f}–{max(radii):.2f} / {request} ({len(radii)}/{len(group)} arcs)")
            else:
                fitted.append(f"{reading(radii[0] if radii else None, 2)} / {request}")
        expected = next((item["expected_dip"] for group in groups for item in group if "expected_dip" in item), None)
        rows.append(f"| {surface} | {reading(expected, 0)} | {' | '.join(fitted)} |")
    island = next((row for row in result["glass"]
                   if (row["scale"], row["surface"]) == ("100", "island-compact")), {})
    if island.get("light") and island.get("dark"):
        artwork = sum(row.get("artwork", False) for row in result["captures"]
                      if row["scale"] == "100" and row["surface"] == "island-compact"
                      and row["wallpaper"] in ("light", "dark"))
        rows.extend(["", "### Compact island at Windows 100%", "",
                     f"Fixture artwork recorded in {artwork}/2 captures. See [light](captures/100-light-island-compact.png) and "
                     "[dark](captures/100-dark-island-compact.png) captures.",
                     "", "| Fixture | Stripe tiles | Stripe gain |", "|---|---:|---:|",
                     *(f"| {tone} | {island[tone]['tiles']} | {island[tone]['stripe_gain']:+.4f} |"
                       for tone in ("light", "dark")),
                     "", f"Broad wallpaper transmission {island['wallpaper_retention']:.1%}."])
    return rows


def write_summary(result, out):
    result["criteria"] = assess(result)
    (out / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    rows = ["# GlassDesk QA", "", f"Commit `{result['commit']}`.", "",
            "| # | Criterion | Status | Evidence |", "|---|---|---|---|"]
    for criterion in result["criteria"]:
        evidence = criterion["evidence"].replace("|", r"\|").replace("\n", " ")
        rows.append("| {criterion} | {label} | **{status}** | {evidence} |".format(
            **{**criterion, "evidence": evidence}))
        if criterion["criterion"] == 3:
            mica = result["mica"]
            passed = sum(item["pass"] for item in mica)
            detail = "; ".join(f"{item['scale']} {item['backdrop_types']}, "
                               f"{item['wallpaper_shift_rgb']:.2f} RGB" if item["wallpaper_shift_rgb"] is not None
                               else f"{item['scale']} {item['backdrop_types']}, no colour sample" for item in mica)
            rows.append(f"| 3b | Settings Mica | **{'PASS' if passed == len(MATRIX) else 'FAIL'}** | "
                        f"{passed}/{len(MATRIX)} pairs with type 2 and ≥2 RGB shift. {detail}. |")
    rows.extend(["", f"Display restored and verified: **{result.get('restored', False)}**.",
                 "", "[Key images](key/) · [Measurements](summary.json) · [Unit test log](logs/unittest.txt)"])
    rows.extend(review_tables(result))
    if (out / "logs/soak.txt").is_file():
        rows.extend(["", "[Soak process log](logs/soak.txt) · [Raw soak samples](logs/soak-samples.jsonl)"])
    if result["errors"]:
        rows.extend(["", "## Capture and runtime issues", "", *(f"- {error}" for error in result["errors"])])
    (out / "summary.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("\n".join(f"{r['status']:4} {r['criterion']:2} {r['evidence']}" for r in result["criteria"]))


def main(argv=None):
    args = arguments(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "logs").mkdir()
    result = {"commit": provenance(args.worktree), "surfaces": list(args.surfaces), "captures": [], "glass": [],
              "errors": []}
    result["manual_review"] = manual_review(args.review_file, result["commit"])
    if args.soak_result:
        soak = json.loads(args.soak_result.read_text(encoding="utf-8"))
        if not soak_matches(args.worktree, result["commit"], soak):
            raise ValueError("soak evidence must match the tested runtime and verify display restoration")
        result["soak"] = soak
    desktop = Desktop()
    foreground = desktop.foreground()
    try:
        test_branch(args, result)
        with TemporaryDirectory(prefix="glassdesk-qa-") as scratch:
            with desktop.restore_after(args.restore_wallpaper):
                pointer = desktop.pointer()
                try:
                    left, top = desktop.box[:2]
                    desktop.move_pointer(left + 5, top + 5)
                    capture_matrix(desktop, args, Path(scratch), result)
                finally:
                    desktop.move_pointer(*pointer)
            if not args.quick:
                with desktop.restore_after(args.restore_wallpaper):
                    run_review_checks(desktop, args, Path(scratch), result)
                    run_widget_checks(desktop, args, Path(scratch), result)
                    benchmarks(desktop, args, Path(scratch), result)
    except (RuntimeError, OSError, ValueError, KeyboardInterrupt) as error:
        result["errors"].append(str(error) or type(error).__name__)
    finally:
        desktop.restore_foreground(foreground)
        result["restored"] = (desktop.scale() == 100 and
                              desktop.wallpaper() == args.restore_wallpaper.resolve())
        build_key(result, args.out)
        write_summary(result, args.out)
    return int(not result["restored"] or not all(row["pass"] for row in result["mica"])
               or any(row["status"] == "FAIL" for row in result["criteria"]))


def run_review_checks(desktop, args, scratch, result):
    from tools.qa import frame_checks, recovery_checks

    if args.app_argv:
        return
    (args.out / "review").mkdir(exist_ok=True)

    def command(profile, geometry):
        return app_command(args, profile, geometry=geometry)

    env = environment(args)
    motion, alignment, recovery = (result.setdefault(key, {}) for key in ("motion", "alignment", "recovery"))
    motion_probe = partial(frame_checks.probe_motion, easing=tokens(args.worktree).get("motion", {}).get("easing"))
    for name, probe, output in (
            ("Motion", motion_probe, motion),
            ("Alignment", frame_checks.probe_alignment, alignment),
            ("safe", recovery_checks.safe_mode, recovery),
            ("taskbar", recovery_checks.restore_taskbar, recovery),
            ("reset", recovery_checks.reset_appearance, recovery)):
        try:
            if output is recovery:
                output[name] = probe(desktop, args.worktree, command, env, scratch, args.out)
            else:
                probe(desktop, args.worktree, command, env, scratch, args.out, output)
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
            result["errors"].append(f"{name} probe: {error}")


def run_widget_checks(desktop, args, scratch, result):
    from tools.qa import widget_checks

    if args.app_argv:
        return
    observations = result["widget_interactions"] = {}
    try:
        widget_checks.probe(desktop, args.worktree,
                            lambda profile, geometry: app_command(args, profile, geometry=geometry),
                            environment(args), scratch, args.out, observations)
    except (OSError, RuntimeError, ValueError) as error:
        result["errors"].append(f"Widget interactions: {error}")


if __name__ == "__main__":
    sys.exit(main())
