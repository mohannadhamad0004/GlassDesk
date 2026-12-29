"""The Acrylic launcher panel and its native Unicode edit control."""

from contextlib import nullcontext
import ctypes as C
from ctypes import wintypes as W
from functools import partial
import os
from pathlib import Path
from time import monotonic
import tkinter as tk

import app_catalog
import theme
import v08_native as n
import v08_shell as shell
from v08_dock import BORDER_WIDTH, FRAME_MS, IDLE, Transition, blend_ink, content_ink, font_family, token_color
from v08_settings import TOKENS
from v08_widgets import _pixel_centered_plates, _widget_text
from v09_search_model import Result, Index, discover, recent_items, results_for


SPACE, TYPE, MOTION = (TOKENS[key] for key in ("space", "type", "motion"))
PAD, GRID, ICON = (SPACE[key] for key in ("widget_padding", "grid", "icon_small"))
RADIUS = TOKENS["radius"]["control"]
ROW_HEIGHT = SPACE["dock_icon"]
FIELD_HEIGHT = ROW_HEIGHT - GRID
ROW_ICON = ICON + 2 * GRID
ICON_CACHE_LIMIT = 64
ROW_STRIDE = ROW_HEIGHT + GRID
ROWS_TOP = PAD + FIELD_HEIGHT + SPACE["widget_gap"]
CHROME_HEIGHT = ROWS_TOP + GRID + ICON + PAD
PROMPT = "Search apps, files, settings and websites"
EDIT_X, EDIT_Y, EDIT_WIDTH_INSET, EDIT_HEIGHT = 53, 22, 105, 27
FOCUS_POLL_MS = 120
RESULT_GLYPHS = {"Web": 0xE774, "Windows settings": "settings", "Recent": 0xE81C,
                 "Desktop apps": 0xE71D, "Store apps": 0xE71D}

text_length = n.bind(n.user, "GetWindowTextLengthW", n.I, n.P)
client_rect = n.bind(n.user, "GetClientRect", n.BOOL, n.P, C.POINTER(W.RECT))
set_background = n.bind(n.gdi, "SetBkColor", n.D, n.P, n.D)
invalidate = n.bind(n.user, "InvalidateRect", n.BOOL, n.P, n.P, n.BOOL)
foreground = n.bind(n.user, "GetForegroundWindow", n.P)
window_process = n.bind(n.user, "GetWindowThreadProcessId", n.D, n.P, C.POINTER(n.D))


def owned(window):
    process = n.D()
    return bool(window and window_process(window, C.byref(process)) and process.value == os.getpid())


def placement(area, anchor, edge, scale, width, height):
    left, top, right, bottom = area
    ax, ay, aw, ah = anchor
    width, height, gap = round(width * scale), round(height * scale), round(2 * GRID * scale)
    if edge in ("top", "bottom"):
        x = ax + (aw - width) // 2
        y = ay + ah + gap if edge == "top" else ay - height - gap
    else:
        x = ax + aw + gap if edge == "left" else ax - width - gap
        y = ay + (ah - height) // 2
    return max(left, min(right - width, x)), max(top, min(bottom - height, y))


class SearchPanel:
    def __init__(self, desktop):
        self.desktop = desktop
        self.root = desktop.root
        self.edit = None
        self.brush = None
        self.brush_color = None
        self.surface = n.Surface("GlassDesk Search", self.paint, self.event,
                                 activating=True, message_hook=self.message)
        self.surface.on_close = lambda: desktop.defer(self.hide)
        self.edit = n.create(0, "EDIT", "", 0x50010080, 0, 0, 1, 1, self.surface.hwnd,
                             n.P(1), n.get_module(None), None)
        if not self.edit:
            self.surface.close()
            raise C.WinError()
        send = self.send = n.bind(n.user, "SendMessageW", n.L, n.P, n.U, W.WPARAM, W.LPARAM)
        send(self.edit, 0xC5, 180, 0)
        callback = C.WINFUNCTYPE(n.L, n.P, n.U, W.WPARAM, W.LPARAM, C.c_size_t, C.c_size_t)
        common = C.windll.comctl32
        self.default_edit = n.bind(common, "DefSubclassProc", n.L, n.P, n.U, W.WPARAM, W.LPARAM)
        self.edit_callback = callback(self.edit_message)
        self.remove_subclass = n.bind(common, "RemoveWindowSubclass", n.BOOL, n.P, callback, C.c_size_t)
        if not n.bind(common, "SetWindowSubclass", n.BOOL, n.P, callback, C.c_size_t, C.c_size_t)(
                self.edit, self.edit_callback, 1, 0):
            self.surface.close()
            raise C.WinError()
        self.catalog_worker = shell.Worker(self.root)
        self.index_worker = shell.Worker(self.root)
        self.icon_worker = shell.Worker(self.root)
        self.index = Index()
        self.catalog = []
        self.recent = []
        self.indexed = []
        self.icons = {}
        self.icon_jobs = set()
        self.results = []
        self.catalog_until = 0
        self.loading = False
        self.query = ""
        self.timer = None
        self.pending = False
        self.index_available = True
        self.selected = 0
        self.offset = 0
        self.page_size = 6
        self.row_motion = {}
        self.motion_timer = None
        self.focus_timer = None
        self.focus_start = None
        self.focused = False

    def show(self):
        d = self.desktop
        if self.surface.visible:
            self.hide()
            return
        # The previous query, results and selection stay until the user clears them.
        if self.query.strip():
            if not self.indexed and not self.pending and len(self.query.strip()) >= 2 and self.timer is None:
                self.timer = self.root.after(170, self.request_index)
        else:
            self.rebuild()
        if not self.loading and monotonic() >= self.catalog_until:
            self.loading = True
            include_recent = d.cfg["search_recent"]
            self.catalog_worker.submit(lambda: (discover(), recent_items() if include_recent else []),
                                       self.catalog_ready)
        self.position()
        if n.bind(n.user, "SetForegroundWindow", n.BOOL, n.P)(self.surface.hwnd):
            n.bind(n.user, "SetFocus", n.P, n.P)(self.edit)
            end = text_length(self.edit)
            self.send(self.edit, 0xB1, end, end)  # EM_SETSEL: leave the caret after the text
        self.focus_start, self.focused = foreground(), False
        if self.focus_timer is None:
            self.focus_timer = self.root.after(FOCUS_POLL_MS, self.watch_focus)

    def watch_focus(self):
        """Close when the user moves to another app. GlassDesk's own menus keep it open."""
        self.focus_timer = None
        if not self.surface.visible:
            return
        window = foreground()
        if owned(window):
            self.focused = True
        elif window and (self.focused or window != self.focus_start):
            self.hide()
            return
        self.focus_timer = self.root.after(FOCUS_POLL_MS, self.watch_focus)

    def clear(self):
        """Empty the query. EN_CHANGE rebuilds the results."""
        n.bind(n.user, "SetWindowTextW", n.BOOL, n.P, W.LPCWSTR)(self.edit, "")
        n.bind(n.user, "SetFocus", n.P, n.P)(self.edit)

    def position(self):
        d = self.desktop
        left, top, right, bottom = d.area
        scale = n.surface_scale(d.scale)
        width = min(524, (right - left) / scale - PAD)
        row_count = min(6, max(2, len(self.results)))
        height = min(CHROME_HEIGHT + row_count * ROW_STRIDE, (bottom - top) / scale - PAD)
        self.page_size = max(1, int((height - CHROME_HEIGHT) / ROW_STRIDE))
        if self.results:
            self.offset = self.visible_offset()
        anchor = d.dock.position if d.dock.visible else None
        if not anchor:
            edge = d.cfg["dock_position"]
            x = left if edge == "left" else right if edge == "right" else (left + right) // 2
            y = top if edge == "top" else bottom if edge == "bottom" else (top + bottom) // 2
            anchor = x, y, 0, 0
        x, y = placement(d.area, anchor, d.cfg["dock_position"], scale, width, height)
        margin = n.shadow_margin(scale)
        n.set_pos(self.edit, None, margin + round(EDIT_X * scale), margin + round(EDIT_Y * scale),
                  max(0, round((width - EDIT_WIDTH_INSET) * scale)), round(EDIT_HEIGHT * scale), 0x14)
        body = TYPE["body"]
        self.send(self.edit, 0x30, n.font(round(body["size"] * scale), body["weight"], font_family(False)), 1)
        invalidate(self.edit, None, True)
        self.surface.place(x, y, width, height, scale, True)
        if self.results:
            self.load_icons()

    def hide(self):
        self.surface.hide()
        self.surface.hover = None
        self.row_motion.clear()
        if self.motion_timer is not None:
            self.root.after_cancel(self.motion_timer)
            self.motion_timer = None
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        if self.focus_timer is not None:
            self.root.after_cancel(self.focus_timer)
            self.focus_timer = None

    def message(self, msg, wp, lp):
        if msg == 0x111 and lp == self.edit and wp >> 16 == 0x300:
            text = C.create_unicode_buffer(181)
            getter = n.bind(n.user, "GetWindowTextW", n.I, n.P, W.LPWSTR, n.I)
            getter(self.edit, text, len(text))
            invalidate(self.edit, None, True)
            self.surface.redraw()
            self.desktop.defer(self.changed, text.value)
            return 0
        if msg == 0x133 and lp == self.edit:  # WM_CTLCOLOREDIT
            color = self.field_background()
            if color != self.brush_color:
                brush = n.make_brush(n.rgb(color))
                if brush:
                    if self.brush:
                        n.delete(self.brush)
                    self.brush, self.brush_color = brush, color
            n.set_text(wp, n.rgb(blend_ink(self.color("text_primary"), color)))
            set_background(wp, n.rgb(color))
            return self.brush
        if msg == 0x20A:
            self.desktop.defer(self.navigate, -1 if C.c_short(wp >> 16).value > 0 else 1)
            return 0

    def edit_message(self, hwnd, msg, wp, lp, identifier, data):
        if msg == 0x100:
            if wp in (0x26, 0x28, 0x21, 0x22):
                self.desktop.defer(self.navigate, {0x26: -1, 0x28: 1, 0x21: -self.page_size,
                                                   0x22: self.page_size}[wp])
                return 0
            if wp in (0x1B, 0x0D):
                self.desktop.defer(self.hide if wp == 0x1B else self.open_selected)
                return 0
        if msg == 0x102 and wp in (0x1B, 0x0D):
            return 0
        if msg == 0x0F and not text_length(hwnd):  # WM_PAINT
            paint = n.Paint()
            dc = n.begin(hwnd, C.byref(paint))
            try:
                # Keep the native field and prompt in one paint cycle so
                # EndPaint restores the caret on top of both.
                if dc:
                    self.send(hwnd, 0x318, dc, 0xC)  # WM_PRINTCLIENT, client and background
            finally:
                n.end(hwnd, C.byref(paint))
            return 0
        result = self.default_edit(hwnd, msg, wp, lp)
        if msg == 0x318 and wp and not text_length(hwnd):  # WM_PRINTCLIENT
            self.paint_prompt(hwnd, wp)
        if msg in (0x7, 0x8) and not text_length(hwnd):  # WM_SETFOCUS / WM_KILLFOCUS
            invalidate(hwnd, None, True)
        if msg in (0x7, 0x8, 0xB1, 0x100, 0x201, 0x202, 0x203) or (msg == 0x200 and wp & 1):
            # Focus, selection, and horizontal scrolling can change without EN_CHANGE.
            self.surface.redraw()
        return result

    def color(self, role):
        return content_ink(self.desktop, role)

    def field_background(self):
        if self.desktop.contrast:
            return self.desktop.colors["field"]
        return blend_ink(theme.color("control_fill"), theme.glass_tint())

    def edit_ink(self, role):
        return blend_ink(self.color(role), self.field_background())

    def paint_prompt(self, hwnd, dc):
        bounds = W.RECT()
        self.send(hwnd, 0xB2, 0, C.addressof(bounds))  # EM_GETRECT: native text origin and line height
        old = n.select(dc, self.send(hwnd, 0x31, 0, 0))  # WM_GETFONT
        mode = n.set_mode(dc, 1)
        color = n.set_text(dc, n.rgb(self.edit_ink("label")))
        try:
            n.draw_text(dc, PROMPT, -1, C.byref(bounds), 0x8820)  # single line, no prefixes, ellipsis
        finally:
            n.set_text(dc, color)
            n.set_mode(dc, mode)
            n.select(dc, old)

    def composite_edit(self, canvas):
        # The composition target can omit child HWND pixels. Submit the EDIT's
        # own client rendering in the Search texture as well.
        edit = getattr(self, "edit", None)
        rect = W.RECT()
        if not edit or not client_rect(edit, C.byref(rect)) or rect.right <= 0 or rect.bottom <= 0:
            return
        width, height = rect.right, rect.bottom
        header = (n.I * 10)(40, width, -height, (32 << 16) | 1)
        bits, image = n.P(), n.P()
        dib = n.bind(n.gdi, "CreateDIBSection", n.P, n.P, n.P, n.U, C.POINTER(n.P), n.P, n.D)(
            canvas.dc, header, 0, C.byref(bits), None, 0)
        if not dib:
            raise C.WinError()
        dc = n.make_dc(canvas.dc)
        try:
            if not dc:
                raise C.WinError()
            previous = n.select(dc, dib)
            try:
                self.send(edit, 0x318, dc, 0xC)  # WM_PRINTCLIENT: client and background
                n.gdi.GdiFlush()
                make_image = n.bind(n.gdiplus, "GdipCreateBitmapFromScan0", n.I,
                                    n.I, n.I, n.I, n.I, n.P, C.POINTER(n.P))
                # GDI writes opaque BGR pixels. GDI+ must ignore the unused alpha byte.
                if make_image(width, height, width * 4, 0x22009, bits, C.byref(image)):
                    raise OSError("Unable to composite the Search edit control")
                if n.gdip_draw_image(canvas.graphics, image, canvas.px(EDIT_X), canvas.px(EDIT_Y), width, height):
                    raise OSError("Unable to draw the Search edit control")
                n.bind(n.gdiplus, "GdipFlush", n.I, n.P, n.I)(canvas.graphics, 1)
            finally:
                if image:
                    n.gdip_delete_image(image)
                n.select(dc, previous)
        finally:
            if dc:
                n.delete_dc(dc)
            n.delete(dib)

    def changed(self, text):
        self.query = text
        self.indexed = []
        self.selected = self.offset = 0
        self.rebuild()
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer = self.root.after(170, self.request_index) if len(text.strip()) >= 2 else None

    def request_index(self):
        self.timer = None
        if self.query.lstrip().startswith(">") or self.pending or not self.surface.visible or len(self.query.strip()) < 2:
            return
        query = self.query
        self.pending = True

        def ready(result):
            self.pending = False
            if not self.surface.visible:
                return
            if query != self.query:
                if self.timer is None:
                    self.request_index()
                return
            self.index_available, self.indexed = (False, []) if isinstance(result, Exception) else result
            self.rebuild()

        # Worker.deliver runs ready on the desktop queue. Give the worker
        # only the index and the query snapshot, independent of the Tk panel.
        self.index_worker.submit(partial(self.index.query, query), ready)

    def catalog_ready(self, result):
        self.loading = False
        self.catalog_until = monotonic() + 300
        if not isinstance(result, Exception):
            self.catalog, self.recent = result
        self.rebuild()

    def rebuild(self):
        selected = self.results[self.selected] if 0 <= self.selected < len(self.results) else None
        cfg = self.desktop.cfg
        self.results = results_for(self.query, cfg["shortcuts"], self.catalog, self.indexed,
                                   self.recent if cfg["search_recent"] else (), cfg["search_web"])
        from studio_model import command
        action = command(self.query)
        if action:
            entry = Result(action[2], self.query.strip(), "GlassDesk", "Studio command")
            if self.query.strip().startswith(">") or action[0] not in ("open","settings"):
                self.results.insert(0,entry)
            else:
                self.results.insert(min(1,len(self.results)),entry)
        self.selected = self.results.index(selected) if selected in self.results else 0
        if self.surface.visible:
            self.position()
        self.navigate(0)

    def visible_offset(self):
        return max(0, min(self.selected, len(self.results) - self.page_size,
                          max(self.offset, self.selected - self.page_size + 1)))

    def navigate(self, delta):
        self.selected = max(0, min(len(self.results) - 1, self.selected + delta))
        self.offset = self.visible_offset()
        if self.surface.visible:
            self.load_icons()
            self.surface.redraw()

    def load_icons(self):
        px = round(ROW_ICON * self.surface.scale)
        for item in self.results[self.offset:self.offset + self.page_size]:
            if item.category in ("Web", "Windows settings","GlassDesk") or app_catalog.is_web_link(item.target):
                continue
            key = item.target, px
            if key in self.icons or key in self.icon_jobs:
                continue
            self.icon_jobs.add(key)

            def ready(value, key=key):
                self.icon_jobs.discard(key)
                if len(self.icons) >= ICON_CACHE_LIMIT:
                    self.icons.pop(next(iter(self.icons)))
                self.icons[key] = None if isinstance(value, Exception) else value
                if self.surface.visible:
                    self.surface.redraw()

            self.icon_worker.submit(lambda key=key: shell.fixed_icon_bitmap(*key), ready)

    def event(self, event, surface, x, y):
        if event in ("display", "work_area"):
            return self.desktop.surface_event(event, surface, x, y)
        if event == "context":
            return
        hover = None
        if event not in ("leave", "cancel"):
            hover = next((key for left, top, right, bottom, _, _, key in reversed(surface.hits)
                          if left <= x < right and top <= y < bottom), None)
        pressed = surface.pressed[-1] if surface.pressed and event in ("move", "down") else None
        now, speed = monotonic(), self.desktop.cfg["animation_speed"]
        active = self.row_motion.keys() | ({hover} if hover is not None else set())
        changed = False
        for item in active:
            old = self.row_motion.get(item)
            target = IDLE
            if item == hover:
                target = (MOTION["press_scale"] if item == pressed else 1, MOTION["hover_lift"])
            if target != (old.end if old else IDLE):
                self.row_motion[item] = Transition(old.sample(now, speed) if old else IDLE, target, now)
                changed = True
        if changed and self.motion_timer is None:
            self.animate_rows()

    def animate_rows(self):
        self.motion_timer = None
        if not self.surface.visible:
            return
        now, speed = monotonic(), self.desktop.cfg["animation_speed"]
        moving = False
        for item, transition in list(self.row_motion.items()):
            current = transition.sample(now, speed)
            moving |= current != transition.end
            if current == transition.end == IDLE:
                del self.row_motion[item]
        self.surface.redraw()
        if moving:
            self.motion_timer = self.root.after(FRAME_MS, self.animate_rows)

    def text(self, canvas, bounds, value, style, role):
        font = TYPE[style]
        if font.get("uppercase"):
            value = value.upper()
        _widget_text(canvas, bounds, value, font["size"], font["weight"], role,
                     ink=token_color(self.color(role)), cache=True)

    def paint(self, surface, canvas):
        d = self.desktop
        d.background(surface, canvas)
        width = canvas.width - 2 * PAD
        stroke = BORDER_WIDTH
        primary = self.color("text_primary")
        accent, accent_alpha = token_color(self.color("accent"))
        outline, opacity = token_color(primary if d.contrast else theme.border()["top"])
        with _pixel_centered_plates(canvas):
            canvas.plate(PAD, PAD, width, FIELD_HEIGHT, outline, RADIUS, opacity)
            canvas.plate(PAD + stroke, PAD + stroke, width - 2 * stroke, FIELD_HEIGHT - 2 * stroke,
                         self.field_background(), RADIUS - stroke, 255)
        canvas.icon("search", PAD + 2 * GRID, PAD + (FIELD_HEIGHT - ICON) / 2, ICON, self.color("icon"))
        if isinstance(canvas, n.ContentCanvas):
            self.composite_edit(canvas)
        if self.query:
            clear_x = PAD + width - ICON - 2 * GRID
            canvas.icon("close", clear_x + 2, PAD + (FIELD_HEIGHT - ICON) / 2 + 2, ICON - 4, self.color("icon"))
            canvas.hit(clear_x - GRID, PAD, ICON + 2 * GRID, FIELD_HEIGHT, lambda: d.defer(self.clear),
                       key="search-clear")
        if not self.results:
            message = ("Loading installed apps…" if self.loading else
                       "No matching items" if self.query.strip() else "No items to show")
            self.text(canvas, (PAD + 2 * GRID, ROWS_TOP, width - 4 * GRID, ROW_HEIGHT), message, "body", "label")
        now, speed = monotonic(), d.cfg["animation_speed"]
        for slot, item in enumerate(self.results[self.offset:self.offset + self.page_size]):
            y = ROWS_TOP + slot * ROW_STRIDE
            motion = self.row_motion.get(item)
            scale, lift = motion.sample(now, speed) if motion else IDLE
            selected = self.offset + slot == self.selected
            if selected or lift:
                fill = theme.color("control_fill_hover" if selected else "control_fill")
                shade, opacity = token_color((*self.color("accent")[:3], fill[3]) if selected else fill)
                with _pixel_centered_plates(canvas) if selected else nullcontext():
                    if d.contrast:
                        # The outline's centered stroke also needs room inside the padding.
                        inset = stroke if selected else 0
                        canvas.box(PAD + inset, y + lift, width - 2 * inset, ROW_HEIGHT, None, RADIUS,
                                   outline)
                    else:
                        canvas.plate(PAD + width * (1 - scale) / 2, y + lift + ROW_HEIGHT * (1 - scale) / 2,
                                 width * scale, ROW_HEIGHT * scale, shade, RADIUS * scale, opacity)
            if selected:
                mark_height = ROW_HEIGHT - 4 * GRID
                canvas.plate(PAD + GRID, y + lift + 2 * GRID, 2 * stroke, mark_height,
                             accent, stroke, accent_alpha)
            icon_x = PAD + 3 * GRID
            bitmap = self.icons.get((item.target, canvas.px(ROW_ICON)))
            if bitmap:
                canvas.icon(icon_x, y + lift + (ROW_HEIGHT - ROW_ICON) / 2, ROW_ICON, bitmap)
            else:
                glyph = 0xE774 if app_catalog.is_web_link(item.target) else RESULT_GLYPHS.get(item.category, 0xE8B7)
                canvas.icon(glyph, icon_x + (ROW_ICON - ICON) / 2, y + lift + (ROW_HEIGHT - ICON) / 2,
                            ICON, self.color("icon"))
            text_x = icon_x + ROW_ICON + 2 * GRID
            text_width = PAD + width - text_x - 2 * GRID
            self.text(canvas, (text_x, y + lift + GRID, text_width, ICON), item.name, "body", "text_primary")
            detail = item.description or item.category
            self.text(canvas, (text_x, y + lift + GRID + ICON, text_width, ICON), detail,
                      "caption", "text_secondary")
            canvas.hit(PAD, y, width, ROW_HEIGHT, lambda item=item: d.defer(self.open, item),
                       lambda item=item: d.defer(self.context, item), item)
        info = ("Windows index unavailable" if not self.index_available else
                "Arrow keys to navigate  ·  Enter to open  ·  Esc to close")
        self.text(canvas, (PAD, canvas.height - PAD - ICON, width, ICON), info, "caption", "text_secondary")

    def open_selected(self):
        if self.surface.visible and self.results:
            self.open(self.results[self.selected])

    def open(self, item):
        self.hide()
        try:
            if item.category == "GlassDesk":
                from studio_bridge import execute
                execute(self.desktop, item.target)
            elif item.category == "Windows settings":
                os.startfile(item.target, cwd=str(Path.home()))
            elif app_catalog.is_app_id(item.target) or app_catalog.is_web_link(item.target):
                self.desktop.launch("custom", item.target)
            else:
                os.startfile(item.target, cwd=str(Path.home()))
        except OSError as error:
            self.desktop.status = f"Could not open {item.name}: {error}"

    def context(self, item):
        if not self.surface.visible or item not in self.results:
            return  # The panel or result disappeared while its click was queued.
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Open", command=partial(self.desktop.defer, self.open, item))
        if item.pinnable:
            menu.add_command(label="Pin to dock", command=partial(self.desktop.defer, self.pin, item))
        if item.location:
            menu.add_command(label="Open file location", command=partial(self.desktop.defer, self.location, item))
        self.desktop.dock_controller.popup(menu)

    def pin(self, item):
        self.desktop.dock_controller.pin([{"name": item.name, "path": item.target}])
        self.rebuild()

    def location(self, item):
        self.hide()
        try:
            os.startfile(item.location, cwd=str(Path.home()))
        except OSError as error:
            self.desktop.status = str(error)

    def close(self):
        self.hide()
        for worker in (self.catalog_worker, self.index_worker, self.icon_worker):
            worker.close()
        self.index.close()
        self.remove_subclass(self.edit, self.edit_callback, 1)
        if self.brush:
            n.delete(self.brush)
        self.icons.clear()
