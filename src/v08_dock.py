"""Dock rendering, pin interactions, and preview lifecycle."""

import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from inspect import signature
import json
from pathlib import Path
from time import monotonic
import tkinter as tk

import app_catalog
import clock_model
import platform_api
import v08_native as native
import v08_shell as shell
from v08_settings import DEFAULTS
import window_tracker


with (Path(__file__).resolve().parents[1] / "contracts" / "tokens.json").open(encoding="utf-8") as file:
    TOKENS = json.load(file)

SPACE = TOKENS["space"]
MOTION = TOKENS["motion"]
TYPE = TOKENS["type"]
COLOR = TOKENS["color"]
BORDER = TOKENS["glass"]["border"]
CONTROL_RADIUS = TOKENS["radius"]["control"]
ICON = SPACE["dock_icon"]
PADDING = SPACE["dock_padding"]
GAP = SPACE["dock_icon_gap"]
GRID = SPACE["grid"]
THICKNESS = ICON + 2 * PADDING
PRESS = MOTION["press_scale"]
HOVER = MOTION["dock_hover_scale"], MOTION["hover_lift"]
IDLE = (1.0, 0.0)
FRAME_MS = 16
DRAG_THRESHOLD = 6
PREVIEW_CARD_MIN, PREVIEW_CARD_MAX, PREVIEW_LIMIT = 90, 184, 4
APP_GLYPHS = {"browser": "\ue774", "files": "\ue8b7", "terminal": "\ue756"}

SIZE_AWARE_ICONS = len(signature(shell.get_icon).parameters) > 1


def get_icon(path, px):
    return shell.get_icon(path, px) if SIZE_AWARE_ICONS else shell.get_icon(path)


def tk_body_font(widget):
    pixels = round(TYPE["body"]["size"] * widget.winfo_fpixels("1i") / 96)
    return font_family(False), -pixels


def token_color(value):
    return bytes(value[:3]).hex(), round(value[3] * 255)


@lru_cache(maxsize=2)
def font_family(icon):
    family = TYPE["icon_family" if icon else "family"]
    fallback = TYPE["icon_fallback" if icon else "fallback"]
    if native.gdiplus_ready():
        face = native.P()
        if native.gdip_create_family(family, None, C.byref(face)) == 0:
            native.gdip_delete_family(face)
            return family
    return fallback


font_from_dc = (native.bind(native.gdiplus, "GdipCreateFontFromDC", native.I, native.P,
                            C.POINTER(native.P)) if native.gdiplus else None)


def paint_text(canvas, bounds, value, role, color, center=False, icon=False, size=None):
    style = TYPE[role]
    size = style["size"] if size is None else size
    pixel_size = canvas.px(size)
    ink, opacity = token_color(color)
    rect = canvas.rect(*bounds)
    old = native.select(canvas.dc, native.font(pixel_size, style["weight"], font_family(icon)))
    font, brush, fmt = native.P(), native.P(), native.P()
    try:
        if canvas.graphics and not (font_from_dc(canvas.dc, C.byref(font))
                                    or native.gdip_create_brush(native.argb(ink, opacity), C.byref(brush))
                                    or native.gdip_create_format(0, 0, C.byref(fmt))):
            native.gdip_set_format_flags(fmt, 0x1000)  # NoWrap
            native.gdip_set_format_align(fmt, int(center))
            native.gdip_set_format_line_align(fmt, 1)
            native.gdip_set_format_trimming(fmt, 3)  # EllipsisCharacter
            box = native.RectF(rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)
            if native.gdip_draw_string(canvas.graphics, value, -1, font, C.byref(box), fmt, brush) == 0:
                return
        native.set_text(canvas.dc, native.rgb(ink))
        native.draw_text(canvas.dc, value, -1, C.byref(rect), 0x8824 | int(center))
    finally:
        if fmt:
            native.gdip_delete_format(fmt)
        if brush:
            native.gdip_delete_brush(brush)
        if font:
            native.gdip_delete_font(font)
        native.select(canvas.dc, old)


def geometry(items, vertical, thickness=THICKNESS, icon=ICON, spacing=GAP):
    """Size and hit rectangles share one layout at every orientation."""
    offset = PADDING
    rectangles = []
    divider = None
    for _, (action, _), _ in items:
        if action in ("search", "setup") and divider is None and rectangles:
            divider = offset - spacing / 2 + PADDING / 2
            offset += PADDING
        length = icon
        if action == "setup" and not vertical:
            length = max(icon, TYPE["body"]["size"] * GRID + GRID)
        cross = thickness - 2 * PADDING
        rectangles.append((PADDING, offset, cross, length) if vertical
                          else (offset, PADDING, length, cross))
        offset += length + spacing
    extent = offset + PADDING - (spacing if rectangles else 0)
    size = (thickness, extent) if vertical else (extent, thickness)
    return size, rectangles, divider


def ease(progress):
    if progress <= 0 or progress >= 1:
        return min(1, max(0, progress))
    x1, y1, x2, y2 = MOTION["easing"]

    def bezier(t, a, b):
        return 3 * (1 - t)**2 * t * a + 3 * (1 - t) * t**2 * b + t**3

    low, high = 0.0, 1.0
    for _ in range(18):
        t = (low + high) / 2
        if bezier(t, x1, x2) < progress:
            low = t
        else:
            high = t
    return bezier((low + high) / 2, y1, y2)


@dataclass(frozen=True)
class Transition:
    start: tuple[float, float]
    end: tuple[float, float]
    began: float

    def sample(self, now, speed):
        duration = MOTION["hover_ms"] / 1000
        progress = (now - self.began) / duration * (speed / 100) if speed else 1
        if progress >= 1:
            return self.end
        fraction = ease(progress)
        return tuple(a + (b - a) * fraction for a, b in zip(self.start, self.end))


def item_transform(hovered, pressed):
    scale, lift = HOVER if hovered else IDLE
    return PRESS if pressed else scale, lift


def content_color(desktop, surface, role):
    token = COLOR["text_" + role]
    if desktop.contrast or (desktop.light and not surface.glass):
        color = desktop.colors["muted" if role == "secondary" else "text"]
        return (*bytes.fromhex(color.removeprefix("#")), 1)
    return token


def move_pin(pins, source, destination):
    """Move a pin to the destination's former position without touching other pins."""
    paths = [app_catalog.path_key(item["path"]) for item in pins]
    old = paths.index(app_catalog.path_key(source))
    new = paths.index(app_catalog.path_key(destination))
    if old != new:
        pins.insert(new, pins.pop(old))
    return old != new


class Dock:
    def __init__(self, desktop):
        self.desktop, self.root = desktop, desktop.root
        self.worker = shell.Worker(self.root)
        self.icons = {}
        self.icon_jobs = set()
        self.icon_keys = set()
        self.icon_scale = None
        self.builtins = {}
        self.surface = native.Surface("GlassDesk Dock", self.paint, self.event)
        self.surface.on_drop = self.drop
        shell.allow_drop(self.surface.hwnd, True)
        self.reveal = native.Surface("GlassDesk Dock Handle", self.paint_handle, self.handle_event)
        self.preview = native.Surface("GlassDesk Dock Previews", self.paint_previews, self.event)
        self.thumbnails = []
        self.windows = []
        self.transforms = {}
        self.animation = None
        self.hovered = self.pressed = None
        self.drag = None
        self.dragging = False
        self.hidden = False
        self.timer = None
        self.open_menu = None

    @property
    def vertical(self):
        return self.desktop.cfg["dock_position"] in ("left", "right")

    def geometry(self, items):
        return geometry(items, self.vertical, max(self.icon_size + 2 * PADDING,
                                                 self.metric("dock_thickness", THICKNESS)),
                        self.icon_size, self.metric("dock_spacing", GAP))

    def metric(self, key, value):
        # Settings still supplies the pre-token defaults. Keep saved overrides.
        configured = self.desktop.cfg.get(key, DEFAULTS[key])
        return value if configured == DEFAULTS[key] else configured

    @property
    def icon_size(self):
        return self.metric("dock_icon", ICON)

    def update_icons(self, items, scale):
        self.icon_keys = {target for _, target, _ in items
                          if target[0] not in ("setup", "search", "dock_page")}
        if self.desktop.cfg.get("builtins"):
            # Prefetch icons for built-ins on the other dock pages.
            self.icon_keys.update((action, None) for action in APP_GLYPHS)
        context = scale, self.icon_size
        for key in list(self.icons):
            if key[0] not in self.icon_keys or key[1] != context:
                handle = self.icons.pop(key)
                if handle:
                    shell.destroy_icon(handle)
        self.icon_scale = context

        # Prefetch both stable endpoints so the first hover has a sharp image.
        for target in sorted(self.icon_keys):
            self.request_icon(target, round(self.icon_size * scale))
            if SIZE_AWARE_ICONS:
                self.request_icon(target, round(self.icon_size * HOVER[0] * scale))

    def request_icon(self, target, pixels):
        if target not in self.icon_keys:
            return None
        key = target, self.icon_scale, pixels if SIZE_AWARE_ICONS else None
        if key in self.icons:
            return self.icons[key]
        if key not in self.icon_jobs:
            self.icon_jobs.add(key)
            kind, path = target

            def load():
                source = path if kind == "custom" else shell.builtin_path(kind)
                return source, get_icon(source, pixels)

            def ready(result):
                self.icon_jobs.discard(key)
                source, handle = (None, None) if isinstance(result, Exception) else result
                if target not in self.icon_keys or key[1] != self.icon_scale:
                    if handle:
                        shell.destroy_icon(handle)
                    return
                self.icons[key] = handle
                if kind != "custom":
                    self.builtins[kind] = source
                if self.surface.visible:
                    self.surface.redraw()

            self.worker.submit(load, ready, lambda result: result[1] and shell.destroy_icon(result[1]))
        larger = [(size, handle) for (item, context, size), handle in self.icons.items()
                  if item == target and context == self.icon_scale and
                  size is not None and size >= pixels and handle]
        return min(larger)[1] if larger else None

    def place(self, width, height):
        d = self.desktop
        cfg = d.cfg
        edge = cfg["dock_position"]
        show = cfg["dock"] and d.summoned and not d.island_controller.fullscreen
        if not show:
            self.dismiss_previews()
            self.hidden = False
        if not cfg["dock_autohide"]:
            self.hidden = False
        visible = show and not self.hidden
        self.update_icons(d.dock_items(), d.scale)
        if not visible:
            self.reset_motion()
        d.place(self.surface, visible, width, height, edge)
        w, h = (PADDING, THICKNESS) if self.vertical else (THICKNESS, PADDING)
        d.place(self.reveal, show and self.hidden, w, h, edge, inset=GRID / 2)
        if show and cfg["dock_autohide"] and not self.hidden:
            self.watch()

    def watch(self):
        if self.timer is None:
            self.timer = self.root.after(350, self.check_pointer)

    def check_pointer(self):
        self.timer = None
        x, y = native.cursor()
        slop = round(PADDING * self.desktop.scale)
        surfaces = [surface for surface in (self.surface, self.preview) if surface.visible]
        search = self.desktop.search_panel
        near = (bool(search and search.surface.visible) or
                (self.open_menu is not None and self.open_menu.winfo_ismapped()) or bool(self.drag) or any(
            l - slop <= x <= l + w + slop and t - slop <= y <= t + h + slop
            for l, t, w, h in (surface.position for surface in surfaces)))
        if not near:
            self.dismiss_previews()
        d = self.desktop
        if not d.running or not d.summoned or not d.cfg["dock"]:
            return
        if d.cfg["dock_autohide"] and not near and not self.hidden:
            self.hidden = True
            d.place_dock()
        if self.preview.visible or (d.cfg["dock_autohide"] and not self.hidden):
            self.watch()

    def handle_event(self, event, surface, x, y):
        if event in ("move", "up") and self.hidden:
            self.hidden = False
            self.desktop.defer(self.desktop.place_dock)
            return True

    def paint_handle(self, surface, canvas):
        color, opacity = token_color(COLOR["text_secondary"])
        length, thickness = ICON / 2, GRID
        if canvas.height > canvas.width:
            width, height = thickness, length
        else:
            width, height = length, thickness
        x, y = (canvas.width - width) / 2, (canvas.height - height) / 2
        canvas.plate(x, y, width, height, color, thickness / 2, opacity)

    def event(self, event, surface, x, y):
        self.desktop.surface_event(event, surface, x, y)
        if surface is not self.surface:
            return
        key = next((hit[6] for hit in self.surface.hits
                    if hit[0] <= x < hit[2] and hit[1] <= y < hit[3]), None)
        if event == "down":
            self.set_motion(key, key)
            if key and key[0] == "custom":
                self.drag = (key[1], x, y)
        elif event == "move" and self.drag:
            started = self.dragging
            self.dragging |= max(abs(x - self.drag[1]), abs(y - self.drag[2])) >= DRAG_THRESHOLD
            if self.dragging != started:
                self.surface.redraw()
        elif event == "up":
            self.set_motion(key, None)
            source, dragging = self.drag, self.dragging
            self.drag, self.dragging = None, False
            if dragging:
                if key and key[0] == "custom":
                    self.desktop.defer(self.reorder, source[0], key[1])
                self.surface.redraw()
                return True
        elif event == "cancel":
            self.drag, self.dragging = None, False
            self.set_motion(self.hovered, None)
        if event in ("move", "leave"):
            self.set_motion(surface.hover, self.pressed)
        if event == "context" and key is None:
            self.desktop.defer(self.controls)
            return True

    def reset_motion(self):
        if self.animation is not None:
            self.root.after_cancel(self.animation)
            self.animation = None
        self.transforms.clear()
        self.hovered = self.pressed = None
        self.surface.hover = None
        self.drag, self.dragging = None, False

    def set_motion(self, hover, press):
        keys = {self.hovered, self.pressed, hover, press} - {None}
        self.hovered, self.pressed = hover, press
        now = monotonic()
        speed = self.desktop.cfg["animation_speed"]
        changed = False
        for key in keys:
            end = item_transform(key == hover and self.desktop.cfg["magnification"], key == press)
            previous = self.transforms.get(key)
            if end == (previous.end if previous else IDLE):
                continue
            start = previous.sample(now, speed) if previous else IDLE
            self.transforms[key] = Transition(start, end, now)
            changed = True
        if changed and self.animation is None:
            if speed:
                self.desktop.defer(self.start_motion)
            else:
                self.animate()

    def start_motion(self):
        # Several input messages may arrive before Tk drains the queue.
        if self.animation is None and self.transforms:
            self.animate()

    def animate(self):
        self.animation = None
        if not self.surface.visible:
            self.reset_motion()
            return
        now = monotonic()
        speed = self.desktop.cfg["animation_speed"]
        moving = False
        for key, transition in list(self.transforms.items()):
            current = transition.sample(now, speed)
            moving |= current != transition.end
            if current == IDLE == transition.end:
                self.transforms.pop(key)
        self.surface.redraw()
        if moving:
            self.animation = self.root.after(FRAME_MS, self.animate)

    def paint(self, surface, canvas):
        d = self.desktop
        d.background(surface, canvas)
        items = d.dock_items()
        _, rectangles, divider = self.geometry(items)
        border, border_alpha = token_color(BORDER["top"])
        primary = content_color(d, surface, "primary")
        secondary = content_color(d, surface, "secondary")
        if d.contrast or (d.light and not surface.glass):
            border, _ = token_color(primary)
        line_width = BORDER["width"]
        if divider is not None:
            extent = self.icon_size - 2 * PADDING
            if self.vertical:
                bounds = ((canvas.width - extent) / 2, divider - line_width / 2, extent, line_width)
            else:
                bounds = (divider - line_width / 2, (canvas.height - extent) / 2, line_width, extent)
            canvas.plate(*bounds, border, line_width / 2, border_alpha)
        now = monotonic()
        for (name, target, _), (x, y, w, h) in zip(items, rectangles):
            action, path = target
            source = path if action == "custom" else self.builtins.get(action)
            active = self.transforms.get(target)
            scale, lift = active.sample(now, d.cfg["animation_speed"]) if active else IDLE
            if not d.cfg["magnification"]:
                scale, lift = min(scale, 1), 0
            center_x, center_y = x + w / 2, y + h / 2 + lift
            if target == self.hovered or (self.dragging and self.drag and self.drag[0] == path):
                canvas.plate(center_x - w * scale / 2, center_y - h * scale / 2,
                             w * scale, h * scale, border, CONTROL_RADIUS, border_alpha)
            if action == "setup":
                current = datetime.now()
                hour = clock_model.time_text(current, d.cfg["clock_format"], False)
                caption = TYPE["caption"]["size"]
                body = caption if w < THICKNESS and d.cfg["clock_format"] == "12" else TYPE["body"]["size"]
                line = (body + GRID) * scale
                subline = (caption + GRID) * scale
                top = center_y - (line + subline) / 2
                paint_text(canvas, (x, top, w, line), hour, "body", primary,
                           center=True, size=body * scale)
                paint_text(canvas, (x, top + line, w, subline), current.strftime("%d %b").upper(),
                           "caption", secondary, center=True, size=caption * scale)
            else:
                size = self.icon_size * scale
                if handle := self.request_icon(target, canvas.px(size)):
                    canvas.icon(center_x - size / 2, center_y - size / 2, size, handle)
                else:
                    if action == "custom":
                        glyph = "\ue774" if app_catalog.is_web_link(path) else "\ue7c3"
                    elif action == "dock_page":
                        glyph = "\ue70d" if self.vertical else "\ue76c"
                    elif action == "search":
                        glyph = "\ue721"
                    else:
                        glyph = APP_GLYPHS[action]
                    glyph_size = SPACE["icon_small"] if action in ("search", "dock_page") else self.icon_size / 2
                    paint_text(canvas, (x, center_y - h * scale / 2, w, h * scale), glyph,
                               "body", primary, center=True, icon=True, size=glyph_size * scale)
            if d.app_windows(source):
                radius = GRID / 2
                canvas.plate(center_x - radius, y + h, GRID, GRID, COLOR["accent"], radius, 255)
            canvas.hit(x, y, w, h,
                       lambda target=target, source=source: d.defer(self.activate, target, source),
                       lambda name=name, target=target, source=source: d.defer(
                           self.context, name, target, source), target)

    def activate(self, target, source):
        action, _ = target
        self.dismiss_previews()
        if action == "setup":
            self.controls()
            return
        windows = self.desktop.app_windows(source)
        if len(windows) > 1:
            self.show_previews(windows)
        elif windows:
            self.desktop.focus_window(windows[0])
        else:
            self.desktop.launch(*target)

    def popup(self, menu):
        colors = self.desktop.colors
        menu.configure(font=tk_body_font(menu), background=colors["solid"], foreground=colors["text"],
                       activebackground=colors["tile"], activeforeground=colors["text"])
        self.open_menu = menu
        try:
            menu.tk_popup(*native.cursor())
        except tk.TclError:
            if self.desktop.running:
                raise
        finally:
            if self.desktop.running:
                menu.grab_release()
                self.root.after(1200, self.reap_menu, menu)

    def reap_menu(self, menu):
        if menu.winfo_ismapped():
            self.root.after(1200, self.reap_menu, menu)
            return
        if self.open_menu is menu:
            self.open_menu = None
        menu.destroy()

    def context(self, name, target, source):
        self.dismiss_previews()
        if target[0] in ("setup", "dock_page"):
            self.controls()
            return
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label=f"Open {name}", command=lambda: self.desktop.launch(*target, new=True))
        windows = self.desktop.app_windows(source)
        if windows:
            menu.add_command(label="Window previews", command=lambda: self.show_previews(windows))
        for window in windows:
            menu.add_command(label=window.title[:90], command=lambda w=window: self.desktop.focus_window(w))
        if target[0] == "custom":
            menu.add_separator()
            menu.add_command(label="Unpin", command=lambda: self.unpin(target[1]))
        menu.add_separator()
        menu.add_command(label="Pin library…", command=self.library)
        menu.add_command(label="Review similar pins…", command=self.review_pins)
        self.popup(menu)

    def controls(self):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label=clock_model.date_text(datetime.now(), self.desktop.cfg["date_format"]),
                         state="disabled")
        power, network = shell.system_status()
        menu.add_command(label=power, command=lambda: shell.open_setting("batterysaver"))
        menu.add_command(label=network, command=lambda: shell.open_setting("network-status"))
        volume = tk.Menu(menu, tearoff=False, font=tk_body_font(menu))
        for label, action in (("Volume up", "up"), ("Volume down", "down"), ("Mute / unmute", "mute")):
            volume.add_command(label=label, command=lambda action=action: platform_api.media(action))
        volume.add_command(label="Sound settings", command=lambda: shell.open_setting("sound"))
        menu.add_cascade(label="Volume", menu=volume)
        widgets = getattr(self.desktop, "widgets", None)
        hidden = widgets.hidden_widget_items() if widgets is not None else ()
        if hidden:
            show_widget = tk.Menu(menu, tearoff=False, font=tk_body_font(menu))
            for label, action in hidden:
                show_widget.add_command(label=label, command=action)
            menu.add_cascade(label="Show widget", menu=show_widget)
        menu.add_separator()
        menu.add_command(label="Pin library…", command=self.library)
        menu.add_command(label="Review similar pins…", command=self.review_pins)
        menu.add_command(label="GlassDesk Settings", command=self.desktop.open_settings)
        self.popup(menu)

    def reorder(self, source, destination):
        pins = [pin.copy() for pin in self.desktop.cfg["shortcuts"]]
        if move_pin(pins, source, destination):
            self.desktop.change("shortcuts", pins)

    def unpin(self, path):
        self.desktop.change("shortcuts", [pin for pin in self.desktop.cfg["shortcuts"] if pin["path"] != path])

    def pin(self, items):
        pins = [pin.copy() for pin in self.desktop.cfg["shortcuts"]]
        for item in items:
            try:
                app_catalog.add_pin(pins, item)
            except ValueError as error:
                self.desktop.status = str(error)
                break
        if pins != self.desktop.cfg["shortcuts"]:
            self.desktop.change("shortcuts", pins)

    def drop(self, handle):
        self.desktop.defer(self.pin, list(shell.dropped_files(handle)))

    def review_pins(self):
        self.desktop.open_settings(page="dock", section="pins", review=True)

    def library(self):
        self.desktop.open_settings(page="dock", section="pins")

    def show_previews(self, windows):
        d = self.desktop
        self.dismiss_previews()
        left, top, right, bottom = d.area
        available = (right - left) / d.scale - 2 * PADDING
        card = max(PREVIEW_CARD_MIN, min(PREVIEW_CARD_MAX, int(available)))
        count = max(1, min(PREVIEW_LIMIT, int(available // card)))
        self.windows = windows[:count]
        self.preview_card = card
        thumbnail_height = PREVIEW_CARD_MAX / 2
        self.preview_title_y = PADDING + thumbnail_height + GRID
        self.preview_title_height = TYPE["body"]["size"] + 2 * GRID
        width = card * len(self.windows) + 2 * PADDING
        height = self.preview_title_y + self.preview_title_height + PADDING
        anchor_x, anchor_y, anchor_w, anchor_h = self.surface.position
        edge = d.cfg["dock_position"]
        w, h = round(width * d.scale), round(height * d.scale)
        gap = round(PADDING * d.scale)
        x = anchor_x + (anchor_w - w) // 2
        y = anchor_y + anchor_h + gap if edge == "top" else anchor_y - h - gap
        if self.vertical:
            x = anchor_x + anchor_w + gap if edge == "left" else anchor_x - w - gap
            y = anchor_y + (anchor_h - h) // 2
        x, y = max(left, min(right - w, x)), max(top, min(bottom - h, y))
        self.preview.place(x, y, width, height, d.scale, True)
        origin_x, origin_y = self.preview.content_origin
        for i, window in enumerate(self.windows):
            if not window_tracker.same_owner(window):
                continue
            start = PADDING + i * card
            # DWM consumes client pixels. The canvas and hits use content DIPs.
            rect = W.RECT(origin_x + round((start + GRID) * d.scale),
                          origin_y + round(PADDING * d.scale),
                          origin_x + round((start + card - GRID) * d.scale),
                          origin_y + round((PADDING + thumbnail_height) * d.scale))
            handle = shell.thumbnail(self.preview.hwnd, window.hwnd, rect)
            if handle:
                self.thumbnails.append(handle)
        self.watch()

    def paint_previews(self, surface, canvas):
        self.desktop.background(surface, canvas)
        if not self.windows:
            return
        card = self.preview_card
        for i, window in enumerate(self.windows):
            x = PADDING + i * card
            bounds = (x + GRID, self.preview_title_y, card - 2 * GRID, self.preview_title_height)
            paint_text(canvas, bounds, window.title, "body", content_color(self.desktop, surface, "primary"))
            canvas.hit(x, PADDING, card, self.preview_title_y + self.preview_title_height - PADDING,
                       lambda window=window: self.desktop.defer(self.focus, window))

    def focus(self, window):
        self.dismiss_previews()
        self.desktop.focus_window(window)

    def dismiss_previews(self):
        for handle in self.thumbnails:
            shell.remove_thumb(handle)
        self.thumbnails.clear()
        self.windows.clear()
        self.preview.hide()

    def close(self):
        self.dismiss_previews()
        self.reset_motion()
        self.worker.close()
        for handle in self.icons.values():
            if handle:
                shell.destroy_icon(handle)
        self.icons.clear()
