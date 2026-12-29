"""Dock rendering, pin interactions, and preview lifecycle."""

import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from inspect import signature
from time import monotonic
import tkinter as tk
from tkinter import messagebox

import app_catalog
import clock_model
import dock_items
from desktop_common import DOCK_EDGE_MARGIN
import platform_api
import theme
import v08_native as native
import v08_shell as shell
from v08_settings import DEFAULTS, TOKENS
import window_tracker


SPACE = TOKENS["space"]
MOTION = TOKENS["motion"]
TYPE = TOKENS["type"]
BORDER_WIDTH = TOKENS["glass"]["border"]["width"]
CONTROL_RADIUS = TOKENS["radius"]["control"]
ICON = SPACE["dock_icon"]
PADDING = SPACE["dock_padding"]
GAP = SPACE["dock_icon_gap"]
GRID = SPACE["grid"]
BADGE_DIAMETER = SPACE["icon_small"] + GRID
THICKNESS = ICON + 2 * PADDING
PRESS = MOTION["press_scale"]
HOVER = MOTION["dock_hover_scale"], MOTION["hover_lift"]
IDLE = (1.0, 0.0)
FRAME_MS = 16
DOCK_CLOCK_WEIGHT = 600
DRAG_THRESHOLD = 6
DIVIDER_ALPHA = .30
PREVIEW_CARD_MIN, PREVIEW_CARD_MAX, PREVIEW_LIMIT = 90, 184, 6
PREVIEW_DELAY, PREVIEW_SWITCH = 420, 110  # Milliseconds to open, and to move between apps
PREVIEW_CLOSE, CALL_ROW = 26, 30
APP_GLYPHS = {"browser": "\ue774", "files": "\ue8b7", "terminal": "\ue756"}
SYSTEM_ACTIONS = frozenset(("search", "setup", "power"))

SIZE_AWARE_ICONS = len(signature(shell.get_icon).parameters) > 1


def get_icon(path, px):
    return shell.get_icon(path, px) if SIZE_AWARE_ICONS else shell.get_icon(path)


def tk_body_font(widget):
    pixels = round(TYPE["body"]["size"] * widget.winfo_fpixels("1i") / 96)
    return font_family(False), -pixels


def token_color(value):
    return "#" + bytes(value[:3]).hex(), round(value[3] * 255)


def paint_control_plate(surface, canvas, bounds):
    if not getattr(surface, "glass", True):
        return
    appearance = getattr(surface, "appearance", None)
    if appearance:
        tint, opacity, _, _, _, _, mode = appearance
        rgb, alpha = theme.glass_brush("dock", mode=mode, tint=tint, base=opacity / 100)
    else:
        mode = theme.mode()
        rgb, alpha = theme.glass_brush("dock", mode=mode)
    color, fill = token_color(theme.dock_control_fill(mode, rgb, alpha))
    canvas.plate(*bounds, color, GRID, fill)


def content_ink(desktop, role):
    if desktop.contrast:
        return (*bytes.fromhex(desktop.colors["text"][1:]), 1.0)
    rgba = theme.color(role)
    # Stronger light-mode glyph coverage preserves contrast over dark wallpaper.
    return (*rgba[:3], max(rgba[3], .95)) if role == "icon" else rgba


def blend_ink(rgba, background):
    *rgb, alpha = rgba
    return "#" + bytes(round(b + (c - b) * alpha)
                       for b, c in zip(bytes.fromhex(background[1:]), rgb)).hex()


def style_menu(menu, desktop):
    if desktop.contrast:
        bg, fg, active, disabled = (desktop.colors[key] for key in ("solid", "text", "tile", "text"))
    else:
        bg = theme.glass_tint()
        fg, _ = token_color(theme.color("text_primary"))
        active = blend_ink(theme.color("control_fill_hover"), bg)
        disabled = blend_ink(theme.color("text_secondary"), bg)
    menu.configure(font=tk_body_font(menu), background=bg, foreground=fg, activebackground=active,
                   activeforeground=fg, disabledforeground=disabled)
    for submenu in menu.winfo_children():
        if isinstance(submenu, tk.Menu):
            style_menu(submenu, desktop)


@lru_cache(maxsize=3)
def font_family(icon, light=False):
    family = TYPE["icon_family" if icon else "family"]
    fallback = TYPE["icon_fallback" if icon else "fallback"]
    if light:
        # GDI+ maps numeric weights to Regular/Bold. The named face keeps weight 300.
        family += " Text Light"
        fallback += " Light"
    if native.gdiplus_ready():
        face = native.P()
        if native.gdip_create_family(family, None, C.byref(face)) == 0:
            native.gdip_delete_family(face)
            return family
    return fallback


font_from_dc = (native.bind(native.gdiplus, "GdipCreateFontFromDC", native.I, native.P,
                            C.POINTER(native.P)) if native.gdiplus else None)


def paint_text(canvas, bounds, value, role, color, center=False, icon=False, size=None, family=None,
               weight=None, compact=False):
    style = TYPE[role]
    size = style["size"] if size is None else size
    weight = style["weight"] if weight is None else weight
    pixel_size = canvas.px(size)
    ink, opacity = token_color(color)
    if (family is None and not icon and isinstance(canvas, native.ContentCanvas)
            and canvas.crisp_text(bounds, value, size, weight, ink, opacity, center)):
        return
    rect = canvas.rect(*bounds)
    if family is None:
        family = font_family(icon, light=not icon and weight == TYPE["clock"]["weight"])
    old = native.select(canvas.dc, native.font(pixel_size, weight, family))
    font, brush, fmt = native.P(), native.P(), native.P()
    try:
        if canvas.graphics:
            if compact:
                # Avoid DrawString's extra side bearings on the two short clock lines.
                native.bind(native.gdiplus, "GdipStringFormatGetGenericTypographic",
                            native.I, C.POINTER(native.P))(C.byref(fmt))
            if not fmt:
                native.gdip_create_format(0, 0, C.byref(fmt))
        if fmt and not (font_from_dc(canvas.dc, C.byref(font))
                        or native.gdip_create_brush(native.argb(ink, opacity), C.byref(brush))):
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


@lru_cache(maxsize=16)
def clock_width(clock_format, scale):
    """Reserve the widest localized clock line, keeping its hit box steady across ticks."""
    dc = native.make_dc(None)
    get_extent = native.bind(native.gdi, "GetTextExtentPoint32W", native.BOOL, native.P,
                             W.LPCWSTR, native.I, C.POINTER(W.SIZE))
    extent = W.SIZE()

    def measure(value):
        get_extent(dc, value, len(value), C.byref(extent))
        return extent.cx

    def widest(role, weight, family, values):
        font = native.font(round(TYPE[role]["size"] * scale), weight, family)
        old = native.select(dc, font)
        try:
            digit = max("0123456789", key=measure)
            return max(measure("".join(digit if c.isascii() and c.isdigit() else c for c in value))
                       for value in values)
        finally:
            native.select(dc, old)

    try:
        time = widest("body", DOCK_CLOCK_WEIGHT, font_family(False),
                      (clock_model.time_text(datetime(2000, 1, 1, hour, 59), clock_format)
                       for hour in range(24)))
        date = widest("caption", DOCK_CLOCK_WEIGHT, font_family(False),
                      (datetime(2000, month, 28).strftime("%d %b").upper() for month in range(1, 13)))
        return (max(time, date) + round(GAP * scale)) / scale
    finally:
        native.delete_dc(dc)


def geometry(items, vertical, thickness=THICKNESS, icon=ICON, spacing=GAP, *, clock_format="24", scale=1,
             edge_margin=0, compact=False):
    """Size and hit rectangles share one layout at every orientation."""
    actions = [(item.action if isinstance(item, dock_items.DockItem) else item[1])[0] for item in items]
    width = clock_width(clock_format, scale) if "setup" in actions else 0
    if vertical:
        thickness = max(thickness, width + 2 * PADDING)
    thickness += edge_margin
    ends = PADDING + (6 if compact else 0)  # Keep the first and last items off the rounded ends.
    offset = ends
    rectangles = []
    divider = None
    has_apps = False
    for action in actions:
        if action in SYSTEM_ACTIONS:
            if has_apps and divider is None:
                divider = offset - spacing / 2
        else:
            has_apps = True
        length = width if action == "setup" and not vertical else icon
        if compact and action in ("power", "search", "dock_page"):
            length = max(28, round(icon * .74))  # Small glyphs need less room than app icons.
        cross = thickness - 2 * PADDING
        rectangles.append((PADDING, offset, cross, length) if vertical
                          else (offset, PADDING, length, cross))
        offset += length + spacing
    extent = offset + ends - (spacing if rectangles else 0)
    size = (thickness, extent) if vertical else (extent, thickness)
    return size, rectangles, divider


def paint_badge(canvas, bounds, count):
    x, y, w, _ = bounds
    diameter = BADGE_DIAMETER
    label = "99+" if count > 99 else str(count)
    badge = (x + w - diameter + GRID / 2, y - GRID / 2, diameter, diameter)
    red, opacity = token_color(theme.color("warning", "light"))
    canvas.plate(*badge, red, diameter / 2, opacity)
    paint_text(canvas, badge, label, "caption", (255, 255, 255, 1), center=True, weight=700,
               size=diameter * (.42 if len(label) > 2 else .58))


def paint_call_mark(canvas, center_x, center_y, icon, muted):
    """A microphone on the lower corner of an app that is in a call."""
    size = 17
    x, y = center_x + icon / 2 - size + 4, center_y + icon / 2 - size + 3
    canvas.plate(x, y, size, size, "#C8322B" if muted else "#1C8A4A", size / 2, 255)
    canvas.icon("\uec54" if muted else "\ue720", x + 3.5, y + 3.5, 10, (255, 255, 255, 1))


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


def move_pin(pins, source, destination):
    """Move a pin to the destination's former position without touching other pins."""
    paths = [app_catalog.path_key(item["path"]) for item in pins]
    try:
        old = paths.index(app_catalog.path_key(source))
        new = paths.index(app_catalog.path_key(destination))
    except ValueError:
        return False  # The settings may have changed since the drag began.
    if old != new:
        pins.insert(new, pins.pop(old))
    return old != new


class DockSurface(native.Surface):
    class_name = "GlassDesk.v08.Dock"
    instance = None  # Register this window class even if another Surface already exists.
    backdrop_luma = None
    studio = False

    def gradient(self, tokens):
        if self.studio and tokens in (theme.border("dark"), theme.border("light")):
            # A narrow highlight on the outer rim, away from text and glyphs.
            tokens = {**tokens, "top": (255, 255, 255, .33)}
        return super().gradient(tokens)

    def update_tint(self, position):
        self.backdrop_luma = None
        if not self.glass or not self.target:
            return
        tint, opacity, _, _, _, _, mode = self.appearance
        if position is not None:
            self.backdrop_luma = native._wallpaper_luma(position)
            if self.backdrop_luma is None:
                self.backdrop_luma = 0 if mode == "light" else 1
        if self.studio and self.backdrop_luma is not None:
            # Allow a clear pane on dark backgrounds, keeping the usual ink
            # contrast floor when a brighter desktop requires more tint.
            rgb, alpha = theme._dock_glass(tuple(bytes.fromhex(tint[1:])), round(opacity / 100 * 255),
                                           mode, (self.backdrop_luma,))
        else:
            rgb, alpha = theme.glass_brush("dock", self.backdrop_luma, mode, tint=tint, base=opacity / 100)
        color = (alpha, *rgb)
        if color != self.tint_color:
            try:
                self.tint.brush = self.compositor.create_color_brush(color)
            except OSError as error:
                self.recover_composition(error)
            else:
                self.tint_color = color

    def place(self, *args, **kwargs):
        previous_luma, previous_position = self.backdrop_luma, self.position
        super().place(*args, **kwargs)
        if self.visible and self.position != previous_position and self.backdrop_luma != previous_luma:
            self.redraw()


class Dock:
    def __init__(self, desktop):
        self.desktop, self.root = desktop, desktop.root
        self.worker = shell.Worker(self.root)
        self.icons = {}
        self.icon_jobs = set()
        self.icon_keys = set()
        self.icon_scale = None
        self.builtins = {}
        self.surface = DockSurface("GlassDesk Dock", self.paint, self.event, role="dock")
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
        theme.on_change(self.refresh_menu_theme)
        dock_items._attach(self)

    @property
    def vertical(self):
        return self.desktop.cfg["dock_position"] in ("left", "right")

    def geometry(self, items):
        cross = max(self.icon_size + 2 * PADDING, self.metric("dock_thickness", THICKNESS))
        # Studio's configured height includes its padding even when flush
        # with the screen. The work-area reservation uses this same size.
        flush = getattr(self.desktop, "dock_flush", False)
        margin = DOCK_EDGE_MARGIN if flush and self.desktop.cfg.get("dock_look") != "Studio" else 0
        return geometry(items, self.vertical, cross,
                        self.icon_size, self.metric("dock_spacing", GAP), edge_margin=margin,
                        clock_format=self.desktop.cfg.get("clock_format", "24"), compact=self.clear,
                        scale=getattr(self.desktop, "scale", 1))

    @property
    def clear(self):
        return self.desktop.cfg.get("dock_glass") == "Clear" and not getattr(self.desktop, "contrast", False)

    def metric(self, key, value):
        fit = getattr(self.desktop, "dock_fit", None)
        if isinstance(fit, dict) and key in fit:
            return fit[key]  # Smaller icons keep every open app in view.
        return self.base_metric(key, value)

    def base_metric(self, key, value=None):
        value = {"dock_icon": ICON, "dock_spacing": GAP}.get(key) if value is None else value
        # Settings still supplies the pre-token defaults. Keep saved overrides.
        configured = self.desktop.cfg.get(key, DEFAULTS[key])
        return value if configured == DEFAULTS[key] else configured

    @property
    def icon_size(self):
        return self.metric("dock_icon", ICON)

    def update_icons(self, items, scale):
        self.icon_keys = {target for _, target, _ in items
                          if target[0] == "custom" or target[0] in APP_GLYPHS}
        if self.desktop.cfg.get("builtins"):
            # Prefetch icons for built-ins on the other dock pages.
            self.icon_keys.update((action, None) for action in APP_GLYPHS)
        prefetch = self.icon_keys.copy()
        visible_stacks = {target[1] for _, target, _ in items if target[0] == "stack"}
        miniatures = set()
        if visible_stacks:
            for item in dock_items._cached_apps(self.desktop):
                if item.kind == "stack" and item.action[1] in visible_stacks:
                    self.icon_keys.update(("custom", child.icon_path) for child in item.children)
                    if self.clear or self.desktop.cfg.get("dock_look") == "Studio":
                        miniatures.update(("custom", child.icon_path) for child in item.children[:4])
        replacements = self.desktop.cfg.get("studio_icons", {})
        context = (scale, self.icon_size, tuple(sorted(replacements.items()))) if replacements else (scale, self.icon_size)
        for key in list(self.icons):
            if key[0] not in self.icon_keys or key[1] != context:
                handle = self.icons.pop(key)
                if handle:
                    shell.destroy_icon(handle)
        self.icon_scale = context

        # Prefetch both stable endpoints so the first hover has a sharp image.
        for target in sorted(prefetch):
            self.request_icon(target, round(self.icon_size * scale))
            if SIZE_AWARE_ICONS:
                self.request_icon(target, round(self.icon_size * HOVER[0] * scale))

        if miniatures:
            # Use exactly the physical pixel size that paint_stack requests.
            from dock_stacks import folder_cell, stack_cell
            pixels = (folder_cell(self.icon_size, scale) if self.clear
                      else stack_cell(min(self.icon_size, ICON), scale))
            for target in sorted(miniatures):
                self.request_icon(target, pixels)

    def request_icon(self, target, pixels):
        if target not in self.icon_keys:
            return None
        key = target, self.icon_scale, pixels if SIZE_AWARE_ICONS else None
        if key in self.icons:
            return self.icons[key]
        if key not in self.icon_jobs:
            self.icon_jobs.add(key)
            kind, path = target

            replacement = self.desktop.cfg.get("studio_icons", {}).get(path if kind=="custom" else kind)

            def load():
                source = path if kind == "custom" else shell.builtin_path(kind)
                return source, (get_icon(replacement, pixels) if replacement else None) or get_icon(source, pixels)

            def ready(result):
                self.icon_jobs.discard(key)
                source, handle = (None, None) if isinstance(result, Exception) else result
                if target not in self.icon_keys or key[1] != self.icon_scale:
                    if handle:
                        shell.destroy_icon(handle)
                    return
                self.icons[key] = handle
                if kind != "custom":
                    known = self.builtins.get(kind)
                    self.builtins[kind] = source
                    if known != source:
                        # Its open windows now belong to this icon instead of their own.
                        self.desktop.defer(self.refresh_items)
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
        show = cfg["dock"] and d.summoned and not (cfg["dock_autohide"] and d.island_controller.fullscreen)
        if not show:
            self.dismiss_previews()
            self.hidden = False
        if not cfg["dock_autohide"]:
            self.hidden = False
        visible = show and not self.hidden
        self.update_icons(d.dock_items(), d.scale)
        if not visible:
            self.reset_motion()
        band = getattr(d, "dock_band", None)
        d.place(self.surface, visible, width, height, edge, align=cfg.get("dock_align", "center"), area=band or d.dock_area,
                inset=0 if band else DOCK_EDGE_MARGIN)
        w, h = (PADDING, THICKNESS) if self.vertical else (THICKNESS, PADDING)
        d.place(self.reveal, show and self.hidden, w, h, edge, align=cfg.get("dock_align", "center"), inset=0, area=band or d.dock_area)
        if show and cfg["dock_autohide"] and not self.hidden:
            self.watch()

    def refresh_items(self):
        d = self.desktop
        if d.running:
            d.prepared_layout = None
            d.place_dock()
            if self.surface.visible:
                self.surface.redraw()

    def watch(self):
        if self.timer is None:
            self.timer = self.root.after(350, self.check_pointer)

    def check_pointer(self):
        self.timer = None
        x, y = native.cursor()
        slop = round(PADDING * self.desktop.scale)
        surfaces = [surface for surface in (self.surface, self.preview) if surface.visible]
        search = self.desktop.search_panel
        near = (getattr(self, "power_menu", None) is not None or bool(search and search.surface.visible) or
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
        color, _ = token_color(theme.color("icon"))
        appearance = getattr(surface, "appearance", None)
        if appearance and appearance[5]:
            color = appearance[5]  # System high-contrast ink from Surface.style.
        length, thickness = ICON / 2, GRID
        if canvas.height > canvas.width:
            width, height = thickness, length
        else:
            width, height = length, thickness
        x, y = (canvas.width - width) / 2, (canvas.height - height) / 2
        canvas.plate(x, y, width, height, color, thickness / 2, 255)

    def event(self, event, surface, x, y):
        self.desktop.surface_event(event, surface, x, y)
        if surface is not self.surface:
            return
        hit = next((hit for hit in self.surface.hits
                    if hit[0] <= x < hit[2] and hit[1] <= y < hit[3]), None)
        key = hit[6] if hit else None
        item = getattr(self, "painted_items", {}).get(key)
        if self.desktop.cfg.get("stack_previews") and event in ("move", "leave", "down"):
            selected = key if event=="move" and item and item.kind=="stack" and not self.drag else None
            if selected != getattr(self, "_hover_stack", None):
                self._hover_stack = selected
                if selected:
                    def peek():
                        if (self._hover_stack != selected or not self.surface.visible or self.drag
                                or not self.desktop.running or not self.desktop.cfg.get("stack_previews")):
                            return
                        windows = {w.hwnd:w for child in item.children
                                   for w in self.desktop.app_windows(child.icon_path)}
                        if windows:
                            self.show_previews(list(windows.values()))
                    self.root.after(480, peek)
        if event in ("move", "leave", "down", "context"):
            self.track_preview(event, key if event != "leave" else None, item)
        if event == "down":
            self.set_motion(key, key)
            if item and (item.kind in ("pin", "stack") or dock_items._kind(item)):
                self.drag = (item, x, y)
        elif event == "move" and self.drag:
            started = self.dragging
            self.dragging |= max(abs(x - self.drag[1]), abs(y - self.drag[2])) >= DRAG_THRESHOLD
            if self.dragging != started:
                self.surface.redraw()
        elif event == "up":
            self.set_motion(key, None)
            drag, dragging = self.drag, self.dragging
            self.drag, self.dragging = None, False
            if dragging:
                axis = int(self.vertical)
                point = (x, y)[axis]
                if hit:
                    extent = hit[axis + 2] - hit[axis]
                    fraction = (point - hit[axis]) / extent
                    zone = "before" if fraction < .25 else "after" if fraction >= .75 else "onto"
                else:
                    zone = "before" if point < drag[axis + 1] else "after"
                self.desktop.defer(self.finish_drop, drag[0], item, zone)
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

    def windows_of(self, item):
        if item is None or item.kind not in ("pin", "builtin", "open"):
            return []
        return list(dock_items.windows_for(self.desktop, dock_items._source(item, self.builtins)))

    def track_preview(self, event, key, item):
        """Show an app's windows when the pointer rests on its icon."""
        if not self.desktop.cfg.get("dock_previews"):
            return
        if event == "move" and (self.drag or key == getattr(self, "preview_key", None)):
            return
        # Any other event also cancels a preview that is about to open.
        self.preview_key = key
        self.preview_request = request = getattr(self, "preview_request", 0) + 1
        if event != "move":
            return
        showing = self.preview.visible

        def open_preview():
            if (request != self.preview_request or not self.desktop.running or not self.surface.visible
                    or self.drag or self.open_menu is not None):
                return
            if item is not None and item.kind == "stack":
                return
            windows = self.windows_of(item)
            if windows:
                self.show_previews(windows, key)
            elif self.preview.visible:
                self.dismiss_previews()

        if showing or (item is not None and item.kind != "stack"):
            self.root.after(PREVIEW_SWITCH if showing else PREVIEW_DELAY, open_preview)

    def finish_drop(self, source, target, zone):
        if dock_items._handle_drop(self, source, target, zone):
            return
        if source.kind == "pin" and target is not None and target.kind == "pin":
            self.reorder(source.action[1], target.action[1])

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
        build = getattr(d, "build_dock_items", None)
        if build is None:
            # Older painter clients supply layout tuples and use the action as a hit key.
            items = [self.legacy_item(*entry) for entry in d.dock_items()]
        else:
            items = build()
        self.painted_items = {item.id if build else item.action: item for item in items}
        _, rectangles, divider = self.geometry(items)
        appearance = getattr(surface, "appearance", None)
        mode = appearance[-1] if appearance else theme.mode()
        backdrop = getattr(surface, "backdrop_luma", None)
        if not isinstance(surface, DockSurface) and getattr(surface, "position", None):
            backdrop = native._wallpaper_luma(surface.position)
        tint_color = getattr(surface, "tint_color", None)
        brush = (tuple(tint_color[1:]), tint_color[0]) if tint_color else None
        palette = theme.ink_mode("dock", backdrop, mode, brush=brush)
        primary, glyph_ink = (
            content_ink(d, name) if d.contrast else theme.color(name, palette)
            for name in ("text_primary", "icon")
        )
        rim = theme.border(palette)["bottom" if palette == "light" else "top"]
        divider_ink = (*rim[:3], max(rim[3], DIVIDER_ALPHA))
        border, border_alpha = token_color(primary if d.contrast else divider_ink)
        hover_level = 255 if palette == "light" else 0
        hover_fill = ((*primary[:3], theme.color("control_fill_hover")[3]) if d.contrast
                      else (hover_level, hover_level, hover_level, theme.DOCK_HOVER_ALPHA))
        hover_ink, hover_alpha = token_color(hover_fill)
        accent, accent_alpha = token_color(primary if d.contrast else theme.color("accent"))
        look = d.cfg.get("dock_look", "Classic")
        mark = d.cfg.get("running_mark", "Auto")
        if mark == "Auto":
            mark = "Line" if look == "Studio" else "Dot"
        line_width = BORDER_WIDTH
        if divider is not None:
            extent = (canvas.width if self.vertical else canvas.height) / 2
            if self.vertical:
                bounds = ((canvas.width - extent) / 2, divider - line_width / 2, extent, line_width)
            else:
                bounds = (divider - line_width / 2, (canvas.height - extent) / 2, line_width, extent)
            canvas.plate(*bounds, border, line_width / 2, border_alpha)
        now = monotonic()
        for item, bounds in zip(items, rectangles):
            x, y, w, h = bounds
            target = item.action
            action = target[0]
            key = item.id if build else target
            active = self.transforms.get(key)
            scale, lift = active.sample(now, d.cfg["animation_speed"]) if active else IDLE
            if not d.cfg["magnification"]:
                scale, lift = min(scale, 1), 0
            center_x, center_y = x + w / 2, y + h / 2 + lift
            hovered = key == self.hovered
            dragging = bool(self.dragging and self.drag and self.drag[0].id == item.id)
            if hovered or dragging:
                # Keep tall hit targets, but draw just one snug hover highlight.
                hw, hh = w, h
                if look == "Studio":
                    side = min(w, h) + min(4, self.metric("dock_spacing", GAP) / 2)
                    hw, hh = (w, min(h, side)) if action == "setup" else (side, side)
                canvas.plate(center_x - hw * scale / 2, center_y - hh * scale / 2,
                             hw * scale, hh * scale, hover_ink, CONTROL_RADIUS, hover_alpha)
            handlers = dock_items._kind(item)
            if handlers and handlers.paint:
                handlers.paint(canvas, item, bounds, {
                    "scale": scale, "lift": lift, "hovered": hovered,
                    "pressed": key == getattr(self, "pressed", None), "dragging": dragging,
                    **({"folder": self.icon_size, "ink": primary} if self.clear else {}),
                })
            elif action == "setup":
                current = datetime.now()
                hour = clock_model.time_text(current, d.cfg["clock_format"], False)
                caption = TYPE["caption"]["size"]
                body = TYPE["body"]["size"]
                clock_options = {}
                if look == "Studio":
                    # Render at final device scale with a semibold 14/12 DIP pair.
                    body, caption = body + 1, caption + 1
                    clock_options["compact"] = True
                if d.cfg.get("studio_font"):
                    clock_options["family"] = d.cfg["studio_font"]
                line, subline = body + GRID, caption + GRID
                top = center_y - (line + subline) / 2
                ink = (*primary[:3], 1.0)
                paint_text(canvas, (x, top, w, line), hour, "body", ink,
                           center=True, size=body, weight=DOCK_CLOCK_WEIGHT, **clock_options)
                paint_text(canvas, (x, top + line, w, subline), current.strftime("%d %b") if self.clear else current.strftime("%d %b").upper(),
                           "caption", ink, center=True, size=caption, weight=DOCK_CLOCK_WEIGHT, **clock_options)
            else:
                # Leave Focus free of tile plates, with a little more air between apps.
                if look == "Focus" and action != "search":
                    scale *= .90
                size = self.icon_size * scale
                icon_key = ("custom", item.icon_path) if item.icon_path else target
                if handle := self.request_icon(icon_key, canvas.px(size)):
                    canvas.icon(center_x - size / 2, center_y - size / 2, size, handle)
                else:
                    if item.kind in ("pin", "open"):
                        glyph = "\ue774" if app_catalog.is_web_link(item.icon_path) else "\ue7c3"
                    elif action == "dock_page":
                        glyph = "\ue70d" if self.vertical else "\ue76c"
                    else:
                        glyph = item.glyph or APP_GLYPHS.get(action, "\ue8b7")
                    glyph_size = SPACE["icon_small"] + GRID if action in ("search", "dock_page") else self.icon_size / 2
                    glyph_size *= scale
                    left, top = center_x - glyph_size / 2, center_y - glyph_size / 2
                    canvas.icon(glyph, left, top, glyph_size, glyph_ink)
            stack_running = (item.kind=="stack" and d.cfg.get("stack_previews")
                             and any(child.running for child in item.children))
            if (item.running or stack_running) and mark != "Off":
                length = min(16, self.icon_size * .55) if mark == "Line" else GRID
                depth = 3 if mark == "Line" else GRID
                if self.vertical:
                    # On a vertical dock use the side gutter, away from the next app.
                    dot_x = x - GRID - depth / 2 if d.cfg["dock_position"] == "right" else x + w + GRID - depth / 2
                    dot_y = y + (h - length) / 2
                    mw, mh = depth, length
                else:
                    dot_x, dot_y = center_x - length / 2, y + h
                    if look == "Studio":
                        dot_y += 1
                    if self.clear:
                        # Center the mark between the icon and the edge of the glass.
                        icon_end = y + h / 2 + self.icon_size / 2
                        dot_y = min((icon_end + canvas.height - depth) / 2, canvas.height - depth - 4)
                    mw, mh = length, depth
                if self.clear:
                    accent, accent_alpha = token_color((*primary[:3], .95))
                elif not d.contrast and look == "Classic":
                    canvas.plate(dot_x - 2, dot_y - 2, mw + 4, mh + 4,
                                 accent, depth / 2 + 2, round(accent_alpha * .16))
                canvas.plate(dot_x, dot_y, mw, mh, accent, depth / 2, accent_alpha)
            if d.cfg.get("dock_badges", True) and item.badge and item.badge > 0:
                paint_badge(canvas, bounds, item.badge)
            calls = getattr(d, "calls", None)
            if calls and (item.running or item.kind == "open"):
                path = next((w.path for w in self.windows_of(item) if calls.active(w.path)), None)
                if path:
                    paint_call_mark(canvas, center_x, center_y, self.icon_size, calls.is_muted(path))
            canvas.hit(x, y, w, h,
                       lambda item=item, bounds=bounds: d.defer(self.activate_item, item, bounds),
                       lambda item=item, bounds=bounds: d.defer(self.context_item, item, bounds), key)

    def legacy_item(self, name, target, glyph):
        action, path = target
        kind = {"custom": "pin", "dock_page": "page", "setup": "control", "search": "control"}.get(
            action, "builtin")
        if kind == "builtin":
            glyph = glyph or APP_GLYPHS.get(action)
        if action == "search":
            glyph = glyph or "\ue721"
        item = dock_items.DockItem(str(target), kind, name, target, glyph, path if kind == "pin" else None)
        item.running = bool(self.desktop.app_windows(dock_items._source(item, self.builtins)))
        return item

    def activate_item(self, item, bounds):
        handlers = dock_items._kind(item)
        if handlers and handlers.activate:
            self.dismiss_previews()
            # Fan-out windows use screen pixels. The painter and hit boxes use DIPs.
            left, top, _, _ = self.surface.position
            x, y, w, h = bounds
            scale = self.surface.scale
            anchor = (left + round(x * scale), top + round(y * scale),
                      left + round((x + w) * scale), top + round((y + h) * scale))
            handlers.activate(self, item, anchor)
        elif item.kind != "stack":
            self.activate(item.action, dock_items._source(item, self.builtins))

    def context_item(self, item, bounds):
        self.context(item.label, item.action, dock_items._source(item, self.builtins),
                     item=item, bounds=bounds)

    def activate(self, target, source):
        action, _ = target
        self.dismiss_previews()
        if action == "setup":
            self.controls()
            return
        windows = dock_items.windows_for(self.desktop, source)
        if len(windows) > 1:
            self.show_previews(windows, getattr(self, "hovered", None))
        elif windows:
            self.desktop.focus_window(windows[0])
        else:
            self.desktop.launch(*target)

    def popup(self, menu):
        style_menu(menu, self.desktop)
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

    def refresh_menu_theme(self):
        if self.open_menu is not None and self.desktop.running:
            style_menu(self.open_menu, self.desktop)

    def reap_menu(self, menu):
        if menu.winfo_ismapped():
            self.root.after(1200, self.reap_menu, menu)
            return
        if self.open_menu is menu:
            self.open_menu = None
        menu.destroy()

    def context(self, name, target, source, *, item=None, bounds=None):
        self.dismiss_previews()
        handlers = dock_items._kind(item) if item is not None else None
        if target[0] in ("setup", "dock_page") and not (handlers and handlers.context):
            self.controls()
            return
        menu = tk.Menu(self.root, tearoff=False)
        if handlers and handlers.activate:
            menu.add_command(label=f"Open {name}", command=lambda: self.activate_item(item, bounds))
        elif item is None or item.kind != "stack":
            menu.add_command(label=f"Open {name}", command=lambda: self.desktop.launch(*target, new=True))
        windows = list(dock_items.windows_for(self.desktop, source))
        if windows:
            menu.add_command(label="Window previews", command=lambda: self.show_previews(windows, item and item.id))
        for window in windows:
            menu.add_command(label=window.title[:90], command=lambda w=window: self.desktop.focus_window(w))
        if windows:
            self.add_call_commands(menu, windows)
            menu.add_separator()
            menu.add_command(label="Close window" if len(windows) == 1 else f"Close all {len(windows)} windows",
                             command=lambda: self.close_windows(windows))
            if not any(window_tracker.key(w.path).endswith("\\explorer.exe") for w in windows):
                menu.add_command(label="End task\u2026", command=lambda: self.end_task(name, windows))
        if target[0] == "custom":
            menu.add_separator()
            if item is not None and item.kind == "open":
                menu.add_command(label="Pin to dock", command=lambda: self.pin([{"name": name, "path": target[1]}]))
            else:
                menu.add_command(label="Unpin", command=lambda: self.unpin(target[1]))
        if handlers and handlers.context:
            entries = handlers.context(self, item)
            if entries:
                menu.add_separator()
                for label, command in entries:
                    menu.add_command(label=label, command=command)
        menu.add_separator()
        menu.add_command(label="Pin library…", command=self.library)
        menu.add_command(label="Review similar pins…", command=self.review_pins)
        self.popup(menu)

    def add_call_commands(self, menu, windows):
        import call_controls

        calls = getattr(self.desktop, "calls", None)
        if calls is None:
            return
        path = next((w.path for w in windows if calls.active(w.path)), None)
        known = next((w.path for w in windows if call_controls.supported(w.path)), None)
        path = path or known
        if path is None:
            return
        menu.add_separator()
        muted = calls.is_muted(path)
        menu.add_command(label="Unmute microphone" if muted else "Mute microphone",
                         command=lambda: self.mute_call(path, not muted))
        if known:
            menu.add_command(label="Leave call", command=lambda: self.leave_call(path, windows))

    def mute_call(self, path, muted):
        def done(result):
            if result is None:
                self.desktop.status = "The microphone could not be changed."

        self.desktop.calls.set_muted(path, muted, done)
        self.preview.redraw()

    def leave_call(self, path, windows):
        def done(left):
            if not left and windows:
                # Its Leave button was not reachable, so show the call instead.
                self.desktop.status = "No Leave button was found. The app is open for you."
                self.desktop.focus_window(windows[0])

        self.desktop.calls.leave(path, done)
        self.preview.redraw()

    def refresh_calls(self):
        if self.preview.visible and self.windows:
            if (self.preview_call() is not None) != getattr(self, "preview_call_row", False):
                self.show_previews(list(self.windows), getattr(self, "preview_anchor", None))
            else:
                self.preview.redraw()

    def preview_call(self):
        """The previewed app when it is in a call."""
        calls = getattr(self.desktop, "calls", None)
        return next((w.path for w in self.windows if calls.active(w.path)), None) if calls else None

    def close_windows(self, windows):
        refused = [window for window in windows if not window_tracker.close_window(window)]
        if refused:
            self.desktop.status = "Windows did not let GlassDesk close this window."
        # The app may ask to save first. The next scans show what is still open.
        for delay in (250, 900):
            self.root.after(delay, self.desktop.rescan_windows)

    def end_task(self, name, windows):
        if messagebox.askyesno("End task", f"Stop {name} now? Unsaved work in it will be lost.",
                               default="no", icon="warning", parent=self.root):
            self.worker.submit(lambda: window_tracker.end_task(windows),
                               lambda _result: self.desktop.rescan_windows())

    def refresh_previews(self):
        """Drop previews of windows that have closed, and pick up new titles."""
        if not self.preview.visible or not self.windows:
            return
        current = {window.hwnd: window for window in self.desktop.window_list}
        windows = [current[window.hwnd] for window in self.windows if window.hwnd in current]
        if not windows:
            self.dismiss_previews()
        elif len(windows) != len(self.windows):
            self.show_previews(windows, getattr(self, "preview_anchor", None))
        elif windows != self.windows:
            self.windows = windows
            self.preview.redraw()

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

    def show_previews(self, windows, key=None):
        d = self.desktop
        self.dismiss_previews()
        self.preview_anchor = key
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
        call = self.preview_call()
        self.preview_call_row = call is not None
        if call:
            height += CALL_ROW + GRID
            if key != getattr(self, "preview_call_key", None):
                self.preview_call_key = key
                d.calls.refresh(call)
        else:
            self.preview_call_key = None
        anchor_x, anchor_y, anchor_w, anchor_h = self.surface.position
        edge = d.cfg["dock_position"]
        w, h = round(width * d.scale), round(height * d.scale)
        gap = round(PADDING * d.scale)
        middle_x, middle_y = anchor_x + anchor_w // 2, anchor_y + anchor_h // 2
        icon = next((hit for hit in getattr(self.surface, "hits", ()) if key is not None and hit[6] == key), None)
        if icon:
            middle_x = anchor_x + round((icon[0] + icon[2]) / 2 * d.scale)
            middle_y = anchor_y + round((icon[1] + icon[3]) / 2 * d.scale)
        x = middle_x - w // 2
        y = anchor_y + anchor_h + gap if edge == "top" else anchor_y - h - gap
        if self.vertical:
            x = anchor_x + anchor_w + gap if edge == "left" else anchor_x - w - gap
            y = middle_y - h // 2
        x, y = max(left, min(right - w, x)), max(top, min(bottom - h, y))
        self.preview.place(x, y, width, height, d.scale, True)
        # Name the window on show, so desktop checks can tell previews apart.
        native.bind(native.user, "SetPropW", W.BOOL, native.P, W.LPCWSTR, native.P)(
            self.preview.hwnd, "GlassDesk.PreviewWindow", self.windows[0].hwnd if len(self.windows) == 1 else None)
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
            row, line = self.preview_title_y, self.preview_title_height
            ink = content_ink(self.desktop, "text_primary")
            bounds = (x + GRID, row, card - 2 * GRID - PREVIEW_CLOSE, line)
            paint_control_plate(surface, canvas, (x + 2, row, card - 4, line))
            paint_text(canvas, bounds, window.title, "body", ink)
            canvas.hit(x, PADDING, card, row + line - PADDING,
                       lambda window=window: self.desktop.defer(self.focus, window))
            hwnd = getattr(window, "hwnd", i)
            left = x + card - PREVIEW_CLOSE - 2
            hovered = getattr(surface, "hover", None) == ("close", hwnd)
            if hovered:
                canvas.plate(left, row, PREVIEW_CLOSE, line, "#C42B1C", GRID, 255)
            canvas.icon("\ue8bb", left + (PREVIEW_CLOSE - 10) / 2, row + (line - 10) / 2, 10,
                        (255, 255, 255, 1) if hovered else ink)
            canvas.hit(left, row, PREVIEW_CLOSE, line,
                       lambda window=window: self.desktop.defer(self.close_windows, [window]), key=("close", hwnd))
        if getattr(self, "preview_call_row", False) and (path := self.preview_call()):
            self.paint_call_row(surface, canvas, path)

    def paint_call_row(self, surface, canvas, path):
        import call_controls

        calls, ink = self.desktop.calls, content_ink(self.desktop, "text_primary")
        muted = calls.is_muted(path)
        windows = list(self.windows)
        buttons = [("mute", "\uec54" if muted else "\ue720", "Unmute" if muted else "Mute",
                    lambda: self.mute_call(path, not muted))]
        if call_controls.supported(path):
            buttons.append(("leave", "\ue711", "Leave", lambda: self.leave_call(path, windows)))
        top = self.preview_title_y + self.preview_title_height + GRID
        width = (canvas.width - 2 * PADDING - GRID * (len(buttons) - 1)) / len(buttons)
        for index, (key, glyph, label, action) in enumerate(buttons):
            x = PADDING + index * (width + GRID)
            strong = key == "leave" or muted
            paint_control_plate(surface, canvas, (x, top, width, CALL_ROW))
            if strong or getattr(surface, "hover", None) == key:
                canvas.plate(x, top, width, CALL_ROW, "#C42B1C" if strong else "#808080", GRID,
                             255 if getattr(surface, "hover", None) == key else 205 if strong else 70)
            color = (255, 255, 255, 1) if strong else ink
            canvas.icon(glyph, x + width / 2 - 34, top + (CALL_ROW - 14) / 2, 14, color)
            paint_text(canvas, (x + width / 2 - 14, top, width / 2 + 10, CALL_ROW), label, "body", color)
            canvas.hit(x, top, width, CALL_ROW, lambda action=action: self.desktop.defer(action), key=key)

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
        if getattr(self, "power_menu", None) is not None:
            self.power_menu.close()
        dock_items._detach(self)
        theme._remove_callback(self.refresh_menu_theme)
        self.dismiss_previews()
        self.reset_motion()
        self.worker.close()
        for handle in self.icons.values():
            if handle:
                shell.destroy_icon(handle)
        self.icons.clear()
