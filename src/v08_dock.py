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


THICKNESS = 54


def geometry(items, vertical, thickness=THICKNESS, icon=30, spacing=12):
    """Size and hit rectangles share one layout at every orientation."""
    offset = 7
    rectangles = []
    divider = None
    for _, (action, _), _ in items:
        if action in ("search", "setup") and divider is None and rectangles:
            divider = offset + 4
            offset += 8
        length = icon + spacing if vertical or action != "setup" else max(66, icon + spacing)
        rectangles.append((5, offset, thickness - 10, length) if vertical
                          else (offset, 5, length, thickness - 10))
        offset += length
    size = (thickness, offset + 7) if vertical else (offset + 7, thickness)
    return size, rectangles, divider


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
        self.last_frame = 0
        self.drag = None
        self.dragging = False
        self.hidden = False
        self.timer = None
        self.open_menu = None
        self.library_window = None

    @property
    def vertical(self):
        return self.desktop.cfg["dock_position"] in ("left", "right")

    def geometry(self, items):
        cfg = self.desktop.cfg
        return geometry(items, self.vertical, cfg["dock_thickness"], cfg["dock_icon"], cfg["dock_spacing"])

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
        search = self.desktop.search_panel
        near = (bool(search and search.surface.visible) or
                (self.open_menu is not None and self.open_menu.winfo_ismapped()) or bool(self.drag) or any(
            l - 10 <= x <= l + w + 10 and t - 10 <= y <= t + h + 10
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
                    self.last_frame = monotonic() - .016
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
        now = monotonic()
        delta = max(.001, min(.080, now - self.last_frame))
        self.last_frame = now
        speed = self.desktop.cfg["animation_speed"]
        step = 1 - .72 ** (delta * 60 * speed / 100) if speed else 1
        moving = False
        for key in keys:
            goal = float(key == hover)
            value = self.levels.get(key, 0)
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
        items = d.dock_items()
        _, rectangles, divider = self.geometry(items)
        if divider is not None:
            if self.vertical:
                canvas.plate(16, divider, 22, 1.2, d.colors["line"], .6, 135)
            else:
                canvas.plate(divider, 17, 1.2, 20, d.colors["line"], .6, 135)
        for (name, target, glyph), (x, y, w, h) in zip(items, rectangles):
            action, path = target
            source = path if action == "custom" else self.builtins.get(action)
            windows = d.app_windows(source)
            level = self.levels.get(target, 0) if d.cfg["magnification"] else 0
            if surface.hover == target or (self.dragging and self.drag and self.drag[0] == path):
                canvas.plate(x + 2, y + 2, w - 4, h - 4, d.colors["tile"], 11, 160)
            if action == "setup":
                now = datetime.now()
                hour = clock_model.time_text(now, d.cfg["clock_format"], False)
                canvas.text(x, y + h / 2 - 18, w, 22, hour, 11 if self.vertical or d.cfg["clock_format"] == "12" else 14,
                            d.colors["text"], 600, True)
                canvas.text(x, y + h / 2 + 3, w, 13, now.strftime("%d %b"), 9, d.colors["muted"], center=True)
            elif action == "search":
                side = min(w, h) - 9
                canvas.plate(x + (w - side) / 2, y + (h - side) / 2, side, side,
                             d.colors["field"], side / 2, 100 + round(70 * level))
                canvas.text(x, y - 1, w, h, glyph, 16 + level, d.colors["text"], 500, True, True)
            elif handle := self.icons.get(target):
                size = min(d.cfg["dock_icon"] + 7 * level, h - 3, w - 2)
                canvas.icon(x + (w - size) / 2, y + (h - size) / 2 - 1 - 2 * level, size, handle)
            else:
                if action == "custom":
                    glyph = "\ue774" if app_catalog.is_web_link(path) else "\ue7b8"
                canvas.text(x, y - 1, w, h - 1, glyph, 19 + 3 * level, d.colors["text"], 500, True,
                            len(glyph) == 1 and ord(glyph) > 0xE000)
            if windows:
                length = 13 if len(windows) > 1 else 7
                if self.vertical:
                    canvas.plate(x + 1, y + (h - length) / 2, 2.6, length, d.colors["accent"], 1.3, 235)
                else:
                    canvas.plate(x + (w - length) / 2, y + h - 2, length, 2.6, d.colors["accent"], 1.3, 235)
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
        menu.configure(font=("Segoe UI", 10), background=colors["solid"], foreground=colors["text"],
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

    def review_pins(self):
        from tkinter import messagebox
        d = self.desktop
        groups = {}
        for action, target in self.builtins.items():
            if d.cfg["builtins"] and target:
                groups.setdefault(window_tracker.key(target), []).append((action.title(), None))
        for pin in d.cfg["shortcuts"]:
            path = pin["path"]
            key = window_tracker.key(d.resolved.get(path, path))
            groups.setdefault(key, []).append((pin["name"], path))
        similar = [group for group in groups.values() if len(group) > 1]
        if not similar:
            messagebox.showinfo("Review similar pins", "No pins with a matching application target were found.",
                                parent=d.prefs)
            return
        window = tk.Toplevel(d.prefs)
        window.title("Review similar pins")
        panel = ttk.Frame(window, padding=16)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Select the pins to remove. Shortcuts can open different profiles or arguments.",
                  wraplength=440).pack(anchor="w")
        listing = tk.Listbox(panel, width=66, height=12, selectmode="multiple", exportselection=False)
        listing.pack(fill="both", expand=True, pady=8)
        choices = []
        for group in similar:
            for name, path in group:
                listing.insert("end", f"{name}   ·   {path or 'Built-in control'}")
                choices.append((group, path))
        def remove():
            paths = {choices[i][1] for i in listing.curselection()} - {None}
            if not paths:
                return
            if any(all(path in paths for _, path in group) for group in similar):
                messagebox.showinfo("Review similar pins", "Keep at least one entry for each application.", parent=window)
                return
            if messagebox.askyesno("Remove selected pins", f"Remove {len(paths)} selected pin(s) from the dock?",
                                   parent=window):
                d.change("shortcuts", [pin for pin in d.cfg["shortcuts"] if pin["path"] not in paths])
                window.destroy()
        ttk.Button(panel, text="Remove selected…", command=remove).pack(anchor="e")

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
