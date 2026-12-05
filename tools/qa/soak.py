"""Exercise the visible GlassDesk surfaces while recording stability samples."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

from PIL import Image

from . import runtime
from .display import Desktop, SPOTLIGHT
from .run import environment, provenance
from .widget_checks import drag, wait_for


V3_ACTIONS = ("toggles", "levels", "shelf", "stack", "badge", "settings")


def target_point(row, target, fraction=0.5):
    x, y, _, _ = row["position"]
    left, top, right, bottom, _ = target
    scale = row["scale"]
    return (x + round((left + (right - left) * fraction) * scale),
            y + round((top + bottom) / 2 * scale))


class Workload:
    def __init__(self, app, state, media_events, progress, out):
        self.app, self.desktop = app, app.desktop
        self.state, self.media_events = state, media_events
        self.progress, self.out = progress, out
        self.counts, self.failures = {}, {}
        self.cycle = 0
        self.badges = []

    def read(self):
        try:
            return json.loads(self.state.read_text(encoding="utf-8"))
        except (FileNotFoundError, PermissionError):
            # The publisher can briefly hold the Windows file open during replace.
            return {}

    def expect(self, lookup, message, timeout=2):
        def observe():
            self.app.require_running()
            return lookup()

        observed = wait_for(observe, timeout)
        if observed is None:
            raise RuntimeError(message)
        return observed

    def row(self, hwnd):
        return self.read().get(str(hwnd))

    def surface(self, name):
        hwnd = self.app.window(f"GlassDesk {name}", timeout=2)
        row = self.expect(lambda: self.row(hwnd), f"{name} geometry unavailable")
        return hwnd, row

    def hover(self, name, choose):
        hwnd, row = self.surface(name)
        target = next((hit for hit in row["targets"] if choose(hit[-1])), None)
        if target is None:
            raise RuntimeError(f"No {name} hover target")
        self.desktop.move_pointer(*target_point(row, target))
        self.expect(lambda: (self.row(hwnd) or {}).get("hover") == target[-1], f"{name} hover absent")

    def seek(self):
        hwnd, row = self.surface("Music")
        track = next((hit for hit in row["targets"] if hit[-1] == repr("music-track")), None)
        if track is None:
            raise RuntimeError("Music seek track unavailable")
        before = self.media_events.stat().st_size if self.media_events.exists() else 0
        fraction = 0.25 if self.cycle % 2 else 0.75
        start = target_point(row, track)
        self.desktop.move_pointer(*start)
        self.expect(lambda: (self.row(hwnd) or {}).get("hover") == track[-1], "Music seek target obscured")
        drag(self.desktop, start, target_point(row, track, fraction))
        self.expect(lambda: self.media_events.exists() and self.media_events.stat().st_size > before,
                    "Media fixture received no seek request")

    def hotkey(self, identifier, key):
        hwnd = self.app.window("GlassDesk Recovery", timeout=2)
        if not self.desktop.post(hwnd, 0x0312, identifier, (key << 16) | 3):  # WM_HOTKEY, Ctrl+Alt
            raise OSError("Could not deliver the hotkey to GlassDesk Recovery")

    def search(self):
        self.hotkey(2, 0x46)
        hwnd, row = self.surface("Search")
        try:
            for char in "not":
                if not self.desktop.post(row["edit"], 0x0102, ord(char), 1):  # WM_CHAR to the owned EDIT
                    raise OSError("Could not type into Search")

            def results():
                current = self.row(hwnd) or {}
                if current.get("query") == "not" and current["targets"] and not current["busy"]:
                    return current

            row = self.expect(results, "Typed Search query produced no settled row", timeout=5)
            point = target_point(row, row["targets"][0])
            self.desktop.move_pointer(*point)
            self.expect(lambda: (self.row(hwnd) or {}).get("row_hover"), "Search row hover absent")
            left, top, _, _ = self.desktop.rectangle(hwnd)
            click = (point[0] - left) | ((point[1] - top) << 16)
            if not self.desktop.post(hwnd, 0x0205, 0, click):  # WM_RBUTTONUP to the Search row
                raise OSError("Could not right-click the Search row")
            owner = self.expect(lambda: self.desktop.menu_owner(hwnd), "Search context menu did not open")
            try:
                if self.cycle == 1:
                    self.capture_search()
            finally:
                if not self.desktop.post(owner, 0x0100, 0x1B, 0):  # Escape in the native popup loop
                    raise OSError("Could not dismiss the Search context menu")
            self.expect(lambda: not self.desktop.menu_owner(hwnd), "Search context menu did not dismiss")
        except (OSError, RuntimeError) as error:
            current = self.row(hwnd) or {}
            info = {key: current.get(key) for key in ("query", "result_count", "busy", "row_hover")}
            raise RuntimeError(f"{error}; Search state {info}") from error
        finally:
            self.desktop.post(row["edit"], 0x0100, 0x1B, 1)  # Escape to the owned EDIT

    def toggle(self):
        self.hotkey(1, 0x47)
        self.expect(lambda: not runtime.visible_overlays(self.app), "Overlay hotkey did not hide surfaces")
        self.hotkey(1, 0x47)
        self.expect(lambda: runtime.visible_overlays(self.app).keys() == runtime.STARTUP_TITLES,
                    "Overlay hotkey did not show all surfaces")
        time.sleep(0.25)

    def drag_clock(self):
        hwnd, row = self.surface("Clock")
        x, y, width, _ = row["position"]
        start = (x + width // 2, y + 17)
        end = (start[0] + (38 if self.cycle % 2 else -38), start[1])
        drag(self.desktop, start, end)
        self.expect(lambda: (current := self.row(hwnd)) and current["position"][:2] != [x, y],
                    "Clock did not move")

    def capture_search(self):
        # Crop to the owned windows instead of collecting unrelated screen content.
        boxes = [self.desktop.rectangle(hwnd) for hwnd, (_, title) in self.app.windows(True).items()
                 if title == "GlassDesk Search" or not title]
        if boxes:
            box = (min(r[0] for r in boxes), min(r[1] for r in boxes),
                   max(r[2] for r in boxes), max(r[3] for r in boxes))
            self.desktop.grab(box).save(self.out / "search-context.png")

    def request(self, action, argument=None):
        request, reply = (self.state.with_suffix(ext) for ext in (".workload", ".reply"))
        reply.unlink(missing_ok=True)
        pending = request.with_suffix(".incoming")
        pending.write_text(json.dumps([action, argument]), encoding="utf-8")
        pending.replace(request)
        self.expect(reply.exists, f"No observer response for {action}")
        result = json.loads(reply.read_text(encoding="utf-8"))
        if result.get("error"):
            raise RuntimeError(result["error"])
        return result

    def island_panel(self, panel):
        fixture = self.state.parent / "shelf-fixture.txt"
        self.request(panel, str(fixture))
        try:
            time.sleep(0.35)
            if self.cycle <= len(V3_ACTIONS):
                _, row = self.surface("Island")
                x, y, width, height = row["position"]
                self.desktop.grab((x, y, x + width, y + height)).save(self.out / f"{panel}.png")
        finally:
            self.request("dismiss", panel)

    def stack(self):
        self.request("stack")
        try:
            time.sleep(0.3)
            bounds = self.request("stack-bounds")["bounds"]
            if self.cycle <= len(V3_ACTIONS):
                self.desktop.grab(tuple(bounds)).save(self.out / "stack.png")
        finally:
            self.request("close-stack")

    def settings(self):
        self.request("settings")
        hwnd = self.app.window("GlassDesk Settings", timeout=6)
        if self.cycle <= len(V3_ACTIONS):
            self.desktop.grab(self.desktop.rectangle(hwnd, painted=True)).save(self.out / "settings.png")
        if not self.desktop.post(hwnd, 0x0010, 0, 0):
            raise RuntimeError("Could not close QA Settings")
        self.expect(lambda: hwnd not in self.app.windows(True), "QA Settings did not close")

    def badge(self):
        self.badges.append(self.request("badge"))
        if self.cycle <= len(V3_ACTIONS):
            _, row = self.surface("Dock")
            x, y, width, height = row["position"]
            self.desktop.grab((x, y, x + width, y + height)).save(self.out / "badge.png")

    def __call__(self):
        self.cycle += 1
        panel = V3_ACTIONS[(self.cycle - 1) % len(V3_ACTIONS)]
        v3_action = getattr(self, panel, None)
        for name, action in (
            ("dock_hover", lambda: self.hover("Dock", lambda key: key != "None")),
            ("calendar_hover", lambda: self.hover("Calendar", lambda key: key in ("-1", "1"))),
            ("music_hover", lambda: self.hover("Music", lambda key: key == repr("toggle"))),
            ("music_seek", self.seek),
            ("search", self.search),
            ("overlay_toggle", self.toggle),
            ("widget_drag", self.drag_clock),
            (panel, v3_action or (lambda: self.island_panel(panel))),
        ):
            self.app.require_running()
            failure = None
            try:
                action()
            except (RuntimeError, OSError) as error:
                self.app.require_running()
                failure = str(error)
                self.failures[name] = self.failures.get(name, 0) + 1
            else:
                self.counts[name] = self.counts.get(name, 0) + 1
            self.progress.write(json.dumps({"cycle": self.cycle, "action": name, "error": failure}) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--minutes", type=float, default=30)
    parser.add_argument("--scale-env", default="GLASSDESK_FORCE_SCALE")
    args = parser.parse_args()
    if not 0 < args.minutes < float("inf"):
        parser.error("--minutes must be finite and positive")
    args.worktree = args.worktree.resolve(strict=True)
    args.out.mkdir()
    desktop = Desktop()
    result = {"commit": provenance(args.worktree)}
    with desktop.restore_after(SPOTLIGHT), TemporaryDirectory(prefix="glassdesk-visible-soak-") as scratch:
        desktop.set_scale(100)
        desktop.set_wallpaper(SPOTLIGHT)
        scratch = Path(scratch)
        profile, state, art = (scratch / name for name in ("profile.json", "state.json", "art.bmp"))
        media_events = args.out / "media-events.txt"
        runtime.profile(profile)
        values = json.loads(profile.read_text(encoding="utf-8"))
        (scratch / "shelf-fixture.txt").write_text("GlassDesk QA reference\n", encoding="utf-8")
        values.update(dock=True, builtins=False, dock_stacks=[{
            "id": "qa-soak", "name": "QA stack", "position": 0,
            "members": [r"C:\Windows\System32\notepad.exe", r"C:\Windows\System32\calc.exe"],
        }], shortcuts=[{"name": "WhatsApp", "path": r"shell:AppsFolder\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"}])
        left, top, right, bottom = desktop.work_area()
        values["widget_layout"]["Music"].update(x=(right - left) // 4, y=(bottom - top) // 4)
        profile.write_text(json.dumps(values), encoding="utf-8")
        Image.new("RGB", (64, 64), "#76a7a7").save(art)
        command = [sys.executable, "-B", str(Path(__file__).with_name("geometry.py")),
                   str(args.worktree), str(state), str(profile), "--positions-only",
                   "--media-art", str(art), "--soak-events", str(media_events)]
        pointer, foreground = desktop.pointer(), desktop.foreground()
        try:
            with runtime.launch(desktop, command, args.worktree, environment(args), args.out / "app.txt") as app:
                with (args.out / "samples.jsonl").open("w", encoding="utf-8", buffering=1) as samples, (
                    args.out / "actions.jsonl"
                ).open("w", encoding="utf-8", buffering=1) as actions:
                    workload = Workload(app, state, media_events, actions, args.out)
                    result.update(runtime.soak(app, args.minutes, progress=samples, exercise=workload))
                    result.update(action_counts=workload.counts, action_failures=workload.failures,
                                  badges=workload.badges,
                                  crash=app.process.poll() is not None)
            result.update(clean_exit=app.clean_exit, orphan_windows=app.orphan_windows,
                          returncode=app.process.returncode)
        finally:
            desktop.move_pointer(*pointer)
            desktop.restore_foreground(foreground)
    result["restored"] = desktop.scale() == 100 and desktop.wallpaper() == SPOTLIGHT.resolve()
    result["pass"] = bool(
        args.minutes >= 30 and result["samples"] and result["samples"][-1]["seconds"] >= 1800
        and result["clean_exit"] and result["restored"] and not result["orphan_windows"]
        and not result["crash"] and not result["error"]
        and all(result["action_counts"].get(action) for action in V3_ACTIONS)
        and result["trends"] and not any(row["leak"] for row in result["trends"].values())
    )
    (args.out / "soak.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return int(not result["pass"])


if __name__ == "__main__":
    raise SystemExit(main())
