"""Dock layout model and extension hooks."""

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from importlib import import_module
import logging
from pathlib import PureWindowsPath
from urllib.parse import urlsplit
from weakref import ref

import app_catalog
from desktop_common import BUILTINS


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
            entry.running = bool(source and app_windows and app_windows(source))
            entry.badge = None
    for decorate in tuple(_decorators):
        decorate(items, desktop)
    return items
