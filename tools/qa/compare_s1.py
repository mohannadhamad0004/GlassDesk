"""Recapture both S1 implementations and calibrate the pixel detector."""

import argparse
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PIL import Image, ImageDraw

from tools.qa.display import Desktop, SPOTLIGHT, bind
from tools.qa import pixels, runtime
from tools.qa.run import HERE, MATRIX, crop_surface, fixture_for, measure, provenance, tokens


S1_A_DETAILS = ((13, 71, 30, 88, 11), (13, 32, 122, 71, 40))
S1_B_DETAILS = ((15, 72, 36, 95, 11), (15, 32, 134, 74, 40))


def diagnostics(app):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        app.require_running()
        for line in app.log.read_text(encoding="utf-8").splitlines():
            if line.startswith('{"event": "first-frame"'):
                return json.loads(line)
        time.sleep(0.08)
    raise RuntimeError("QML did not emit first-frame diagnostics")


def align(desktop, hwnd, scale, margin_dips):
    left, top, right, bottom = desktop.rectangle(hwnd)
    margin = round(margin_dips * scale)
    width, height = right - left - margin * 2, bottom - top - margin * 2
    expected = (round(218 * scale), round(112 * scale))
    if abs(width - expected[0]) > 1 or abs(height - expected[1]) > 1:
        raise RuntimeError(f"unexpected clock body {width}×{height}, expected {expected}")
    left, top, right, bottom = desktop.box
    x = (left + right - expected[0]) // 2
    y = (top + bottom - expected[1]) // 2 - 60
    if not desktop.position(hwnd, W.HWND(-1), x - margin, y - margin, 0, 0, 0x51):
        raise C.WinError(C.get_last_error())
    time.sleep(1.25)
    actual = desktop.rectangle(hwnd)
    if actual[:2] != (x - margin, y - margin):
        raise RuntimeError(f"failed to position clock in reference scene: {actual}")
    # Qt can round the odd-DPI frame by one pixel. Use the shared rectangle so
    # both scene crops have the same screen coordinates.
    return x, y, x + expected[0], y + expected[1]


def capture_clock(desktop, fixture, args, temporary, tag, percent, scale, tone, backend):
    profile = temporary / "clock-settings.json"
    runtime.profile(profile, clock=(300, 180))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("QT_SCALE_FACTOR", None)
    settings = args.win32
    expected_dpi = round(96 * percent / 100)
    if backend == "win32":
        command = [sys.executable, "-B", str(HERE / "s1_clock.py"), str(args.win32),
                   str(round(scale * 100)), str(profile)]
    else:
        settings = args.qml
        if scale == 2:
            env["QT_SCALE_FACTOR"] = "2"
        command = [str(args.qml_python), "-B", str(args.qml / "spike/qml/main.py"), "--diagnostics"]
    stem = f"{backend}-{tag}-{tone}"
    with runtime.launch(desktop, command, settings, env, args.out / "logs" / f"{stem}.txt") as app:
        if backend == "win32":
            hwnd = app.window("GlassDesk Clock")
            details = S1_A_DETAILS
            expected_backend = "host backdrop"
        else:
            first = diagnostics(app)
            if first.get("backdrop") != "clipped" or not first.get("underlay") or first["dpr"] != scale:
                raise RuntimeError(f"unexpected Qt renderer diagnostics: {first}")
            desktop.raise_window(first["underlay"])
            hwnd = first["hwnd"]
            details = S1_B_DETAILS
            expected_backend = "QML composition underlay"
        dpi = desktop.dpi(hwnd)
        if dpi != expected_dpi:
            raise RuntimeError(f"{stem} HWND reported {dpi} DPI, expected {expected_dpi}")
        rect = align(desktop, hwnd, scale, 40)
        offset = None
        for _ in range(4):
            image, background, origin = crop_surface(desktop, fixture, rect, scale)
            exterior = pixels.exterior_error(image, background, origin[:2],
                                             (rect[2] - rect[0], rect[3] - rect[1]))
            if exterior is not None and exterior < 10:
                offset = pixels.body_offset(image, background, origin)
                if max(map(abs, offset)) <= 1:
                    break
                left, top = desktop.rectangle(hwnd)[:2]
                desktop.position(hwnd, W.HWND(-1), left - offset[0], top - offset[1], 0, 0, 0x51)
            else:
                desktop.raise_window(hwnd)
            time.sleep(0.35)
        if offset is None or max(map(abs, offset)) > 1:
            raise RuntimeError(f"{stem} did not align to fixture (last body offset: {offset})")
        row, interior = measure(desktop, image, background, origin, "clock", scale, args.out,
                                stem, tokens(args.win32), details)
    return image, interior, {"scale": tag, "wallpaper": tone, "body": list(rect), "dpi": dpi,
                             "visible_body_offset_px": list(offset),
                             "renderer": expected_backend, **row}


def native_control(desktop, fixture, out):
    """Use a stock HWND with a DWM-drawn frame as the native Windows control."""
    u = desktop.user
    create = bind(u, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR,
                  W.DWORD, C.c_int, C.c_int, C.c_int, C.c_int, W.HWND,
                  W.HMENU, W.HINSTANCE, C.c_void_p)
    hwnd = create(0x08000008, "STATIC", "Windows QA reference", 0x00CF0000,
                  820, 380, 280, 160, None, None, None, None)
    if not hwnd:
        raise C.WinError(C.get_last_error())
    try:
        preference = C.c_int(2)  # DWMWCP_ROUND
        bind(desktop.dwm, "DwmSetWindowAttribute", C.c_long, W.HWND, W.DWORD, C.c_void_p, W.DWORD)(
            hwnd, 33, C.byref(preference), C.sizeof(preference))
        desktop.position(hwnd, W.HWND(-1), 0, 0, 0, 0, 0x53)
        desktop.pump()
        time.sleep(0.4)
        rect = desktop.rectangle(hwnd, painted=True)
        frame, background, origin = crop_surface(desktop, fixture, rect, 1)
        frame.save(out / "calibration-native-window.png")
        return {"corner": pixels.corner(frame, background, origin[:2], 8),
                "text_native": pixels.edge_profile(desktop.glyph("12:58 GlassDesk", 13)),
                "icon_native": pixels.edge_profile(desktop.glyph("\ue713\ue721", 16, True))}
    finally:
        desktop.destroy(hwnd)


def main_dock(desktop, fixture, args, temporary):
    path = temporary / "main-dock.json"
    runtime.profile(path, widgets=False)
    cmd = [sys.executable, "-B", str(args.old / "src/v11.py"), "--settings", str(path),
           "--experimental-backdrop", "solid"]
    with runtime.launch(desktop, cmd, args.old, os.environ, args.out / "logs" / "main-dock.txt") as app:
        hwnd = app.window("GlassDesk Dock")
        time.sleep(1.2)
        rect = desktop.rectangle(hwnd)
        image, background, origin = crop_surface(desktop, fixture, rect, 1)
        # This legacy renderer takes the 20 DIP radius from its profile.
        row, _ = measure(desktop, image, background, origin, "dock", 1, args.out, "main-dock",
                         {"radius": {"dock": 20}})
        image.save(args.out / "calibration-main-dock.png")
        return {"backend": "legacy solid HRGN", **row}


def join_images(left, right, out):
    canvas = Image.new("RGB", (left.width + right.width, max(left.height, right.height) + 22), "#20252d")
    draw = ImageDraw.Draw(canvas)
    for x, image, label in ((0, left, "S1-A  Win32"), (left.width, right, "S1-B  QML")):
        canvas.paste(image, (x, 22))
        draw.text((x + 8, 5), label, fill="white")
    canvas.save(out)


def write_report(args, backend, rows, glass, calibration, restored):
    commit = args.win32_commit if backend == "win32" else args.qml_commit
    value = {"commit": commit, "captures": rows, "glass": glass, "display_restored": restored,
             "calibration": calibration}
    (args.out / f"{backend}-summary.json").write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    lines = [f"# S1 {backend} clock", "", f"Source commit `{commit}`.", "",
             "| Scale | Wallpaper | Fixture matched | Smooth edge | Native icon test | Native text test |",
             "|---|---|---|---|---|---|"]
    for row in rows:
        marks = [row["valid"], *(row.get(item, {}).get("pass", False) for item in ("corner", "icon", "text"))]
        scores = " | ".join("PASS" if value else "FAIL" for value in marks)
        lines.append(f"| {row['scale']} | [{row['wallpaper']}]({row['scale']}-{row['wallpaper']}.png) | {scores} |")
    lines.extend(["", f"Display restored to 100% and the original wallpaper: **{restored}**.",
                  "", "The JSON contains raw corner, sharpness and paired wallpaper measurements."])
    (args.out / f"{backend}-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("win32", "qml", "qml-python", "old", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--qml-commit", required=True)
    parser.add_argument("--restore-wallpaper", type=Path, default=SPOTLIGHT)
    args = parser.parse_args()
    args.win32_commit = provenance(args.win32)
    args.out.mkdir(exist_ok=False, parents=True)
    (args.out / "logs").mkdir()
    desktop = Desktop()
    backends = ("win32", "qml")
    rows = {backend: [] for backend in backends}
    comparisons = {backend: [] for backend in backends}
    calibration = {}
    with TemporaryDirectory(prefix="glassdesk-s1-compare-") as temporary:
        with desktop.restore_after(args.restore_wallpaper):
            for tag, percent, scale in MATRIX:
                desktop.set_scale(percent)
                interiors = {backend: [] for backend in backends}
                for tone in ("light", "dark"):
                    wallpaper = fixture_for(tone)
                    desktop.set_wallpaper(wallpaper)
                    with Image.open(wallpaper) as image, desktop.plate(image.convert("RGB")) as fixture:
                        if tag == "100" and tone == "light":
                            calibration["native"] = native_control(desktop, fixture, args.out)
                            calibration["main_dock"] = main_dock(desktop, fixture, args, Path(temporary))
                        frames = []
                        for backend in backends:
                            print(f"{backend} {tag} {tone}", flush=True)
                            frame, interior, row = capture_clock(desktop, fixture, args, Path(temporary),
                                                                tag, percent, scale, tone, backend)
                            rows[backend].append(row)
                            frames.append(frame)
                            interiors[backend].append(interior)
                        join_images(*frames, args.out / f"{tag}-{tone}.png")
                for backend in backends:
                    comparisons[backend].append({"scale": tag, **pixels.glass(*interiors[backend])})
    restored = desktop.scale() == 100 and desktop.wallpaper() == args.restore_wallpaper.resolve()
    for backend in backends:
        write_report(args, backend, rows[backend], comparisons[backend], calibration, restored)
    return int(not restored)


if __name__ == "__main__":
    sys.exit(main())
