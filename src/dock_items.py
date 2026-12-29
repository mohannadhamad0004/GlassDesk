"""Dock layout model and extension hooks."""

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from importlib import import_module
import logging
import ntpath
from pathlib import PureWindowsPath
import sys
from urllib.parse import urlsplit
from weakref import ref

import app_catalog
from desktop_common import BUILTINS
import window_tracker


@dataclass
class DockItem:
    id: str
    kind: str
    label: str
    action: tuple
    glyph: str | None = None
    icon_path: str | None = None
    badge: int | None = None
    running: bool = False
    children: list["DockItem"] = field(default_factory=list)


@dataclass(frozen=True)
class _Kind:
    paint: Callable | None
    activate: Callable | None
    context: Callable | None


_decorators = []
_kinds = {}
_drop_hooks = []
_dock = None
PINNED_ONLY = "Pinned only"
SMALLEST_ICON = 24
CLOCK_ROOM = 150  # The clock, the padding and the margins at the ends of the dock
EXTENSIONS = ("dock_stacks", "dock_badges", "dock_power")


@cache
def load_extensions() -> None:
    """Register each dock extension once and keep the dock usable if one fails."""
    for name in EXTENSIONS:
        try:
            import_module(name).register()
        except Exception:
            logging.getLogger(__name__).exception("Dock extension %s failed to load", name)


def register_decorator(fn) -> None:
    """Register a callback that updates badge and running state on visible items."""
    if fn not in _decorators:
        _decorators.append(fn)


def register_kind(kind: str, *, paint=None, activate=None, context=None) -> None:
    """Register a painter, a screen-pixel activation anchor, and extra menu commands.

    Paint receives DIP bounds and a dict with scale, lift, hovered, pressed and dragging.
    Activate receives a screen-pixel (left, top, right, bottom) rectangle.
    Context returns an iterable of (label, command) pairs.
    """
    _kinds[kind] = _Kind(paint, activate, context)


def register_drop_hook(fn) -> None:
    """Register a UI-thread drop handler. The first handler returning True consumes it."""
    if fn not in _drop_hooks:
        _drop_hooks.append(fn)


def items_changed() -> None:
    """Queue a layout and repaint without touching the window from this thread."""
    current = _dock
    if current is not None and (dock := current()) is not None:
        dock.desktop.defer(dock.refresh_items)


def _attach(dock):
    global _dock
    _dock = ref(dock)


def _detach(dock):
    global _dock
    if _dock is not None and _dock() is dock:
        _dock = None


def _kind(item):
    return _kinds.get(item.kind)


def _handle_drop(dock, source, target, zone):
    return any(fn(dock, source, target, zone) for fn in tuple(_drop_hooks))


def _pin(path, label):
    return DockItem(f"pin:{app_catalog.path_key(path)}", "pin", label,
                    ("custom", path), icon_path=path)


def _apps(desktop):
    cfg = desktop.cfg
    pins = [_pin(pin["path"], pin["name"]) for pin in cfg["shortcuts"]]
    pins_by_id = {pin.id: pin for pin in pins}
    stacks = []
    member_ids = set()
    for stack in (cfg.get("dock_stacks", ()) if cfg.get("dock_show_stacks", True) else ()):
        children = []
        for path in stack["members"]:
            member_id = f"pin:{app_catalog.path_key(path)}"
            member = pins_by_id.get(member_id)
            if member is None:
                label = urlsplit(path).netloc if app_catalog.is_web_link(path) else PureWindowsPath(path).stem
                member = _pin(path, label or path)
            else:
                member = _pin(member.icon_path, member.label)
            children.append(member)
            member_ids.add(member_id)
        stacks.append((stack["position"], DockItem(
            f'stack:{stack["id"]}', "stack", stack["name"], ("stack", stack["id"]),
            children=children)))

    items = [pin for pin in pins if pin.id not in member_ids]
    # Positions are zero-based in the pinnable portion of the dock.
    next_position = 0
    for position, stack in sorted(stacks, key=lambda entry: entry[0]):
        index = min(len(items), max(next_position, position))
        items.insert(index, stack)
        next_position = index + 1
    if cfg["builtins"]:
        items[:0] = [DockItem(f"builtin:{action}", "builtin", name, (action, None), glyph)
                     for name, action, glyph in BUILTINS if cfg.get(f"dock_{action}", True)]
    return items


def _cached_apps(desktop):
    cfg = desktop.cfg
    # Clock, window and badge repaints share pins and stack children. Snapshot
    # values because settings editors can also change lists in place.
    key = (tuple((pin["name"], pin["path"]) for pin in cfg["shortcuts"]),
           tuple((stack["id"], stack["name"], stack["position"], tuple(stack["members"]))
                 for stack in cfg.get("dock_stacks", ()) if cfg.get("dock_show_stacks", True)),
           tuple(action for _, action, _ in BUILTINS
                 if cfg["builtins"] and cfg.get(f"dock_{action}", True)))
    if key != getattr(desktop, "_dock_apps_key", None):
        desktop._dock_apps = _apps(desktop)
        desktop._dock_apps_key = key
    return desktop._dock_apps


def windows_for(desktop, source):
    """Windows of a dock source, also when only its app identity matches."""
    app_windows = getattr(desktop, "app_windows", None)
    if not source or app_windows is None:
        return ()
    if windows := app_windows(source):
        return windows
    try:
        from dock_badges import windows_for as identified
    except (ImportError, AttributeError):
        return ()
    return identified(desktop, source)


def _open_id(window):
    return f"open:{(window.app_id or window_tracker.program(window.path)).casefold()}"


def _open_items(desktop, items):
    """One item for each open app that has no icon of its own in the dock.

    An open app inside a stack still gets its own icon, as it would be hidden otherwise.
    """
    builtins = getattr(getattr(desktop, "dock_controller", None), "builtins", {})
    shown = {window.hwnd for item in items if item.kind != "stack"
             for window in windows_for(desktop, _source(item, builtins)) if hasattr(window, "hwnd")}
    names = getattr(desktop, "program_names", {})
    own = window_tracker.key(ntpath.dirname(sys.executable))
    order = desktop.__dict__.setdefault("_dock_open_order", {})
    found = {}
    for window in getattr(desktop, "window_list", ()):
        path = window_tracker.key(window.path)
        host = path.endswith("\\applicationframehost.exe")
        if window.hwnd in shown or ntpath.dirname(path) == own or (host and not window.app_id):
            continue
        item_id = _open_id(window)
        if item_id not in found:
            label = (names.get(window.app_id) or (window.title if host else names.get(window.path))
                     or PureWindowsPath(window.path).stem)
            source = app_catalog.APP_PREFIX + window.app_id
            if not window.app_id or not app_catalog.is_app_id(source):
                source = window.path
            found[item_id] = DockItem(item_id, "open", label, ("custom", source), icon_path=source)
    # Icons keep the order in which the apps were first seen, not the window z-order.
    for item_id in [key for key in order if key not in found]:
        del order[item_id]
    for item_id in found:
        order.setdefault(item_id, None)
    return [found[item_id] for item_id in order]


def open_apps_changed(desktop):
    """Whether the dock needs a new layout, because an app opened or closed."""
    if desktop.cfg.get("dock_apps", PINNED_ONLY) == PINNED_ONLY:
        return False
    items = tuple(item.id for item in _open_items(desktop, _cached_apps(desktop)))
    if items == getattr(desktop, "_dock_open_ids", ()):
        return False
    desktop._dock_open_ids = items
    return True


def _fit(desktop, count, span):
    """The largest icon and gap that show this many items along the edge."""
    controller = getattr(desktop, "dock_controller", None)
    base = getattr(controller, "base_metric", None)
    icon = base("dock_icon") if base else desktop.cfg.get("dock_icon", 30)
    gap = base("dock_spacing") if base else desktop.cfg.get("dock_spacing", 12)
    room = span - CLOCK_ROOM
    for size in range(icon, min(icon, SMALLEST_ICON) - 1, -1):
        spacing = max(4, round(gap * size / icon))
        if (size + spacing) * count <= room:
            break
    return dict(dock_icon=size, dock_spacing=spacing), int(room // (size + spacing))


def _layout_items(desktop):
    items = _cached_apps(desktop).copy()
    left, top, right, bottom = desktop.area
    cfg = desktop.cfg
    horizontal = cfg["dock_position"] in ("top", "bottom")
    span = (right - left if horizontal else bottom - top) / desktop.scale
    search = bool(getattr(desktop, "search_panel", None)) and cfg.get("dock_search", True)
    power = cfg.get("dock_power", False)
    controls = int(cfg.get("dock_clock", True)) + int(search) + int(power)
    pitch = max(50, cfg.get("dock_icon", 30) + cfg.get("dock_spacing", 12))
    slots = max(controls + 2, min(13, int((span - 40) // pitch)))
    mode = cfg.get("dock_apps", PINNED_ONLY)
    desktop.dock_fit = None
    if mode != PINNED_ONLY:
        items += _open_items(desktop, items)
        wanted = len(items)
        if mode == "Fixed number":
            limit = cfg.get("dock_count", 12)
            wanted = limit + 1 if len(items) > limit else len(items)
        fit, room = _fit(desktop, wanted + controls, span)
        desktop.dock_fit = fit
        slots = max(controls + 2, min(room, wanted + controls))
    if len(items) + controls > slots:
        capacity = slots - controls - 1
        pages = (len(items) + capacity - 1) // capacity
        page = desktop.dock_page % pages
        items = items[page * capacity:(page + 1) * capacity]
        items.append(DockItem("page:next", "page", "Next page", ("dock_page", page + 1),
                              f"{page + 1}/{pages}"))
    if power:
        items.append(DockItem("control:power", "power", "Power", ("power", None), "\ue7e8"))
    if search:
        items.append(DockItem("control:search", "control", "Search", ("search", None), "\ue721"))
    if cfg.get("dock_clock", True):
        items.append(DockItem("control:settings", "control", "Settings", ("setup", None), "\ue713"))
    return items


def _source(item, builtins):
    return builtins.get(item.action[0]) if item.kind == "builtin" else item.icon_path


def build_items(desktop) -> list[DockItem]:
    items = _layout_items(desktop)
    builtins = getattr(getattr(desktop, "dock_controller", None), "builtins", {})
    app_windows = getattr(desktop, "app_windows", None)
    for item in items:
        for entry in (item, *item.children):
            source = _source(entry, builtins)
            entry.running = entry.kind == "open" or bool(source and app_windows and app_windows(source))
            entry.badge = None
    for decorate in tuple(_decorators):
        decorate(items, desktop)
    return items
