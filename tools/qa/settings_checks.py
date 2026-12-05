"""Exercise the visible Qt Settings controls in the isolated QA profile."""

import json
import time

from .widget_checks import wait_for


def request(state, suffix, value):
    path = state.with_suffix(suffix)
    temporary = path.with_suffix(suffix + ".tmp")
    temporary.write_text(str(value), encoding="ascii")
    temporary.replace(path)


def activate_settings(desktop, hwnd, point):
    """Wait for activation and only send a fallback click to our window."""
    desktop.raise_window(hwnd)

    def activate():
        if desktop.root_at(point) == hwnd:
            desktop.activate(hwnd, point)
        return desktop.foreground() == hwnd

    if not wait_for(activate):
        raise RuntimeError("Settings did not become the foreground window")


def check(desktop, hwnd, state, profile, out, tag, observe):
    out.mkdir(exist_ok=True)
    left, top, right, bottom = desktop.rectangle(hwnd, painted=True)
    activate_settings(desktop, hwnd, ((left + right) // 2, top + 10))

    def saved(key, value):
        try:
            return json.loads(profile.read_text(encoding="utf-8")).get(key) == value
        except (OSError, ValueError):
            return False

    def control(name, key):
        return ((observe(state, hwnd) or {}).get("clock_controls", {}).get(name) or {}).get(key)

    def require(predicate, message):
        if not wait_for(predicate, 3):
            raise RuntimeError(message)

    def require_foreground():
        if desktop.foreground() != hwnd:
            raise RuntimeError("Settings lost the foreground during the interaction check")

    def key(code):
        require_foreground()
        desktop.key(code)

    def focus(name):
        request(state, ".focus", name)
        require(lambda: control(name, "visual_focus"), f"{name} did not display keyboard focus")

    def capture(label):
        desktop.grab(desktop.rectangle(hwnd, painted=True)).save(out / f"{tag}-{label}.png")

    request(state, ".page", 3)
    require(lambda: control("clock_seconds", "visible"), "Clock Settings page did not load")
    focus("clock_seconds")
    capture("toggle-focus")
    key(0x20)
    require(lambda: saved("clock_seconds", True), "Space did not enable Show seconds")

    x, y, width, height = control("clock_seconds", "bounds")
    pointer = desktop.pointer()
    try:
        desktop.move_pointer(left + x + width // 2, top + y + height // 2)
        require_foreground()
        desktop.button("left-down")
        desktop.button("left-up")
        require(lambda: saved("clock_seconds", False), "Pointer did not disable Show seconds")
    finally:
        desktop.move_pointer(*pointer)

    focus("clock_format")
    key(0x20)
    require(lambda: control("clock_formatPopup", "visible"), "Styled Time format popup did not open")
    time.sleep(.16)
    capture("combo")
    key(0x26)  # 24 is the second option. Move to 12.
    key(0x0D)
    require(lambda: saved("clock_format", "12"), "Time format did not save the selected value")
    return {"pass": True, "dpi": desktop.dpi(hwnd), "qt_scale": observe(state, hwnd)["scale"],
            "keyboard_toggle": True, "pointer_toggle": True, "format_before": "24", "format_after": "12",
            "focus_image": f"settings/{tag}-toggle-focus.png", "popup_image": f"settings/{tag}-combo.png"}
