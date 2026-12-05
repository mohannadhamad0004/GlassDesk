"""Control schema and descriptions for the Settings pages."""

from pathlib import Path
import re
import sys

import app_catalog
import v08_settings
import v09_settings
import v09_taskbar
import window_tracker


# The overlay currently declares its geometry defaults in its Tk/Win32 module.
WIDGET_SIZES = {
    "Clock": (218, 112), "Date": (212, 104), "Calendar": (268, 218),
    "Battery": (204, 106), "Performance": (228, 152), "Network": (204, 106),
    "Music": (278, 146),
}
WIDGET_LIMITS = {"width": (156, 480), "height": (100, 420)}
APPEARANCE_KEYS = (
    "appearance", "material", "intensity", "opacity", "radius", "theme", "tint",
    "dock_thickness", "dock_icon", "dock_spacing", "dock_transparency", "role_tint",
    "match_wallpaper", "match_wallpaper_overrides",
)

DESCRIPTIONS = {
    "clear": "Let the desktop show through.",
    "frosted": "Soften the backdrop with a cool tint.",
    "minimal": "Use a clean finish with motion off.",
    "vibrant": "Give the glass a richer violet tint.",
    "wallpaper": "Use colors inspired by your wallpaper.",
    "wallpaperLegacy": "Requires a GlassDesk v3 settings profile.",
    "transparency": "Let more of the wallpaper show through the glass.",
    "roundness": "Adjust how rounded the glass corners are.",
    "size": "Adjust the thickness of the dock.",
    "material": "Choose the material behind the overlays.",
    "opacity": "Control how much of the desktop shows through the tint.",
    "intensity": "Adjust the strength of the glass tint.",
    "radius": "Set the corner radius of the glass.",
    "appearance": "Follow Windows or choose light or dark colors.",
    "theme": "Choose a preset tint and accent.",
    "tint": "Use your own tint color in place of the palette tint.",
    "animation_speed": "Adjust how quickly animations play.",
    "stackOrder": "Move the stack along the dock or edit its members.",
    "stackMemberOrder": "Move within the fan or return this pin to the dock.",
    "dock_thickness": "Set the depth of the dock from its screen edge.",
    "dock_icon": "Set the size of icons in the dock.",
    "dock_spacing": "Set the gap between dock icons.",
    "dock": "Show the dock with your apps and shortcuts.",
    "dock_position": "Choose the screen edge where the dock appears.",
    "dock_autohide": "Hide the dock until you point at its screen edge.",
    "magnification": "Enlarge the dock icon under the pointer.",
    "builtins": "Include built-in shortcuts alongside your pins.",
    "notch": "Show the Dynamic Island on your desktop.",
    "island_style": "Float away from the edge or attach to the top.",
    "island_edge": "Choose the screen edge where the island appears.",
    "island_align": "Place the island at the start, middle, or end of its edge.",
    "topmost": "Keep the dock and island above other windows.",
    "media_enabled": "Use Windows playback information and media controls.",
    "managePins": "Add, reorder, or remove dock shortcuts.",
    "reviewPins": "Find duplicate shortcuts to the same app.",
    "widget": "Show enabled widgets on your desktop.",
    "widgets_locked": "Prevent accidental widget moves and resizes.",
    "resetWidgetPositions": "Restore default widget positions and sizes.",
    "widgetVisibilitySize": "Show this widget or adjust how much space it uses.",
    "widgetWidth": "Set how wide the widget is.",
    "widgetHeight": "Set how tall the widget is.",
    "clock_face": "Show a digital or analog clock.",
    "clock_format": "Display time in a 12-hour or 24-hour format.",
    "clock_seconds": "Include seconds in the displayed time.",
    "date_format": "Choose how the date is written.",
    "clock_mode": "Choose a compact or expanded clock.",
    "clock_side": "Choose which side of the desktop holds the clock.",
    "clock_topmost": "Keep the clock above other windows.",
    "week_sunday": "Start the calendar week on Sunday.",
    "startupShortcut": "Launch GlassDesk automatically at Windows sign-in.",
    "on_demand": "Keep overlays hidden until you summon them.",
    "startup_animation": "Animate overlays when GlassDesk opens.",
    "overlay_hotkey": "Choose the shortcut that shows or hides overlays.",
    "win_tap": "Tap the Windows key to toggle overlays.",
    "dismiss_on_launch": "Hide on-demand overlays after launching an app.",
    "monitor": "Choose the display that hosts the overlays.",
    "suppress_fullscreen": "Hide overlays over full-screen apps.",
    "resetAppearance": "Restore default glass, colors, and dock dimensions.",
    "resetAll": "Restore all defaults and clear dock pins.",
    "toggleOverlays": "Toggle the visibility of the running overlays.",
    "exitOverlays": "Close the dock, island, and desktop widgets.",
    "taskbar_mode": "Choose how the Windows taskbar behaves with GlassDesk.",
    "restoreTaskbar": "Return the Windows taskbar to its default behavior.",
    "search_hotkey": "Choose a keyboard shortcut for GlassDesk search.",
    "search_recent": "Show recently opened items in search results.",
    "search_web": "Offer a link to search the web in your browser.",
    "pinOrder": "Move or remove this dock shortcut.",
    "reviewPin": "Select this duplicate shortcut for removal.",
}

OPTION_LABELS = {
    "top": "Top", "bottom": "Bottom", "left": "Left", "right": "Right",
    "start": "Start", "center": "Center", "end": "End",
    "pill": "Floating pill", "notch": "Notch",
    "digital": "Digital", "analog": "Analog",
    "12": "12-hour", "24": "24-hour",
    "full": "Full date", "short": "Short date", "iso": "ISO (2026-12-04)",
    "compact": "Compact", "expanded": "Expanded",
    "Ctrl+Alt+G": "Ctrl + Alt + G",
    "Ctrl+Alt+Space": "Ctrl + Alt + Space",
    "Ctrl+Shift+F12": "Ctrl + Shift + F12",
    "Ctrl+Alt+F": "Ctrl + Alt + F",
    "Ctrl+Alt+K": "Ctrl + Alt + K",
    "Ctrl+Shift+Space": "Ctrl + Shift + Space",
    "Disabled": "Disabled",
    "Cursor": "Follow cursor", "Primary": "Primary display",
    v09_taskbar.DEFAULT: "Windows default",
    v09_taskbar.AUTOHIDE: "Auto-hide taskbar",
    v09_taskbar.ONLY: "GlassDesk only",
    "Acrylic": "Acrylic", "Blur": "Blur", "Solid": "Solid",
    "System": "System", "Dark": "Dark", "Light": "Light",
    "Midnight": "Midnight", "Ocean": "Ocean", "Violet": "Violet",
}


def option_label(key, value):
    if key == "monitor" and value not in OPTION_LABELS:
        match = re.fullmatch(r"\\\\\.\\DISPLAY([1-9][0-9]*)", value)
        return f"Display {match[1]}" if match else f"Display ({value})"
    return OPTION_LABELS.get(value, value)


def toggle(key, label):
    return {"key": key, "label": label, "kind": "toggle"}


def choice(key, label, options, *, segmented=False):
    return {"key": key, "label": label, "kind": "segmented" if segmented else "choice",
            "options": list(options)}


def size(key, label, minimum, maximum):
    return {"key": key, "label": label, "kind": "size", "minimum": minimum, "maximum": maximum}


GROUPS = {
    "dockDimensions": (
        size("dock_thickness", "Dock thickness", 44, 86),
        size("dock_icon", "Icon size", 20, 48),
        size("dock_spacing", "Icon spacing", 4, 26),
    ),
    "dock": (
        toggle("dock", "Show dock"),
        choice("dock_position", "Dock edge", v08_settings.EDGES),
        toggle("dock_autohide", "Auto-hide dock"),
        toggle("magnification", "Magnify icons on hover"),
        toggle("builtins", "Show Browser, Files, and Terminal"),
    ),
    "island": (
        toggle("notch", "Show Dynamic Island"),
        choice("island_style", "Island style", ("pill", "notch"), segmented=True),
        choice("island_edge", "Island edge", v08_settings.EDGES),
        choice("island_align", "Island alignment", ("start", "center", "end")),
        toggle("topmost", "Keep dock and island above other windows"),
        toggle("media_enabled", "Show Windows media in the island and widgets"),
    ),
    "workspace": (
        toggle("widget", "Show widgets"),
        toggle("widgets_locked", "Lock widget positions and sizes"),
    ),
    "clock": (
        choice("clock_face", "Clock face", ("digital", "analog")),
        choice("clock_format", "Time format", ("12", "24")),
        toggle("clock_seconds", "Show seconds"),
        choice("date_format", "Date format", ("full", "short", "iso")),
        choice("clock_mode", "Clock layout", ("compact", "expanded")),
        choice("clock_side", "Side", ("left", "right")),
        toggle("clock_topmost", "Keep clock above other windows"),
        toggle("week_sunday", "Start the calendar week on Sunday"),
    ),
    "startup": (
        toggle("on_demand", "Start with overlays hidden"),
        toggle("startup_animation", "Animate overlays at startup"),
    ),
    "shortcuts": (
        choice("overlay_hotkey", "Summon shortcut", v08_settings.HOTKEYS),
        toggle("win_tap", "Use the Windows key to show or hide overlays"),
        toggle("dismiss_on_launch", "Dismiss after launching an app in on-demand mode"),
    ),
    "display": (
        choice("monitor", "Display", ()),
        toggle("suppress_fullscreen", "Hide overlays over fullscreen apps"),
    ),
    "taskbar": (
        choice("taskbar_mode", "Windows taskbar", v09_taskbar.MODES),
    ),
    "search": (
        choice("search_hotkey", "Search shortcut", v09_settings.SEARCH_HOTKEYS),
        toggle("search_recent", "Include recent items"),
        toggle("search_web", "Offer web search"),
    ),
}


def widget_entry(values, name):
    width, height = WIDGET_SIZES[name]
    return {"w": width, "h": height, "show": name == "Clock",
            **values["widget_layout"].get(name, {})}


def file_pin(path):
    path = Path(path)
    if path.suffix.casefold() not in (".exe", ".lnk", ".url") or not path.is_file():
        raise ValueError("Choose an existing .exe, .lnk, or .url file.")
    return {"name": path.stem, "path": str(path.resolve())}


def similar_pins(pins, include_builtins):
    builtins = []
    if include_builtins and sys.platform == "win32":
        from v08_shell import builtin_path

        for action in ("browser", "files", "terminal"):
            path = builtin_path(action)
            if path:
                builtins.append((window_tracker.key(path), {"name": action.title(), "path": ""}))

    paths = [pin["path"] for pin in pins]
    resolved = window_tracker.resolve_shortcuts(paths)
    groups = {}
    for key, entry in builtins:
        groups.setdefault(key, []).append(entry)
    for pin in pins:
        path = pin["path"]
        target = resolved.get(path, path)
        key = target if app_catalog.is_web_link(target) else window_tracker.key(target)
        groups.setdefault(key, []).append(pin)
    return [group for group in groups.values() if len(group) > 1]
