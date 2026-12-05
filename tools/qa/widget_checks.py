"""Live widget drag, persistence, hover and menu probes."""

import json
from pathlib import Path
import time

from PIL import Image

from . import runtime


def wait_for(lookup, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if value := lookup():
            return value
        time.sleep(0.05)
    return None


def geometry(path, hwnd):
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8")).get(str(hwnd))
    return None


def capture(desktop, position, out, name):
    x, y, width, height = position
    path = out / f"{name}.png"
    desktop.grab((x, y, x + width, y + height)).save(path)
    return f"widgets/{path.name}"


def drag(desktop, start, end):
    desktop.move_pointer(*start)
    time.sleep(0.2)
    desktop.button("left-down")
    try:
        for step in range(1, 5):
            desktop.move_pointer(*(round(a + (b - a) * step / 4) for a, b in zip(start, end)))
            time.sleep(0.08)
    finally:
        desktop.button("left-up")


def right_click(desktop, point):
    desktop.move_pointer(*point)
    time.sleep(0.15)
    desktop.button("right-down")
    desktop.button("right-up")


def menu_labels(items):
    return [item["label"] for item in items]


def menu_path(items, labels):
    for item in items:
        if item["enabled"] and item["label"].casefold().startswith(labels[0].casefold()):
            if len(labels) == 1:
                return [item["index"]]
            if child := menu_path(item.get("children", []), labels[1:]):
                return [item["index"], *child]
    return None


def choose(desktop, trace, items, *labels):
    indexes = menu_path(items, labels)
    if indexes:
        target = trace.with_suffix(".selection")
        temporary = trace.with_suffix(".selection.tmp")
        temporary.write_text(json.dumps(indexes), encoding="utf-8")
        temporary.replace(target)
    if items:
        desktop.key(0x1B)  # Dismiss the native popup so Tk can service the invocation.
    return bool(indexes)


def inspect_menu(trace, source, open_menu):
    previous = len(trace.read_text(encoding="utf-8").splitlines()) if trace.is_file() else 0
    open_menu()

    def latest():
        lines = trace.read_text(encoding="utf-8").splitlines() if trace.is_file() else []
        for line in lines[previous:]:
            menu = json.loads(line)
            if menu["source"] == source:
                return menu["items"]
        return None

    return wait_for(latest, 2) or []


def menus(desktop, app, hwnd, state, state_path, trace, out, widget):
    x, y, width, height = state["position"]
    # The rightmost 20 DIP hit box is inset 16 DIP from the top and right.
    control_center = 26
    offset = round(control_center * state["scale"])
    point = (x + width - offset, y + offset)
    desktop.move_pointer(*point)
    hover_wait = .35
    time.sleep(hover_wait)
    hovered = geometry(state_path, hwnd) or state
    hover_image = capture(desktop, state["position"], out / "widgets", f"{widget}-hover")
    controls = {hit[4]: hit[:4] for hit in hovered["hits"] if hit[-1] and
                isinstance(hit[4], str) and hit[4] in {"widget-hide", "widget-lock"}}
    hide_bounds = controls.get("widget-hide")
    control_x = (width - offset) / state["scale"]
    control_y = offset / state["scale"]
    has_hide = bool(hide_bounds and hide_bounds[0] <= control_x < hide_bounds[2]
                    and hide_bounds[1] <= control_y < hide_bounds[3])
    has_lock = "widget-lock" in controls
    def shown():
        return hwnd in app.windows(True)

    def widget_menu():
        live = wait_for(lambda: geometry(state_path, hwnd))
        if not live:
            return []
        x, y, width, height = live["position"]
        live_point = (x + width // 2, y + min(18, height // 2))
        return inspect_menu(trace, "widget", lambda: right_click(desktop, live_point))

    items = widget_menu()
    labels = menu_labels(items)
    required = ("hide", "lock position", "size", "settings")
    has_items = all(any(label.casefold().startswith(name) for label in labels) for name in required)
    if items:
        if owner := desktop.menu_owner(hwnd):
            desktop.post(owner, 0x0100, 0x1B, 0)
            wait_for(lambda: not desktop.menu_owner(hwnd))
        else:
            desktop.key(0x1B)
    hidden = False
    if has_hide:
        desktop.move_pointer(*point)
        time.sleep(hover_wait)
        desktop.button("left-down")
        desktop.button("left-up")
        hidden = bool(wait_for(lambda: not shown()))

    recovery = next((handle for handle, (_, title) in app.windows().items()
                     if title == "GlassDesk Recovery"), None)
    tray = (inspect_menu(trace, "tray", lambda: desktop.post(recovery, 0x8051, 1, 0x205))
            if recovery else [])
    tray_restored = hidden and choose(desktop, trace, tray, "Hidden widgets", widget) and bool(wait_for(shown))
    if tray and not hidden:
        desktop.key(0x1B)
    return {"hover_controls": {"hide": has_hide, "lock": has_lock}, "hover_image": hover_image,
            "hover_inset_dip": [control_center, control_center], "hover_wait_ms": round(hover_wait * 1000),
            "hover_control_bounds_dip": controls,
            "widget_menu": labels, "menu_complete": has_items, "hide": bool(hidden),
            "tray_menu": menu_labels(tray), "tray_restore": bool(tray_restored),
            "pass": False}


def restore_from_dock(desktop, app, state_path, trace, widget):
    title = f"GlassDesk {widget.title()}"

    def shown():
        return any(caption == title for _, caption in app.windows(True).values())

    dock = app.window("GlassDesk Dock")
    dock_state = wait_for(lambda: geometry(state_path, dock))
    if shown():
        raise RuntimeError(f"{widget} was visible before Dock restore")
    setup = next((hit for hit in dock_state["hits"]
                  if hit[4] == "control:settings" or
                  (isinstance(hit[4], (tuple, list)) and hit[4] and hit[4][0] == "setup")),
                 None) if dock_state else None
    dock_menu = []
    dock_hit_verified = False
    if setup:
        dx, dy = dock_state["position"][:2]
        scale = dock_state["scale"]
        point = (dx + round((setup[0] + setup[2]) * scale / 2),
                 dy + round((setup[1] + setup[3]) * scale / 2))
        desktop.raise_window(dock)
        desktop.move_pointer(*point)
        time.sleep(.15)
        if desktop.root_at(point) == dock:
            dock_hit_verified = True

            def open_dock_menu():
                desktop.button("right-down")
                desktop.button("right-up")

            dock_menu = inspect_menu(trace, "dock", open_dock_menu)
    dock_restored = choose(desktop, trace, dock_menu, "Show widget", widget) and bool(wait_for(shown))
    return {"dock_menu": menu_labels(dock_menu), "dock_hit_verified": dock_hit_verified,
            "dock_restore_path": menu_path(dock_menu, ("Show widget", widget)),
            "dock_restore": bool(dock_restored)}


def probe(desktop, target, command, environment, scratch, out, results):
    """Use an isolated fresh profile for both launches and observe real windows."""
    with Image.open(Path(__file__).with_name("fixtures") / "wallpaper-light.png") as source:
        wallpaper = source.convert("RGB")
    with desktop.plate(wallpaper):
        for widget in runtime.WIDGETS:
            readings = results.setdefault("by_widget", {}).setdefault(widget, {})
            try:
                probe_widget(desktop, target, command, environment, scratch, out, widget, readings)
            except (OSError, RuntimeError, ValueError) as error:
                readings["error"] = str(error)


def probe_widget(desktop, target, command, environment, scratch, out, widget, results):
    profile = scratch / f"{widget}.json"
    state = scratch / f"{widget}.geometry.json"
    trace = scratch / f"{widget}.menu.jsonl"
    title = f"GlassDesk {widget.title()}"
    runtime.profile(profile, only_widget=widget, center=(desktop.box, 1))
    images = out / "widgets"
    images.mkdir(exist_ok=True)
    original_pointer = desktop.pointer()
    try:
        with runtime.launch(desktop, command(profile, state), target, environment,
                            out / "logs" / f"widget-{widget}-drag.txt") as app:
            hwnd = app.window(title)
            before = wait_for(lambda: geometry(state, hwnd))
            if not before:
                raise RuntimeError(f"No {widget} geometry before drag")
            x, y, width, height = before["position"]
            evidence = {"before": before["position"],
                        "before_image": capture(desktop, before["position"], images, f"{widget}-before-drag")}
            start = (x + width // 2, y + min(12, height // 2))
            drag(desktop, start, (start[0] + 117, start[1] + 66))
            time.sleep(0.4)
            after = (geometry(state, hwnd) or before)["position"]
            moved = [after[0] - x, after[1] - y] == [117, 66]
            evidence.update(after=after, drag=moved,
                            after_image=capture(desktop, after, images, f"{widget}-after-drag"),
                            snap_enabled=before["widget_snap"], snap=None)
            results["14"] = evidence
        state.unlink(missing_ok=True)
        with runtime.launch(desktop, [*command(profile, state), "--menu-log", str(trace)], target, environment,
                            out / "logs" / f"widget-{widget}-restart.txt") as app:
            hwnd = app.window(title)
            restart = wait_for(lambda: geometry(state, hwnd))
            if not restart:
                raise RuntimeError(f"No {widget} geometry after restart")
            evidence["restart"] = restart["position"]
            evidence["persisted"] = moved and restart["position"] == after
            evidence["restart_image"] = capture(desktop, restart["position"], images, f"{widget}-after-restart")
            if restart["widget_snap"]:
                x, y = restart["position"][:2]
                left = desktop.work_area()[0]
                handle = (restart["position"][2] // 2, 12)
                drag(desktop, (x + handle[0], y + handle[1]), (left + 8 + handle[0], y + handle[1]))
                time.sleep(0.4)
                snapped = geometry(state, hwnd) or restart
                evidence["snap"] = snapped["position"][0] == left
                evidence["snap_position"] = snapped["position"]
            evidence["pass"] = evidence["persisted"] and (
                evidence["snap"] is True or restart["widget_snap"] is False)
            results["15"] = menus(desktop, app, hwnd, geometry(state, hwnd) or restart, state, trace, out, widget)
        values = json.loads(profile.read_text(encoding="utf-8"))
        values["widget_layout"][widget.title()]["show"] = False
        profile.write_text(json.dumps(values), encoding="utf-8")
        state.unlink(missing_ok=True)
        with runtime.launch(desktop, [*command(profile, state), "--menu-log", str(trace)], target, environment,
                            out / "logs" / f"widget-{widget}-dock.txt") as app:
            controls = results["15"]
            controls.update(restore_from_dock(desktop, app, state, trace, widget))
            controls["pass"] = (all(controls["hover_controls"].values()) and
                                all(controls[key] for key in ("menu_complete", "hide", "tray_restore", "dock_restore")))
    finally:
        if trace.is_file() and "15" in results:
            menus_path = images / f"{widget}-menus.jsonl"
            menus_path.write_bytes(trace.read_bytes())
            results["15"]["menu_trace"] = f"widgets/{menus_path.name}"
        desktop.move_pointer(*original_pointer)
