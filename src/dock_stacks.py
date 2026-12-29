"""Dock stack edits and the native fan-out extension."""

from dataclasses import dataclass
from math import ceil, cos, hypot, pi, sin, sqrt
from time import monotonic
from types import SimpleNamespace
from uuid import uuid4

import app_catalog
import dock_items


IDLE_TILE_LIMIT = 4


def layout(values):
    return dock_items._apps(SimpleNamespace(cfg={**values, "builtins": False}))


def _stack(values, stack_id):
    for stack in values["dock_stacks"]:
        if stack["id"] == stack_id:
            return stack
    raise ValueError("That stack no longer exists.")


def _name(name):
    if not name.strip():
        raise ValueError("Enter a stack name.")
    return name.strip()


def pin_id(path):
    return f"pin:{app_catalog.path_key(path)}"


def _order(values, ids):
    positions = {item_id: index for index, item_id in enumerate(ids)}
    for stack in values["dock_stacks"]:
        stack["position"] = positions[f'stack:{stack["id"]}']
    pins = values["shortcuts"]
    ungrouped = sorted((pin for pin in pins if pin_id(pin["path"]) in positions),
                       key=lambda pin: positions[pin_id(pin["path"])])
    ordered = iter(ungrouped)
    values["shortcuts"] = [next(ordered) if pin_id(pin["path"]) in positions else pin for pin in pins]


def create(values, name, paths, *, anchor=None):
    items = layout(values)
    name = _name(name)
    pins = {item.id: item.icon_path for item in items if item.kind == "pin"}
    selected = list(dict.fromkeys(map(pin_id, paths)))
    if not all(key in pins for key in selected):
        raise ValueError("Select pins that are outside a stack.")
    stack_id = uuid4().hex
    key = f"stack:{stack_id}"
    ids = [item.id for item in items]
    anchor = anchor or (selected[0] if selected else None)
    position = ids.index(anchor) if anchor in ids else len(ids)
    ids.insert(position, key)
    ids = [item_id for item_id in ids if item_id not in selected]
    values["dock_stacks"].append(dict(id=stack_id, name=name,
                                      members=[pins[item_id] for item_id in selected], position=0))
    _order(values, ids)
    return stack_id


def rename(values, stack_id, name):
    _stack(values, stack_id)["name"] = _name(name)


def _restore_pins(values, children):
    # Older profiles can contain stack paths without matching shortcut entries.
    existing = {pin_id(pin["path"]) for pin in values["shortcuts"]}
    for child in children:
        if child.id not in existing:
            values["shortcuts"].append({"name": child.label, "path": child.icon_path})
            existing.add(child.id)


def delete(values, stack_id):
    stack = _stack(values, stack_id)
    items = layout(values)
    values["dock_stacks"].remove(stack)
    visible = {item.id for item in layout(values)}
    other_members = {pin_id(path) for entry in values["dock_stacks"] for path in entry["members"]}
    ids = []
    for item in items:
        if item.id == f"stack:{stack_id}":
            children = [child for child in item.children if child.id not in other_members]
            _restore_pins(values, children)
            ids.extend(child.id for child in children)
        elif item.id in visible:
            ids.append(item.id)
    _order(values, ids)


def add_member(values, stack_id, path):
    stack = _stack(values, stack_id)
    items = layout(values)
    key = pin_id(path)
    pin = next((item for item in items if item.kind == "pin" and item.id == key), None)
    if pin is None:
        raise ValueError("Select a pin that is outside a stack.")
    stack["members"].append(pin.icon_path)
    _order(values, [item.id for item in items if item.id != key])


def remove_member(values, stack_id, path):
    stack = _stack(values, stack_id)
    items = layout(values)
    key, member_id = f"stack:{stack_id}", pin_id(path)
    item = next(item for item in items if item.id == key)
    children = [child for child in item.children if child.id == member_id]
    if not children:
        return
    stack["members"] = [member for member in stack["members"] if pin_id(member) != member_id]
    if any(pin_id(member) == member_id for entry in values["dock_stacks"] for member in entry["members"]):
        return
    _restore_pins(values, children)
    ids = [entry.id for entry in items]
    ids.insert(ids.index(key) + 1, member_id)
    _order(values, ids)


def forget_pins(values, paths):
    removed = set(map(pin_id, paths))
    items = layout(values)
    values["shortcuts"] = [pin for pin in values["shortcuts"] if pin_id(pin["path"]) not in removed]
    for stack in values["dock_stacks"]:
        stack["members"] = [path for path in stack["members"] if pin_id(path) not in removed]
    _order(values, [item.id for item in items if item.id not in removed])


def move_member(values, stack_id, path, delta):
    members = _stack(values, stack_id)["members"]
    keys = list(map(pin_id, members))
    key = pin_id(path)
    if key in keys:
        index = keys.index(key)
        end = index + delta
        if 0 <= end < len(members):
            members.insert(end, members.pop(index))


def move_item(values, item_id, delta):
    ids = [item.id for item in layout(values)]
    if item_id in ids:
        index = ids.index(item_id)
        end = index + delta
        if 0 <= end < len(ids):
            ids.insert(end, ids.pop(index))
            _order(values, ids)


def _move_relative(values, item_id, target_id, zone):
    ids = [item.id for item in layout(values)]
    if item_id not in ids or target_id == item_id or (target_id is not None and target_id not in ids):
        return
    ids.remove(item_id)
    index = (0 if zone == "before" else len(ids)) if target_id is None else ids.index(target_id) + (zone != "before")
    ids.insert(index, item_id)
    _order(values, ids)


def _edit_dock(dock, operation, *args, **kwargs):
    from settings_qt.store import SettingsStore

    desktop = dock.desktop

    def edit(values):
        operation(values, *args, **kwargs)
        return values

    try:
        store = SettingsStore(desktop.path)
        store.update(edit)
    except (OSError, ValueError) as exc:
        desktop.status = str(exc)
        return
    desktop.apply_settings(store.values)
    dock_items.items_changed()


def handle_drop(dock, source, target, zone):
    if "dock_stacks" not in dock.desktop.cfg or source.kind not in ("pin", "stack"):
        return False
    if target is not None and target.id == source.id:
        return True
    if target is not None and target.kind not in ("pin", "stack"):
        return False
    if zone == "onto" and target is not None and source.kind == "pin":
        if target.kind == "pin":
            _edit_dock(dock, create, "New stack", [target.icon_path, source.icon_path], anchor=target.id)
        else:
            _edit_dock(dock, add_member, target.action[1], source.icon_path)
    else:
        _edit_dock(dock, _move_relative, source.id, target.id if target else None, zone)
    return True


def _request_icon(dock, path, pixels):
    target = ("custom", path)
    dock.icon_keys.add(target)
    return dock.request_icon(target, pixels)


def _prepare_icons(items, desktop):
    dock = getattr(desktop, "dock_controller", None)
    if dock is None:
        return
    for item in items:
        if item.kind == "stack":
            item.stack_icon = lambda path, px: _request_icon(dock, path, px)


def _paint_icon(canvas, member, x, y, size, ink, handle=None):
    if handle:
        canvas.icon(x, y, size, handle)
    else:
        glyph = "\ue8b7" if member is None else "\ue774" if app_catalog.is_web_link(member.icon_path) else "\ue7c3"
        canvas.icon(glyph, x, y, size, ink)


def stack_cell(size, scale):
    """Physical pixel width of one icon in a two-column stack."""
    return max(1, round(size * (1 - .08) / 2 * scale))


def folder_cell(size, scale):
    """Physical pixel width of one icon in a glass folder tile."""
    return max(1, round(size * .37 * scale))


def paint_folder(canvas, item, center, size, ink):
    """A small glass tile holding up to four evenly spaced icons."""
    left, top = canvas.px(center[0] - size / 2), canvas.px(center[1] - size / 2)
    extent = canvas.px(size)
    unit = canvas.scale
    canvas.plate(left / unit, top / unit, extent / unit, extent / unit,
                 "#" + bytes(ink[:3]).hex(), size * .29, 44)
    if not item.children:
        glyph = size * .5
        _paint_icon(canvas, None, center[0] - glyph / 2, center[1] - glyph / 2, glyph, ink)
        return
    cell = folder_cell(size, unit)
    gap = max(1, round((extent - 2 * cell) / 3.2))
    inset = (extent - 2 * cell - gap) // 2
    icon = getattr(item, "stack_icon", None)
    for index, member in enumerate(item.children[:4]):
        x = left + inset + (index % 2) * (cell + gap)
        y = top + inset + (index // 2) * (cell + gap)
        handle = icon(member.icon_path, cell) if icon else None
        _paint_icon(canvas, member, x / unit, y / unit, cell / unit, ink, handle)


def paint_stack(canvas, item, bounds, state):
    from v08_dock import ICON
    import theme

    x, y, w, h = bounds
    scale = state["scale"]
    if "folder" in state:
        center = x + w / 2, y + h / 2 + state["lift"]
        paint_folder(canvas, item, center, min(state["folder"], h) * scale, state["ink"])
        return
    size = min(w, h, ICON) * scale
    x, y = x + (w - size) / 2, y + (h - size) / 2 + state["lift"]
    left_px, top_px = canvas.px(x), canvas.px(y)
    ink = theme.color("icon")
    if not item.children:
        _paint_icon(canvas, None, left_px / canvas.scale, top_px / canvas.scale, size, ink)
        return

    cell_px = stack_cell(size, canvas.scale)
    # Put any rounding remainder in the gap so both cells reach the box edges.
    stride_px = canvas.px(size) - cell_px
    cell = cell_px / canvas.scale
    icon = getattr(item, "stack_icon", None)
    for index, member in enumerate(item.children[:4]):
        left = (left_px + (index % 2) * stride_px) / canvas.scale
        top = (top_px + (index // 2) * stride_px) / canvas.scale
        handle = icon(member.icon_path, cell_px) if icon else None
        _paint_icon(canvas, member, left, top, cell, ink, handle)


TILE_WIDTH, TILE_HEIGHT, TILE_GAP = 102, 76, 6
ICON_SIZE, TILE_INSET = 40, 6
MAX_TILES = 7
FAN_DURATION_MS = 150
FRAME_MS = 16


def fan_geometry(area, anchor, dock_rect, edge, scale, count, layout="arc", icon_size=ICON_SIZE):
    """Pack tiles along the dock, then project their depth into the monitor."""
    left, top, right, bottom = area
    dx, dy, dw, dh = dock_rect
    horizontal = edge in ("top", "bottom")
    positive = edge in ("top", "left")
    gap = round(TILE_GAP * scale)
    axis_min, axis_max = (left, right) if horizontal else (top, bottom)
    near = {"top": dy + dh + gap, "bottom": dy - gap,
            "left": dx + dw + gap, "right": dx - gap}[edge]
    far = {"top": bottom, "bottom": top, "left": right, "right": left}[edge]
    depth = max(1, far - near if positive else near - far)
    tile_width = icon_size + 26 if layout == "arc" else TILE_WIDTH
    tile_height = icon_size + 24 if layout == "arc" else TILE_HEIGHT
    width = min(round(tile_width * scale), right - left, right - left if horizontal else depth)
    height = min(round(tile_height * scale), bottom - top, depth if horizontal else bottom - top)
    along, across = (width, height) if horizontal else (height, width)
    columns = max(1, (axis_max - axis_min + gap) // (along + gap))
    rows = max(1, (depth + gap) // (across + gap))
    visible = min(max(1, count), MAX_TILES)
    cx, cy = (anchor[0] + anchor[2]) / 2, (anchor[1] + anchor[3]) / 2
    origin = round(cx - width / 2), round(cy - height / 2)
    if layout == "arc":
        # A chord longer than the tile diagonal keeps adjacent hit targets disjoint.
        max_radius = min((axis_max - axis_min - along) / 2, depth - across)
        while visible > 1:
            radius = (hypot(width, height) + gap) / (2 * sin(pi / (2 * (visible - 1))))
            if radius <= max_radius:
                break
            visible -= 1
        if visible == 1:
            radius = min(across / 2, max(0, depth - across))
        extent = radius if visible > 1 else 0
        center = max(axis_min + along / 2 + extent,
                     min(axis_max - along / 2 - extent, cx if horizontal else cy))
        ends = []
        for index in range(visible):
            angle = pi / 2 if visible == 1 else pi * index / (visible - 1)
            u = round(center - radius * cos(angle) - along / 2)
            offset = radius * sin(angle)
            v = round(near + offset if positive else near - across - offset)
            ends.append((u, v) if horizontal else (v, u))
        return origin, ends, (width / scale, height / scale)
    if layout == "grid":
        columns = min(columns, ceil(sqrt(visible)))
        visible = min(visible, columns * rows)
    else:
        visible = min(visible, columns)
        columns = visible
    span = columns * along + (columns - 1) * gap
    start = max(axis_min, min(axis_max - span, (cx if horizontal else cy) - span / 2))
    radius = min(max(0, depth - across), (span - along) / 2)
    ends = []
    for i in range(visible):
        row, col = divmod(i, columns)
        t = 2 * col / max(1, columns - 1) - 1
        offset = row * (across + gap) if layout == "grid" else radius * abs(t)
        u = round(start + col * (along + gap))
        v = round(near + offset if positive else near - across - offset)
        ends.append((u, v) if horizontal else (v, u))
    return (round(cx - width / 2), round(cy - height / 2)), ends, (width / scale, height / scale)


def paint_tile(desktop, canvas, member, label, icon=None, glyph="\ue76c", *, surface=None, icon_size=ICON_SIZE):
    from v08_dock import content_ink, paint_text

    ink = content_ink(desktop, "icon")
    size = min(icon_size, canvas.width, max(1, canvas.height - 24))
    x = round((canvas.width - size) * canvas.scale / 2) / canvas.scale
    y = TILE_INSET
    if member is None:
        canvas.icon(glyph, x, y, size, ink)
    else:
        _paint_icon(canvas, member, x, y, size, ink, icon)
    label_y = y + size + 2
    bounds = (3, label_y, max(1, canvas.width - 6), max(1, canvas.height - label_y - 3))
    paint_text(canvas, bounds, label, "caption", content_ink(desktop, "text_primary"), center=True)


@dataclass(frozen=True)
class FanMotion:
    start: float
    end: float
    started: float
    duration: float

    def sample(self, now):
        from v08_dock import ease

        if not self.duration or now >= self.started + self.duration:
            return self.end, True
        progress = ease(max(0, (now - self.started) / self.duration))
        return self.start + (self.end - self.start) * progress, False


def outside_click(position, rectangles):
    x, y = position
    return all(not (left <= x < right and top <= y < bottom) for left, top, right, bottom in rectangles)


class StackFan:
    def __init__(self, dock, item, anchor):
        import v08_native as native

        self.dock, self.desktop = dock, dock.desktop
        self.item, self.anchor = item, anchor
        d = self.desktop
        self.edge, self.area, self.scale = d.cfg["dock_position"], d.area, dock.surface.scale
        self.dock_rect = dock.surface.position
        self.settings = d.cfg
        self.icon_size = getattr(dock, "icon_size", ICON_SIZE)
        self.timer = None
        self.motion = None
        self.progress = 0
        self.tiles = []
        self.buttons = native.bind(native.user, "GetAsyncKeyState", native.C.c_short, native.I)
        self.down = self._buttons_down()
        self.escaped = bool(self.buttons(0x1B) & 0x8000)

    def _buttons_down(self):
        return {key for key in (1, 2, 4) if self.buttons(key) & 0x8000}

    def show_page(self, page=0):
        self._clear_tiles()
        count = len(self.item.children)
        origin, ends, size = fan_geometry(self.area, self.anchor, self.dock_rect, self.edge, self.scale,
                                          max(1, count), self.settings.get("stack_layout", "arc"), self.icon_size)
        capacity = len(ends)
        # On a very small work area, allow a member plus the navigation tile.
        if count > capacity and capacity == 1:
            origin, ends, size = self._small_area(origin, ends, size)
            capacity = len(ends)
        page_size = capacity - 1 if count > capacity else capacity
        pages = max(1, ceil(count / page_size))
        page %= pages
        children = self.item.children[page * page_size:(page + 1) * page_size]
        entries = [(child, child.label, lambda child=child: self.launch(child), None) for child in children]
        if pages > 1:
            entries.append((None, f"Next page ({page + 1}/{pages})", lambda: self.show_page(page + 1), "\ue76c"))
        if not entries:
            entries.append((None, "Empty stack", None, "\ue8b7"))
        if len(entries) != len(ends):
            origin, ends, size = fan_geometry(self.area, self.anchor, self.dock_rect, self.edge, self.scale,
                                              len(entries), self.settings.get("stack_layout", "arc"), self.icon_size)
        self.origin, self.ends, self.size = origin, ends, size
        try:
            for (member, label, action, glyph), end in zip(entries, self.ends):
                self._add_tile(member, label, action, glyph, end)
            self.animate_to(1)
        except Exception:
            self.dispose()
            raise

    def _small_area(self, origin, ends, size):
        left, _, right, _ = self.area
        x, y = ends[0]
        width = min(round(size[0] * self.scale), (right - left) // 2)
        first = max(left, min(right - 2 * width, x))
        return origin, [(first, y), (first + width, y)], (width / self.scale, size[1])

    def _add_tile(self, member, label, action, glyph, end):
        import v08_native as native
        from v08_dock import CONTROL_RADIUS

        d = self.desktop

        def render(surface, canvas):
            paint_tile(d, canvas, member, label, surface.member_icon, glyph, surface=surface, icon_size=self.icon_size)
            if action is not None and (self.motion is None or self.motion.end):
                canvas.hit(0, 0, canvas.width, canvas.height, action, key=label)

        def event(name, surface, _x, _y):
            surface.animation_speed = d.cfg["animation_speed"]
            if action is not None:
                surface.set_hover(surface.hover is not None)
                if name in ("down", "up", "cancel"):
                    surface.set_press(name == "down")
            if name == "up" and not self.motion.end:
                return True

        title = f"GlassDesk Stack · {label}"
        pool = getattr(self.dock, "idle_stack_tiles", ())
        for index, surface in enumerate(pool):
            if surface.title == title:
                pool.pop(index)
                surface.render, surface.event = render, event
                break
        else:
            surface = native.Surface(title, render, event, role="dock")
            d.surfaces.append(surface)
        self.tiles.append((surface, member))
        surface.ui_actions = d.native_actions
        surface.adapt_tint = True
        surface.fixed_radius = CONTROL_RADIUS
        tint, opacity, _, solid, reason, rim, mode = self.dock.surface.appearance
        surface.style(tint, opacity, CONTROL_RADIUS, solid, reason, rim, mode)
        surface.member_icon = (
            _request_icon(self.dock, member.icon_path, round(self.icon_size * self.scale))
            if member is not None else None
        )
        # Render while hidden so the first placement can reveal the prepared frame.
        width, height = (round(value * self.scale) for value in self.size)
        surface.update_tint((*self._tile_position(end, self.progress), width, height))
        surface.prepare(*self.size, self.scale)

    def animate_to(self, end):
        if self.timer is not None:
            self.dock.root.after_cancel(self.timer)
            self.timer = None
        speed = self.desktop.cfg["animation_speed"]
        duration = round(FAN_DURATION_MS * 100 / speed) / 1000 if speed else 0
        self.motion = FanMotion(self.progress, end, monotonic(), duration if self.progress != end else 0)
        # Submit the first frame in the same UI turn that starts the motion.
        self.tick(self.motion.started)

    def close(self):
        if self.motion.end:
            self.animate_to(0)

    def launch(self, member):
        self.close()
        self.dock.activate(member.action, member.icon_path)

    def _tile_position(self, end, progress):
        x, y = end
        ox, oy = self.origin
        return round(ox + (x - ox) * progress), round(oy + (y - oy) * progress)

    def tick(self, now=None):
        import v08_native as native

        self.timer = None
        d = self.desktop
        if (not d.running or not d.summoned or not d.cfg["dock"]
                or (d.cfg.get("dock_autohide") and d.island_controller.fullscreen)
                or self.area != d.area or self.scale != self.dock.surface.scale
                or self.dock.surface.position != self.dock_rect):
            self.dispose(recycle=d.running)
            return
        if self.settings is not d.cfg:
            previous, self.settings = self.settings, d.cfg
            item = next((item for item in dock_items._layout_items(d) if item.id == self.item.id), None)
            if (previous.get("stack_layout") != d.cfg.get("stack_layout")
                    or self.icon_size != self.dock.icon_size or self.edge != d.cfg["dock_position"]
                    or item is None or [(c.icon_path, c.label) for c in item.children]
                    != [(c.icon_path, c.label) for c in self.item.children]):
                self.dispose(recycle=True)
                return
        progress, finished = self.motion.sample(monotonic() if now is None else now)
        if finished and not self.motion.end:
            self.dispose(recycle=True)
            return
        pressed, escaped = self._buttons_down(), bool(self.buttons(0x1B) & 0x8000)
        outside = (pressed - self.down) and outside_click(native.cursor(), self._inside_rectangles())
        dismissed = (escaped and not self.escaped) or outside
        self.down, self.escaped = pressed, escaped
        if self.motion.end and dismissed:
            self.close()
            return
        for (surface, member), end in zip(self.tiles, self.ends):
            if member is not None:
                icon = _request_icon(self.dock, member.icon_path, round(self.icon_size * self.scale))
                if icon is not surface.member_icon:
                    surface.member_icon = icon
                    surface.redraw()
            if progress != self.progress or not surface.visible:
                # Surface owns the glass, shadows and hover. Fan motion changes position and opacity.
                surface.animation_speed = 0
                surface.place(*self._tile_position(end, progress), *self.size, self.scale, True)
                if surface.target:
                    surface.root_visual.opacity = progress
        self.progress = progress
        delay = 24
        if not finished:
            remaining_ms = ceil((self.motion.started + self.motion.duration - monotonic()) * 1000)
            delay = max(1, min(FRAME_MS, remaining_ms))
        self.timer = self.dock.root.after(delay, self.tick)

    def _inside_rectangles(self):
        if self.dock.surface.visible:
            yield self.anchor
        for surface, _ in self.tiles:
            if surface.visible:
                x, y, w, h = surface.position
                yield x, y, x + w, y + h

    def _close_tile(self, surface):
        surface.visible = False
        self.desktop.surfaces.remove(surface)
        surface.close()

    def _park_tile(self, surface):
        pool = getattr(self.dock, "idle_stack_tiles", None)
        if pool is None:
            pool = self.dock.idle_stack_tiles = []
        if len(pool) == IDLE_TILE_LIMIT:
            self._close_tile(pool.pop(0))
        surface.animation_speed = 0
        surface.hide()
        surface.hits.clear()
        surface.render = lambda *_: None
        surface.event = None
        surface.member_icon = None
        # Desktop still owns the HWND and closes parked tiles at shutdown.
        pool.append(surface)

    def _clear_tiles(self, *, recycle=False):
        finish = self._park_tile if recycle else self._close_tile
        for surface, _ in self.tiles:
            finish(surface)
        self.tiles.clear()

    def dispose(self, *, recycle=False):
        if self.timer is not None:
            self.dock.root.after_cancel(self.timer)
            self.timer = None
        self._clear_tiles(recycle=recycle)
        if getattr(self.dock, "stack_fan", None) is self:
            self.dock.stack_fan = None


def open_fan(dock, item, anchor):
    current = getattr(dock, "stack_fan", None)
    if current is not None:
        if current.item.id == item.id and current.motion.end:
            current.close()
            return
        current.dispose()
    dock.stack_fan = StackFan(dock, item, anchor)
    dock.stack_fan.show_page()


def stack_context(dock, item):
    from tkinter import simpledialog

    def rename_stack():
        name = simpledialog.askstring("Rename stack", "Stack name", initialvalue=item.label, parent=dock.root)
        if name is not None:
            _edit_dock(dock, rename, item.action[1], name)

    return [("Rename stack…", rename_stack), ("Delete stack", lambda: _edit_dock(dock, delete, item.action[1]))]


def register():
    dock_items.register_kind("stack", paint=paint_stack, activate=open_fan, context=stack_context)
    dock_items.register_drop_hook(handle_drop)
    dock_items.register_decorator(_prepare_icons)
