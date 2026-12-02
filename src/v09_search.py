"""The Acrylic launcher panel and its native Unicode edit control."""

import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
from time import monotonic
import tkinter as tk

import app_catalog
import v08_native as n
import v08_shell as shell
from v09_search_model import Index, discover, recent_items, results_for


def placement(area, anchor, edge, scale, width, height):
    left, top, right, bottom = area
    ax, ay, aw, ah = anchor
    width, height, gap = round(width * scale), round(height * scale), round(8 * scale)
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
        self.surface = n.Surface("GlassDesk Search", self.paint, desktop.surface_event,
                                 activating=True, message_hook=self.message)
        self.surface.on_close = lambda: desktop.defer(self.hide)
        self.edit = n.create(0, "EDIT", "", 0x50010080, 0, 0, 1, 1, self.surface.hwnd,
                             n.P(1), n.get_module(None), None)
        if not self.edit:
            self.surface.close()
            raise C.WinError()
        send = self.send = n.bind(n.user, "SendMessageW", n.L, n.P, n.U, W.WPARAM, W.LPARAM)
        cue = C.create_unicode_buffer("Search apps, files, settings and websites")
        send(self.edit, 0x1501, 0, C.addressof(cue))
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
        self.page_size = 7

    def show(self):
        d = self.desktop
        if self.surface.visible:
            self.hide()
            return
        n.bind(n.user, "SetWindowTextW", n.BOOL, n.P, W.LPCWSTR)(self.edit, "")
        self.changed("")
        if not self.loading and monotonic() >= self.catalog_until:
            self.loading = True
            include_recent = d.cfg["search_recent"]
            self.catalog_worker.submit(lambda: (discover(), recent_items() if include_recent else []),
                                       self.catalog_ready)
        self.position()
        self.load_icons()
        if n.bind(n.user, "SetForegroundWindow", n.BOOL, n.P)(self.surface.hwnd):
            n.bind(n.user, "SetFocus", n.P, n.P)(self.edit)

    def position(self):
        d = self.desktop
        left, top, right, bottom = d.area
        scale = d.scale
        width = min(524, (right - left) / scale - 16)
        row_count = min(6, max(2, len(self.results)))
        height = min(91 + row_count * 44, (bottom - top) / scale - 16)
        self.page_size = max(1, int((height - 88) / 44))
        anchor = d.dock.position if d.dock.visible else None
        if not anchor:
            edge = d.cfg["dock_position"]
            x = left if edge == "left" else right if edge == "right" else (left + right) // 2
            y = top if edge == "top" else bottom if edge == "bottom" else (top + bottom) // 2
            anchor = x, y, 0, 0
        x, y = placement(d.area, anchor, d.cfg["dock_position"], scale, width, height)
        self.surface.place(x, y, width, height, scale, True)
        n.set_pos(self.edit, None, round(53 * scale), round(22 * scale), round((width - 77) * scale),
                  round(27 * scale), 0x14)
        self.send(self.edit, 0x30, n.font(round(21 * scale), 400, "Segoe UI"), 1)

    def hide(self):
        self.surface.hide()
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.query = ""

    def message(self, msg, wp, lp):
        if msg == 0x111 and lp == self.edit and wp >> 16 == 0x300:
            text = C.create_unicode_buffer(181)
            getter = n.bind(n.user, "GetWindowTextW", n.I, n.P, W.LPWSTR, n.I)
            getter(self.edit, text, len(text))
            self.desktop.defer(self.changed, text.value)
            return 0
        if msg == 0x133 and lp == self.edit:
            color = self.desktop.colors["field"]
            if color != self.brush_color:
                if self.brush:
                    n.delete(self.brush)
                self.brush = n.make_brush(n.rgb(color))
                self.brush_color = color
            n.set_text(wp, n.rgb(self.desktop.colors["text"]))
            n.bind(n.gdi, "SetBkColor", n.D, n.P, n.D)(wp, n.rgb(color))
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
        return self.default_edit(hwnd, msg, wp, lp)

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
        if self.pending or not self.surface.visible or len(self.query.strip()) < 2:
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

        self.index_worker.submit(lambda: self.index.query(query), ready)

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
        if self.surface.visible:
            self.position()
        self.selected = self.results.index(selected) if selected in self.results else 0
        self.navigate(0)

    def navigate(self, delta):
        self.selected = max(0, min(len(self.results) - 1, self.selected + delta))
        self.offset = max(0, min(self.selected, max(self.offset, self.selected - self.page_size + 1)))
        if self.surface.visible:
            self.load_icons()
            self.surface.redraw()

    def load_icons(self):
        for item in self.results[self.offset:self.offset + self.page_size]:
            key = item.target
            if key in self.icons or key in self.icon_jobs or item.category in ("Web", "Windows settings"):
                continue
            self.icon_jobs.add(key)

            def ready(value, key=key):
                self.icon_jobs.discard(key)
                if len(self.icons) >= 128:
                    old = self.icons.pop(next(iter(self.icons)))
                    if old:
                        shell.destroy_icon(old)
                self.icons[key] = None if isinstance(value, Exception) else value
                if self.surface.visible:
                    self.surface.redraw()

            self.icon_worker.submit(lambda key=key: shell.get_icon(key), ready,
                                    lambda handle: handle and shell.destroy_icon(handle))

    def paint(self, surface, canvas):
        d = self.desktop
        color = d.colors
        d.background(surface, canvas)
        width, height = canvas.width, canvas.height
        canvas.plate(13, 12, width - 26, 45, color["field"], 11, 255)
        canvas.text(20, 12, 28, 45, "\ue721", 19, color["accent"], 400, True, True)
        if not self.results:
            label = "Loading installed apps…" if self.loading else "No matching items"
            canvas.text(23, 70, width - 46, 34, label, 14, color["muted"])
        for i, item in enumerate(self.results[self.offset:self.offset + self.page_size], self.offset):
            y = 65 + (i - self.offset) * 44
            if i == self.selected or surface.hover == i:
                canvas.plate(13, y, width - 26, 41, color["tile"], 9, 178 if i == self.selected else 104)
            if i == self.selected:
                canvas.plate(15, y + 13, 2, 15, color["accent"], 1, 220)
            handle = self.icons.get(item.target)
            if handle:
                canvas.icon(26, y + 8, 25, handle)
            else:
                glyph = {"Web": "\ue774", "Windows settings": "\ue713"}.get(item.category, "\ue8b7")
                canvas.text(21, y, 35, 41, glyph, 17, color["muted"], 400, True, True)
            side = min(120, width * .28)
            canvas.text(63, y, width - side - 70, 41, item.name, 14, color["text"], 600)
            canvas.text(width - side - 12, y, side - 6, 41, item.category, 10, color["muted"], center=True)
            canvas.hit(13, y, width - 26, 41, lambda item=item: d.defer(self.open, item),
                       lambda item=item: d.defer(self.context, item), i)
        info = "Windows index unavailable" if not self.index_available else "↑ ↓  Navigate     Enter  Open     Esc  Close"
        canvas.text(18, height - 25, width - 36, 19, info, 10, color["muted"])

    def open_selected(self):
        if self.surface.visible and self.results:
            self.open(self.results[self.selected])

    def open(self, item):
        self.hide()
        try:
            if item.category == "Windows settings":
                os.startfile(item.target)
            elif app_catalog.is_app_id(item.target) or app_catalog.is_web_link(item.target):
                self.desktop.launch("custom", item.target)
            else:
                os.startfile(item.target)
        except OSError as error:
            self.desktop.status = f"Could not open {item.name}: {error}"

    def context(self, item):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Open", command=lambda: self.open(item))
        if item.pinnable:
            menu.add_command(label="Pin to dock", command=lambda: self.pin(item))
        if item.location:
            menu.add_command(label="Open file location", command=lambda: self.location(item))
        self.desktop.dock_controller.popup(menu)

    def pin(self, item):
        self.desktop.dock_controller.pin([{"name": item.name, "path": item.target}])
        self.rebuild()

    def location(self, item):
        self.hide()
        try:
            os.startfile(item.location)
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
        for handle in self.icons.values():
            if handle:
                shell.destroy_icon(handle)
