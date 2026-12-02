"""Dock rendering, pin interactions, and preview lifecycle."""

import ctypes as C
from ctypes import wintypes as W
from datetime import datetime
from pathlib import Path
from time import monotonic
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk
from urllib.parse import urlsplit

import app_catalog
import clock_model
import platform_api
import v08_native as native
import v08_shell as shell
import window_tracker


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
        self.builtins = {}
        self.surface = native.Surface("GlassDesk Dock", self.paint, self.event)
        self.surface.on_drop = self.drop
        shell.allow_drop(self.surface.hwnd, True)
        self.reveal = native.Surface("GlassDesk Dock Handle", self.paint_handle, self.handle_event)
        self.preview = native.Surface("GlassDesk Dock Previews", self.paint_previews, self.event)
        self.thumbnails = []
        self.windows = []
        self.levels = {}
        self.animation = None
        self.animation_target = None
        self.drag = None
        self.dragging = False
        self.hidden = False
        self.timer = None
        self.open_menu = None
        self.library_window = None

    @property
    def vertical(self):
        return self.desktop.cfg["dock_position"] in ("left", "right")

    def update_icons(self, paths):
        keys = {("custom", path) for path in paths}
        if self.desktop.cfg["builtins"]:
            keys.update((kind, None) for kind in ("browser", "files", "terminal"))
        self.icon_keys = keys
        for key in self.icons.keys() - keys:
            handle = self.icons.pop(key)
            if handle:
                shell.destroy_icon(handle)
        for key in keys - self.icons.keys() - self.icon_jobs:
            self.icon_jobs.add(key)
            kind, path = key

            def load(kind=kind, path=path):
                target = path if kind == "custom" else shell.builtin_path(kind)
                return target, shell.get_icon(target)

            def ready(result, key=key):
                self.icon_jobs.discard(key)
                target, handle = (None, None) if isinstance(result, Exception) else result
                if key not in self.icon_keys:
                    if handle:
                        shell.destroy_icon(handle)
                    return
                self.icons[key] = handle
                if key[0] != "custom":
                    self.builtins[key[0]] = target
                if self.surface.visible:
                    self.surface.redraw()

            self.worker.submit(load, ready, lambda result: result[1] and shell.destroy_icon(result[1]))

    def place(self, width, height):
        d = self.desktop
        cfg = d.cfg
        edge = cfg["dock_position"]
        show = cfg["dock"] and d.summoned and not d.island_controller.fullscreen
        self.update_icons([pin["path"] for pin in cfg["shortcuts"]])
        if not show:
            self.dismiss_previews()
            self.hidden = False
        if not cfg["dock_autohide"]:
            self.hidden = False
        d.place(self.surface, show and not self.hidden, width, height, edge)
        w, h = (8, 58) if self.vertical else (58, 8)
        d.place(self.reveal, show and self.hidden, w, h, edge, inset=2)
        if show and cfg["dock_autohide"] and not self.hidden:
            self.watch()

    def watch(self):
        if self.timer is None:
            self.timer = self.root.after(350, self.check_pointer)

    def check_pointer(self):
        self.timer = None
        x, y = native.cursor()
        surfaces = [surface for surface in (self.surface, self.preview) if surface.visible]
        near = (self.open_menu is not None and self.open_menu.winfo_ismapped()) or bool(self.drag) or any(
            l - 10 <= x <= l + w + 10 and t - 10 <= y <= t + h + 10
            for l, t, w, h in (surface.position for surface in surfaces))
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
        canvas.box(0, 0, canvas.width, canvas.height, self.desktop.colors["rim"], 4)

    def event(self, event, surface, x, y):
        self.desktop.surface_event(event, surface, x, y)
        if surface is not self.surface:
            return
        key = next((hit[6] for hit in self.surface.hits
                    if hit[0] <= x < hit[2] and hit[1] <= y < hit[3]), None)
        if event == "down" and key and key[0] == "custom":
            self.drag = (key[1], x, y)
        elif event == "move" and self.drag:
            started = self.dragging
            self.dragging |= max(abs(x - self.drag[1]), abs(y - self.drag[2])) >= 6
            if self.dragging != started:
                self.surface.redraw()
        elif event == "up":
            source, dragging = self.drag, self.dragging
            self.drag, self.dragging = None, False
            if dragging:
                if key and key[0] == "custom":
                    self.desktop.defer(self.reorder, source[0], key[1])
                self.surface.redraw()
                return True
        elif event == "cancel":
            self.drag, self.dragging = None, False
        if event in ("move", "leave"):
            hover = self.surface.hover if self.desktop.cfg["magnification"] else None
            if self.animation_target != hover:
                self.animation_target = hover
                if self.animation is None:
                    self.animation = True
                    self.desktop.defer(self.animate)
        if event == "context" and key is None:
            self.desktop.defer(self.controls)
            return True

    def animate(self):
        self.animation = None
        if not self.surface.visible:
            self.levels.clear()
            return
        hover = self.surface.hover
        if not self.desktop.cfg["magnification"]:
            self.levels.clear()
            self.surface.redraw()
            return
        keys = self.levels.keys() | ({hover} if hover else set())
        moving = False
        for key in keys:
            goal = float(key == hover)
            value = self.levels.get(key, 0)
            speed = self.desktop.cfg["animation_speed"]
            step = max(.07, .29 * speed / 100) if speed else 1
            next_value = goal if abs(goal - value) < .035 else value + (goal - value) * step
            moving |= next_value != goal
            if next_value:
                self.levels[key] = next_value
            else:
                self.levels.pop(key, None)
        self.surface.redraw()
        if moving:
            self.animation = self.root.after(16, self.animate)

    def paint(self, surface, canvas):
        d = self.desktop
        d.background(surface, canvas)
        for i, (name, target, glyph) in enumerate(d.dock_items()):
            x, y = (9, 9 + i * 50) if self.vertical else (9 + i * 50, 9)
            action, path = target
            source = path if action == "custom" else self.builtins.get(action)
            windows = d.app_windows(source)
            level = self.levels.get(target, 0) if d.cfg["magnification"] else 0
            if surface.hover == target or (self.dragging and self.drag and self.drag[0] == path):
                canvas.box(x, y, 44, 44, d.colors["tile"], 10)
            if action == "setup":
                hour = clock_model.time_text(datetime.now(), d.cfg["clock_format"], False)
                canvas.text(x - 2, y + 1, 48, 31, hour, 11 if d.cfg["clock_format"] == "12" else 14,
                            d.colors["text"], 600, True)
                canvas.line(x + 16, y + 34, x + 28, y + 34, d.colors["muted"])
            elif handle := self.icons.get(target):
                size = 30 + 10 * level
                canvas.icon(x + (44 - size) / 2, y + (42 - size) / 2, size, handle)
            else:
                if action == "custom":
                    glyph = "\ue774" if app_catalog.is_web_link(path) else "\ue7b8"
                canvas.text(x, y, 44, 42, glyph, 22 + 4 * level, d.colors["text"], 500, True,
                            len(glyph) == 1 and ord(glyph) > 0xE000)
            if windows:
                canvas.line(x + 19, y + 41, x + (28 if len(windows) > 1 else 25), y + 41, "#70d8c4", 2)
            canvas.hit(x, y, 44, 44,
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
        menu.add_command(label="Add apps and websites…", command=self.library)
        self.popup(menu)

    def controls(self):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label=clock_model.date_text(datetime.now(), self.desktop.cfg["date_format"]),
                         state="disabled")
        power, network = shell.system_status()
        menu.add_command(label=power, command=lambda: shell.open_setting("batterysaver"))
        menu.add_command(label=network, command=lambda: shell.open_setting("network-status"))
        volume = tk.Menu(menu, tearoff=False)
        for label, action in (("Volume up", "up"), ("Volume down", "down"), ("Mute / unmute", "mute")):
            volume.add_command(label=label, command=lambda action=action: platform_api.media(action))
        volume.add_command(label="Sound settings", command=lambda: shell.open_setting("sound"))
        menu.add_cascade(label="Volume", menu=volume)
        menu.add_separator()
        menu.add_command(label="Add apps and websites…", command=self.library)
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

    def library(self):
        if self.library_window and self.library_window.winfo_exists():
            self.library_window.lift()
            return
        window = self.library_window = tk.Toplevel(self.root)
        window.title("Add to GlassDesk")
        window.minsize(420, 335)
        body = ttk.Frame(window, padding=16)
        body.pack(fill="both", expand=True)
        search = tk.StringVar(window)
        entry = ttk.Entry(body, textvariable=search)
        entry.pack(fill="x", pady=(0, 8))
        options = tk.Listbox(body, selectmode="extended", activestyle="none", exportselection=False)
        options.pack(fill="both", expand=True)
        notice = ttk.Label(body, text="Finding installed apps…")
        notice.pack(anchor="w", pady=4)
        catalog, filtered = [], []

        def refresh(*_):
            filtered[:] = app_catalog.search(catalog, search.get())
            options.delete(0, "end")
            for item in filtered:
                options.insert("end", item["name"])

        def loaded(result):
            if window.winfo_exists():
                catalog[:] = [] if isinstance(result, Exception) else result
                notice.config(text=f"{len(catalog)} apps and shortcuts")
                refresh()

        def choose_file():
            path = filedialog.askopenfilename(parent=window, filetypes=[
                ("Applications and shortcuts", "*.exe *.lnk *.url")])
            if path and Path(path).suffix.casefold() in (".exe", ".lnk", ".url"):
                self.pin([{"name": Path(path).stem, "path": path}])

        def choose_website():
            url = simpledialog.askstring("Add a website", "Website address", parent=window)
            if url and app_catalog.is_web_link(url.strip()):
                url = url.strip()
                self.pin([{"name": urlsplit(url).hostname or "Microsoft Store", "path": url}])
            elif url:
                notice.config(text="Enter a valid http or https address.")

        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=(6, 0))
        ttk.Button(actions, text="Pin selected", command=lambda: self.pin(
            [filtered[i] for i in options.curselection()])).pack(side="left")
        ttk.Button(actions, text="Browse…", command=choose_file).pack(side="left", padx=5)
        ttk.Button(actions, text="Website…", command=choose_website).pack(side="left")
        search.trace_add("write", refresh)
        entry.focus_set()
        self.worker.submit(app_catalog.discover, loaded)

    def show_previews(self, windows):
        d = self.desktop
        self.dismiss_previews()
        left, top, right, bottom = d.area
        card = max(90, min(184, int((right - left) / d.scale) - 20))
        count = max(1, min(4, int(((right - left) / d.scale - 20) // card)))
        self.windows = windows[:count]
        width, height = card * len(self.windows) + 12, 132
        anchor_x, anchor_y, anchor_w, anchor_h = self.surface.position
        edge = d.cfg["dock_position"]
        w, h = round(width * d.scale), round(height * d.scale)
        gap = round(8 * d.scale)
        x = anchor_x + (anchor_w - w) // 2
        y = anchor_y + anchor_h + gap if edge == "top" else anchor_y - h - gap
        if self.vertical:
            x = anchor_x + anchor_w + gap if edge == "left" else anchor_x - w - gap
            y = anchor_y + (anchor_h - h) // 2
        x, y = max(left, min(right - w, x)), max(top, min(bottom - h, y))
        self.preview.place(x, y, width, height, d.scale, True)
        for i, window in enumerate(self.windows):
            if not window_tracker.same_owner(window):
                continue
            rect = W.RECT(round((10 + i * card) * d.scale), round(8 * d.scale),
                          round((i * card + card + 2) * d.scale), round(100 * d.scale))
            handle = shell.thumbnail(self.preview.hwnd, window.hwnd, rect)
            if handle:
                self.thumbnails.append(handle)
        self.watch()

    def paint_previews(self, surface, canvas):
        self.desktop.background(surface, canvas)
        if not self.windows:
            return
        card = (canvas.width - 12) / len(self.windows)
        for i, window in enumerate(self.windows):
            x = 6 + i * card
            canvas.text(x + 6, 101, card - 12, 24, window.title, 12,
                        self.desktop.colors["text"], 600)
            canvas.hit(x, 5, card, 122, lambda window=window: self.desktop.defer(self.focus, window))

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
        self.worker.close()
        for handle in self.icons.values():
            if handle:
                shell.destroy_icon(handle)
        self.icons.clear()
