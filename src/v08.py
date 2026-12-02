"""GlassDesk's Windows desktop shell. The v0.7 launchers remain available."""

import argparse
from collections import defaultdict
import ctypes as C
from datetime import datetime
from pathlib import Path
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import colorchooser, ttk
import winreg

import app_catalog
import clock_model
import config
import hotkeys
import platform_api
import v08_dock
import v08_island
import v08_native as native
import v08_settings as settings
import settings_view
import v08_startup
import v08_widgets
import v09_search
import v09_settings
import v09_taskbar
import window_tracker


PALETTES = {
    False: {"solid": "#111827", "tile": "#34415b", "text": "#f5f8ff", "muted": "#bdc9df",
            "rim": "#8a9cb9", "highlight": "#e0ecff", "accent": "#a3dbfa", "line": "#657894", "field": "#222e42"},
    True: {"solid": "#eaf0f8", "tile": "#c7d7eb", "text": "#172238", "muted": "#314763",
           "rim": "#5e7697", "highlight": "#ffffff", "accent": "#205c82", "line": "#8da1bd", "field": "#e1eaf6"},
}
TINTS = {"Midnight": ("#222c42", "#d9e6f9"), "Ocean": ("#153746", "#c5efec"),
         "Violet": ("#382b4a", "#e5dcfa")}
BUILTINS = (("Browser", "browser", "\ue774"), ("Files", "files", "\ue8b7"), ("Terminal", "terminal", "\ue756"))


def personalize(name, default):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return bool(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return default


def high_contrast():
    class Contrast(C.Structure):
        _fields_ = [("size", native.U), ("flags", native.D), ("scheme", native.P)]
    value = Contrast(C.sizeof(Contrast))
    query = native.bind(native.user, "SystemParametersInfoW", native.BOOL, native.U, native.U, native.P, native.U)
    return bool(query(0x42, value.size, C.byref(value), 0) and value.flags & 1)


def edge_position(area, scale, w, h, edge, align="center", inset=12):
    l, t, r, b = area
    width, height, margin = round(w * scale), round(h * scale), round(inset * scale)
    x = {"start": l + margin, "center": (l + r - width) // 2, "end": r - width - margin}[align]
    y = {"start": t + margin, "center": (t + b - height) // 2, "end": b - height - margin}[align]
    if edge in ("top", "bottom"):
        return x, t + margin if edge == "top" else b - height - margin
    return l + margin if edge == "left" else r - width - margin, y


class Desktop:
    def __init__(self, root, path, safe=False, backend=None, show_settings=False, edition=settings):
        self.root, self.path, self.safe, self.backend = root, Path(path), safe, backend
        self.edition = edition
        self.cfg = edition.load(path)
        if not self.path.exists():
            edition.save(self.cfg, self.path)
        self.summoned = safe or not self.cfg["on_demand"]
        self.dock_page = 0
        self.prefs = None
        self.status = ""
        self.hotkey_registered = False
        self.layout_pending = False
        self.running = True
        self.window_list = []
        self.windows_by_path = {}
        self.windows_by_app = {}
        self.resolved = {}
        self.window_pending = False
        self.window_paths = None
        self.window_results = queue.SimpleQueue()
        self.native_actions = queue.SimpleQueue()
        self.clock_minute = datetime.now().replace(second=0, microsecond=0)
        if not native.gdiplus_ready():
            self.status = "GDI+ is unavailable; using the GDI text fallback."
        self.select_display(primary=True)
        self.dock_controller = v08_dock.Dock(self)
        self.dock = self.dock_controller.surface
        self.search_panel = v09_search.SearchPanel(self) if edition is v09_settings else None
        self.taskbar = v09_taskbar.Manager() if self.search_panel else None
        self.taskbar_allowed = bool(self.taskbar and self.path.resolve() == edition.path().resolve() and not safe)
        self.emergency_registered = False
        self.island_controller = v08_island.Island(self)
        self.island = self.island_controller.surface
        self.widgets = v08_widgets.Widgets(self)
        self.recovery = native.Surface("GlassDesk Recovery", self.paint_recovery, self.surface_event, self.tray_action)
        self.surfaces = [self.dock, self.dock_controller.reveal, self.dock_controller.preview,
                         self.island, *self.widgets.surfaces.values(), self.recovery]
        if self.search_panel:
            self.surfaces.append(self.search_panel.surface)
        self.recovery.add_tray()
        self.recovery.on_close = lambda: self.defer(self.close)
        self.hotkeys = hotkeys.Hotkeys()
        self.hotkeys.start(self.cfg["win_tap"] and not safe, fallback=False)
        self.refresh_hotkey()
        self.layout(startup=True)
        if self.taskbar and self.path.resolve() == edition.path().resolve():
            if v09_taskbar.journal_path().exists():
                try:
                    v09_taskbar.restore_now(signal=safe)
                except (OSError, ValueError) as error:
                    self.status = f"Taskbar recovery: {error}"
            if self.taskbar_allowed:
                self.apply_taskbar()
        self.root.after(1000, self.tick)
        self.root.after(25, self.poll_hotkeys)
        self.root.after(500, self.scan_windows)
        if safe or show_settings:
            self.open_settings()

    def refresh_hotkey(self):
        register = native.bind(native.user, "RegisterHotKey", native.BOOL, native.P, native.I, native.U, native.U)
        unregister = native.bind(native.user, "UnregisterHotKey", native.BOOL, native.P, native.I)
        key = "Ctrl+Alt+G" if self.safe else self.cfg["overlay_hotkey"]
        if self.hotkey_registered:
            unregister(self.recovery.hwnd, 1)
        mods, code = settings.HOTKEYS[key]
        self.hotkey_registered = bool(register(self.recovery.hwnd, 1, 0x4000 | mods, code))
        self.recovery.on_hotkey = lambda: self.defer(self.toggle)
        if not self.hotkey_registered:
            self.status = f"{key} is in use. Use the tray or the screen-edge button."
        if self.search_panel:
            unregister(self.recovery.hwnd, 2)
            shortcut = v09_settings.SEARCH_HOTKEYS[self.cfg["search_hotkey"]]
            if shortcut and not self.safe and not register(self.recovery.hwnd, 2, 0x4000 | shortcut[0], shortcut[1]):
                self.status = "The search shortcut is in use. Use the dock search button or tray menu."
            if not self.emergency_registered:
                self.emergency_registered = bool(register(self.recovery.hwnd, 3, 0x4007, 0x47))
            self.recovery.hotkey_handlers = {
                2: lambda: self.defer(self.open_search),
                3: lambda: self.defer(self.restore_taskbar),
            }

    def apply_taskbar(self):
        mode = self.cfg["taskbar_mode"]
        try:
            if mode == v09_taskbar.DEFAULT:
                self.taskbar.stop()
            elif self.taskbar_allowed and self.emergency_registered:
                self.taskbar.start(mode)
            else:
                raise OSError("Taskbar modes require the standard v0.9 profile and an available recovery shortcut.")
        except (OSError, subprocess.SubprocessError) as error:
            self.status = str(error)
            return False
        return True

    def restore_taskbar(self):
        try:
            self.taskbar.stop()
            v09_taskbar.restore_now()
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            self.status = f"Taskbar recovery: {error}"
        self.change("taskbar_mode", v09_taskbar.DEFAULT, apply=False)

    def open_search(self):
        if self.search_panel:
            self.dock_controller.dismiss_previews()
            self.search_panel.show()

    def surface_event(self, event, surface, x, y):
        if event == "display" and not self.layout_pending:
            self.layout_pending = True
            self.defer(self.display_changed)

    def defer(self, action, *args):
        self.native_actions.put((action, args))

    def display_changed(self):
        self.layout_pending = False
        left, top, right, bottom = self.area
        self.select_display(point=((left + right) // 2, (top + bottom) // 2))
        self.layout()

    def select_display(self, primary=False, point=None):
        monitor = self.cfg["monitor"]
        pinned = monitor if monitor not in ("Cursor", "Primary") else None
        self.area, self.scale = native.desktop(primary or monitor == "Primary", device=pinned,
                                               point=point if monitor == "Cursor" else None)

    def palette(self):
        appearance = self.cfg["appearance"]
        self.light = appearance == "Light" or (appearance == "System" and personalize("AppsUseLightTheme", False))
        self.colors = PALETTES[self.light].copy()
        contrast = high_contrast()
        self.contrast = contrast
        if contrast:
            system = native.bind(native.user, "GetSysColor", native.D, native.I)
            for key, index in (("solid", 5), ("tile", 15), ("text", 8), ("muted", 8), ("rim", 8)):
                value = system(index)
                self.colors[key] = "#" + bytes((value & 255, value >> 8 & 255, value >> 16 & 255)).hex()
            self.colors.update(accent=self.colors["text"], highlight=self.colors["text"],
                               line=self.colors["rim"], field=self.colors["solid"])
        tint = self.cfg["tint"] or TINTS[self.cfg["theme"]][self.light]
        acrylic = not self.safe and not contrast and self.cfg["material"] != "Solid" and personalize("EnableTransparency", True)
        intensity = max(1, round(self.cfg["intensity"] * self.cfg["opacity"] / 170))
        return acrylic, tint, intensity, self.cfg["radius"], self.light

    def layout(self, startup=False):
        style = self.palette()
        material = "blur" if self.cfg["material"] == "Blur" else "accent"
        backend = self.backend or (material if style[0] else "solid")
        speed = self.cfg["animation_speed"]
        for surface in self.surfaces:
            surface_style = style
            if surface is self.dock:
                alpha = max(1, round(style[2] * (100 - self.cfg["dock_transparency"]) / 100))
                surface_style = (*style[:2], alpha, *style[3:])
            surface.style(*surface_style, backend=backend)
            surface.animation_speed = min(200, speed + 40) if startup and speed else speed
            if startup and not self.cfg["startup_animation"]:
                surface.animation_speed = 0
        self.place_dock()
        self.place_island()
        self.widgets.layout()
        self.place_recovery()
        if self.search_panel and self.search_panel.surface.visible:
            if self.island_controller.fullscreen:
                self.search_panel.hide()
            else:
                self.search_panel.position()
        if startup:
            for surface in self.surfaces:
                surface.animation_speed = speed

    def place_recovery(self):
        if self.island_controller.fullscreen:
            self.recovery.hide()
            return
        x, y = edge_position(self.area, self.scale, 44, 22, "bottom", "end", 8)
        self.recovery.place(x, y, 44, 22, self.scale, True)

    def place_island(self):
        w, h = self.island_controller.dimensions()
        edge = self.cfg["island_edge"]
        same_edge = self.dock.visible and self.cfg["dock_position"] == edge and self.cfg["island_align"] == "center"
        inset = self.cfg["dock_thickness"] + 22 if same_edge else 12
        w = min(w, max(180, round((self.area[2] - self.area[0]) / self.scale) - 2 * inset))
        self.place(self.island, self.cfg["notch"] and not self.island_controller.fullscreen,
                   w, h, edge, self.cfg["island_align"], inset)

    def place(self, surface, visible, w, h, edge, align="center", inset=12, topmost=None):
        if not visible or not self.summoned:
            surface.hide()
            return
        x, y = edge_position(self.area, self.scale, w, h, edge, align, inset)
        surface.place(x, y, w, h, self.scale, self.cfg["topmost"] if topmost is None else topmost)

    def entries(self):
        items = [(name, ("custom", path), name[:1].upper()) for name, path in
                 ((item["name"], item["path"]) for item in self.cfg["shortcuts"])]
        if self.cfg["builtins"]:
            items = [(name, (action, None), glyph) for name, action, glyph in BUILTINS] + items
        return items

    def dock_items(self):
        items = self.entries()
        left, top, right, bottom = self.area
        horizontal = self.cfg["dock_position"] in ("top", "bottom")
        span = (right - left if horizontal else bottom - top) / self.scale
        search = bool(getattr(self, "search_panel", None))
        controls = 2 if search else 1
        slots = max(controls + 2, min(13, int((span - 40) // max(50, self.cfg.get("dock_icon", 30) + self.cfg.get("dock_spacing", 12)))))
        if len(items) + controls > slots:
            capacity = slots - controls - 1
            pages = (len(items) + capacity - 1) // capacity
            page = self.dock_page % pages
            items = items[page * capacity:(page + 1) * capacity]
            items.append(("Next page", ("dock_page", page + 1), f"{page + 1}/{pages}"))
        if search:
            items.append(("Search", ("search", None), "\ue721"))
        return items + [("Settings", ("setup", None), "\ue713")]

    def place_dock(self):
        dimensions, _, _ = self.dock_controller.geometry(self.dock_items())
        self.dock_controller.place(*dimensions)

    def app_windows(self, target):
        if not target:
            return ()
        if app_catalog.is_app_id(target):
            return self.windows_by_app.get(target[len(app_catalog.APP_PREFIX):].casefold(), ())
        resolved = self.resolved.get(target, target)
        return self.windows_by_path.get(window_tracker.key(resolved), ())

    def scan_windows(self):
        if not self.running:
            return
        if not self.window_pending:
            paths = tuple(item["path"] for item in self.cfg["shortcuts"])
            resolve_paths = paths != self.window_paths
            previous = dict(self.resolved)
            self.window_paths = paths
            self.window_pending = True

            def work():
                try:
                    resolved = window_tracker.resolve_shortcuts(paths) if resolve_paths else previous
                    windows = window_tracker.enumerate_windows(app_ids=True)
                    result = resolved, windows, None
                except Exception as error:
                    result = None, None, error
                self.window_results.put(result)

            threading.Thread(target=work, daemon=True).start()
        self.root.after(1700 if self.dock.visible else 4500, self.scan_windows)

    def poll_windows(self):
        if not self.running:
            return
        try:
            resolved, windows, error = self.window_results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.window_pending = False
            if error is not None:
                self.status = f"Window tracking unavailable: {error}"
                self.window_paths = None
            else:
                changed = resolved != self.resolved or windows != self.window_list
                self.resolved, self.window_list = resolved, windows
                if changed:
                    paths, apps = defaultdict(list), defaultdict(list)
                    for window in windows:
                        paths[window_tracker.key(window.path)].append(window)
                        if window.app_id:
                            apps[window.app_id.casefold()].append(window)
                    self.windows_by_path, self.windows_by_app = paths, apps
                    if self.dock.visible:
                        self.dock.redraw()
            if self.prefs and self.prefs.winfo_exists():
                self.pref_status.set(self.status)
    def poll_hotkeys(self):
        if not self.running:
            return
        while self.running:
            try:
                action, args = self.native_actions.get_nowait()
            except queue.Empty:
                break
            action(*args)
        if not self.running:
            return
        self.poll_windows()
        if self.taskbar:
            event = self.taskbar.event()
            if event in ("emergency", "exit") or (event and event.startswith("error:")):
                if self.cfg["taskbar_mode"] != v09_taskbar.DEFAULT:
                    self.status = event[6:] if event.startswith("error:") else "Windows taskbar management stopped."
                    self.change("taskbar_mode", v09_taskbar.DEFAULT, apply=False)
        while True:
            try:
                event = self.hotkeys.events.get_nowait()
            except queue.Empty:
                break
            if event == "toggle":
                self.toggle()
            elif event == "win_unavailable":
                self.status = "Windows-key tap is unavailable. Use the configured chord or screen edge button."
            elif event == "fallback_unavailable":
                self.status = "The fallback shortcut is in use. Use the screen edge button."
        if self.prefs and self.prefs.winfo_exists():
            self.pref_status.set(self.status)
        searching = self.search_panel and self.search_panel.surface.visible
        self.root.after(25 if self.summoned or searching else 60, self.poll_hotkeys)

    def show_windows(self, action, target):
        windows = self.app_windows(target) if action == "custom" else []
        if not windows:
            return
        menu = tk.Menu(self.root, tearoff=False)
        for window in windows:
            menu.add_command(label=window.title, command=lambda window=window: self.focus_window(window))
        try:
            menu.tk_popup(*native.cursor())
        except tk.TclError:
            if self.running:
                raise
        finally:
            if self.running:
                menu.grab_release()

    def focus_window(self, window):
        if self.cfg["on_demand"] and self.cfg["dismiss_on_launch"] and self.summoned:
            self.toggle()
        if not window_tracker.activate(window):
            self.status = "Windows could not focus this window; use the native taskbar."
            if self.prefs and self.prefs.winfo_exists():
                self.pref_status.set(self.status)

    def background(self, surface, canvas):
        if surface.glass:
            canvas.box(0, 0, canvas.width, canvas.height, "#000000")
        else:
            canvas.box(0, 0, canvas.width, canvas.height, self.colors["solid"])
        outer_radius = (4 if self.cfg["radius"] < 15 else 8) if surface.glass else self.cfg["radius"]
        radius = min(outer_radius, (canvas.width - 2) / 2, (canvas.height - 2) / 2)
        if self.contrast:
            canvas.box(1, 1, canvas.width - 2, canvas.height - 2, None, radius, self.colors["rim"])
        else:
            canvas.glass_rim(radius, self.colors["highlight"], self.colors["rim"])

    def button(self, canvas, x, y, w, h, label, action, surface, key=None, glyph=False, context=None):
        key = label if key is None else key
        if surface.hover == key:
            canvas.plate(x + 1, y + 1, w - 2, h - 2, self.colors["tile"], 8, 180)
        canvas.text(x + 2, y, w - 4, h, label, 19 if glyph else 13, self.colors["text"], 600, True, glyph)
        canvas.hit(x, y, w, h, lambda: self.defer(action),
                   (lambda: self.defer(context)) if context else None, key)

    def paint_recovery(self, surface, canvas):
        self.background(surface, canvas)
        self.button(canvas, 2, 1, 40, 20, "GD", self.toggle, surface, context=self.menu)

    def toggle(self):
        self.summoned = not self.summoned
        if not self.summoned and self.search_panel:
            self.search_panel.hide()
        if self.summoned:
            self.select_display()
            self.island_controller.fullscreen = self.cfg["suppress_fullscreen"] and native.fullscreen_on(self.area)
        self.layout()

    def tray_action(self, context):
        self.defer(self.menu if context else self.toggle)

    def menu(self):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Hide overlays" if self.summoned else "Show overlays", command=self.toggle)
        menu.add_command(label="Settings", command=self.open_settings)
        if self.search_panel:
            menu.add_command(label="Search", command=self.open_search)
            menu.add_command(label="Restore Windows taskbar", command=self.restore_taskbar)
        menu.add_separator()
        for key, label in (("dock", "Dock"), ("notch", "Dynamic Island"), ("widget", "Widgets")):
            menu.add_command(label=("Hide " if self.cfg[key] else "Show ") + label,
                             command=lambda key=key: self.change(key, not self.cfg[key]))
        menu.add_command(label="Exit GlassDesk", command=self.close)
        try:
            menu.tk_popup(*native.cursor())
        finally:
            menu.grab_release()
            self.root.after(10000, lambda: menu.destroy() if not menu.winfo_ismapped() else None)

    def launch(self, action, target=None, new=False):
        if action == "search":
            self.open_search()
            return
        if action == "dock_page":
            self.dock_page = target
            self.place_dock()
            return
        if action == "setup":
            self.open_settings()
            return
        if action == "custom" and not new:
            windows = self.app_windows(target)
            if len(windows) == 1:
                self.focus_window(windows[0])
                return
            if len(windows) > 1:
                self.show_windows(action, target)
                return
        try:
            platform_api.launch(action, target)
            if self.cfg["on_demand"] and self.cfg["dismiss_on_launch"] and self.summoned:
                self.toggle()
        except (OSError, ValueError) as exc:
            self.status = str(exc)
            self.open_settings()

    def tick(self):
        minute = datetime.now().replace(second=0, microsecond=0)
        self.widgets.tick(minute != self.clock_minute)
        if minute != self.clock_minute:
            self.clock_minute = minute
            if self.dock.visible:
                self.dock.redraw()
            if self.island.visible:
                self.island.redraw()
        self.root.after(1000, self.tick)

    def change(self, key, value, *, apply=True):
        self.cfg[key] = value
        if key == "taskbar_mode" and apply and not self.apply_taskbar():
            value = self.cfg[key] = v09_taskbar.DEFAULT
        try:
            self.edition.save(self.cfg, self.path)
        except OSError as exc:
            self.status = f"Settings could not be saved. {exc}"
        if key == "on_demand":
            self.summoned = not value
        if key in ("overlay_hotkey", "search_hotkey"):
            self.refresh_hotkey()
        if self.search_panel and key in ("search_recent", "search_web"):
            if key == "search_recent":
                self.search_panel.catalog_until = 0
            self.search_panel.rebuild()
        if key == "win_tap":
            enabled = value and not self.safe
            if enabled and not self.hotkeys.thread:
                self.hotkeys.start(True, fallback=False)
            else:
                self.hotkeys.enabled = enabled
        if key == "monitor":
            self.select_display()
        if key in ("monitor", "suppress_fullscreen"):
            self.island_controller.fullscreen = self.cfg["suppress_fullscreen"] and native.fullscreen_on(self.area)
        self.layout()
        if self.prefs and self.prefs.winfo_exists():
            variable = self.pref_values.get(key)
            if variable is not None and variable.get() != value:
                variable.set(value)
            self.pref_status.set(self.status)
            if key == "appearance":
                self.style_settings()
            self.paint_appearance_preview()

    def open_settings(self):
        if self.prefs and self.prefs.winfo_exists():
            self.prefs.deiconify()
            self.prefs.lift()
            return
        win = self.prefs = tk.Toplevel(self.root)
        win.title("GlassDesk Settings")
        win.minsize(685, 420)
        win.geometry("830x635")
        self.settings_pages = view = settings_view.SettingsPages(win, bool(self.search_panel))
        self.style_settings()
        win.bind("<Map>", lambda e: settings_view.titlebar(win, self.light) if e.widget is win else None, add="+")
        pages = {}
        def card(section, heading):
            pages[section] = view.card(section, heading)

        self.pref_values = {}

        def option(page, key, label, choices):
            row = ttk.Frame(pages[page], style="Card.TFrame")
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, style="Card.TLabel").pack(side="left")
            variable = self.pref_values[key] = tk.StringVar(win, self.cfg[key])
            if len(choices) <= 4 and sum(map(len, choices)) <= 26:
                group = ttk.Frame(row, style="Card.TFrame")
                group.pack(side="right")
                for item in choices:
                    ttk.Radiobutton(group, text=item.title() if item.islower() else item, value=item,
                                    variable=variable, style="Segment.Toolbutton",
                                    command=lambda: self.change(key, variable.get())).pack(side="left", padx=1)
                return
            combo = ttk.Combobox(row, textvariable=variable, state="readonly", values=choices,
                                 width=max(21, min(32, max(map(len, choices)))))
            combo.pack(side="right")
            combo.bind("<<ComboboxSelected>>", lambda _: self.change(key, variable.get()))

        def check(page, key, label):
            variable = self.pref_values[key] = tk.BooleanVar(win, self.cfg[key])
            ttk.Checkbutton(pages[page], text=label, variable=variable, style="Switch.TCheckbutton",
                            command=lambda: self.change(key, variable.get())).pack(fill="x", pady=1)

        def slider(page, key, label, start, end):
            row = ttk.Frame(pages[page], style="Card.TFrame")
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, style="Card.TLabel").pack(side="left")
            variable = self.pref_values[key] = tk.IntVar(win, self.cfg[key])
            ttk.Label(row, textvariable=variable, width=4, style="Card.TLabel", anchor="e").pack(side="right")
            timer = None
            def adjust(value):
                nonlocal timer
                if timer:
                    win.after_cancel(timer)
                value = round(float(value))
                timer = self.root.after(36, lambda: self.change(key, value) if self.running else None)
            ttk.Scale(row, from_=start, to=end, variable=variable,
                      style="GlassDesk.Horizontal.TScale", length=148,
                      command=adjust).pack(side="right", padx=(0, 6))

        self.appearance_preview = tk.Canvas(view.pages["Appearance"], height=90, highlightthickness=0)
        self.appearance_preview.pack(fill="x", pady=(0, 9))
        self.appearance_preview.bind("<Configure>", lambda _: self.paint_appearance_preview())
        card("Appearance", "Glass surface")
        option("Appearance", "material", "Backdrop", ("Acrylic", "Blur", "Solid"))
        slider("Appearance", "opacity", "Tint opacity  (%)", 10, 100)
        slider("Appearance", "intensity", "Tint strength", 40, 95)
        slider("Appearance", "radius", "Corner radius", 4, 40)
        card("Appearance", "Color & motion")
        option("Appearance", "appearance", "Color mode", ("System", "Dark", "Light"))
        option("Appearance", "theme", "Palette", tuple(TINTS))
        tint = ttk.Frame(pages["Appearance"], style="Card.TFrame")
        tint.pack(fill="x", pady=4)
        ttk.Button(tint, style="Action.TButton", text="Custom tint…", command=self.choose_tint).pack(side="left")
        ttk.Button(tint, style="Action.TButton", text="Use preset", command=lambda: self.change("tint", "")).pack(side="left", padx=6)
        slider("Appearance", "animation_speed", "Animation speed  (%)", 0, 200)
        card("Placement", "Dock dimensions")
        slider("Placement", "dock_thickness", "Dock thickness", 44, 86)
        slider("Placement", "dock_icon", "Icon size", 20, 48)
        slider("Placement", "dock_spacing", "Icon spacing", 4, 26)
        slider("Placement", "dock_transparency", "Extra transparency  (%)", 0, 90)
        card("Placement", "Visibility & position")
        for key, label in (("dock", "Show dock"), ("notch", "Show Dynamic Island"),
                           ("topmost", "Keep dock and island above other windows"),
                           ("dock_autohide", "Auto-hide dock"), ("magnification", "Magnify dock icons on hover"),
                           ("builtins", "Show Browser, Files, and Terminal")):
            check("Placement", key, label)
        option("Placement", "dock_position", "Dock edge", settings.EDGES)
        ttk.Button(pages["Placement"], style="Action.TButton", text="Manage dock pins", command=self.dock_controller.library).pack(anchor="w", pady=4)
        ttk.Button(pages["Placement"], style="Action.TButton", text="Review similar pins…", command=self.dock_controller.review_pins).pack(anchor="w")
        option("Placement", "island_edge", "Island edge", settings.EDGES)
        option("Placement", "island_align", "Island alignment", ("start", "center", "end"))
        displays = tuple(native.display_handles())
        if self.cfg["monitor"] not in ("Primary", "Cursor", *displays):
            displays += (self.cfg["monitor"],)
        option("Placement", "monitor", "Display", ("Cursor", "Primary", *displays))
        check("Placement", "suppress_fullscreen", "Hide overlays over fullscreen apps")
        check("Placement", "media_enabled", "Show Windows media in the island and widgets")
        card("Widgets", "Workspace")
        check("Widgets", "widget", "Show widgets")
        check("Widgets", "widgets_locked", "Lock widget positions and sizes")
        self.widget_checks = {}
        ttk.Button(pages["Widgets"], style="Action.TButton", text="Reset widget positions", command=self.reset_widgets).pack(anchor="w", pady=5)
        card("Widgets", "Your widgets")
        for name in settings.WIDGETS:
            row = ttk.Frame(pages["Widgets"], style="Card.TFrame")
            row.pack(fill="x", pady=3)
            miniature = tk.Canvas(row, width=72, height=39, highlightthickness=0)
            miniature.pack(side="left", padx=(0, 12))
            view.previews.append((miniature, name))
            settings_view.miniature(miniature, name, self.colors)
            variable = self.widget_checks[name] = tk.BooleanVar(win, self.widgets.shown(name))
            ttk.Checkbutton(row, text=name, style="Switch.TCheckbutton", variable=variable,
                            command=lambda n=name, v=variable: self.widgets.change_widget(n, show=v.get())
                            ).pack(side="left", fill="x", expand=True)
            ttk.Button(row, style="Action.TButton", text="Size…", command=lambda n=name: self.widget_size(n)).pack(side="right", padx=(8, 0))
        card("Clock", "Time & calendar")
        option("Clock", "clock_face", "Clock face", ("digital", "analog"))
        option("Clock", "clock_format", "Time format", ("12", "24"))
        option("Clock", "date_format", "Date format", ("full", "short", "iso"))
        option("Clock", "clock_mode", "Clock layout", ("compact", "expanded"))
        option("Clock", "clock_side", "Side", ("left", "right"))
        check("Clock", "clock_seconds", "Show seconds")
        check("Clock", "clock_topmost", "Keep clock above other windows")
        check("Clock", "week_sunday", "Start the calendar week on Sunday")
        recovery = "Startup & Recovery"
        card(recovery, "Startup & shortcuts")
        option(recovery, "overlay_hotkey", "Summon shortcut", tuple(settings.HOTKEYS))
        check(recovery, "on_demand", "Start with overlays hidden")
        check(recovery, "win_tap", "Standalone Windows key shows or hides overlays")
        check(recovery, "dismiss_on_launch", "Dismiss on app launch in on-demand mode")
        check(recovery, "startup_animation", "Animate overlays at startup")
        self.startup_var = tk.BooleanVar(win)
        self.startup_button = ttk.Checkbutton(pages[recovery], text="Start GlassDesk when I sign in",
                                              style="Switch.TCheckbutton", variable=self.startup_var, command=self.change_startup)
        self.startup_button.pack(fill="x", pady=3)
        self.startup_button.state(("disabled",))
        if self.path.resolve() == self.edition.path().resolve() and not self.safe:
            self.update_startup("read")
        card(recovery, "Recovery")
        ttk.Button(pages[recovery], style="Action.TButton", text="Reset appearance…", command=self.reset_appearance).pack(anchor="w")
        ttk.Button(pages[recovery], style="Action.TButton", text="Show or hide overlays", command=self.toggle).pack(anchor="w", pady=8)
        ttk.Button(pages[recovery], style="Action.TButton", text="Exit GlassDesk", command=self.close).pack(anchor="w")
        if self.search_panel:
            page = "Search & Taskbar"
            card(page, "Native taskbar")
            option(page, "taskbar_mode", "Windows taskbar",
                   v09_taskbar.MODES if self.taskbar_allowed else (v09_taskbar.DEFAULT,))
            ttk.Button(pages[page], style="Action.TButton", text="Restore Windows taskbar  ·  Ctrl+Alt+Shift+G",
                       command=self.restore_taskbar).pack(anchor="w", pady=(4, 12))
            card(page, "Universal search")
            option(page, "search_hotkey", "Search shortcut", tuple(v09_settings.SEARCH_HOTKEYS))
            check(page, "search_recent", "Include recent items")
            check(page, "search_web", "Offer web search")
        self.pref_status = tk.StringVar(win, self.status)
        ttk.Label(win, textvariable=self.pref_status, wraplength=620).pack(anchor="w", padx=16)
        win.bind("<Escape>", lambda _: win.destroy())

    def paint_appearance_preview(self):
        preview = self.appearance_preview
        if not preview.winfo_exists():
            return
        acrylic, tint, intensity, radius, _ = self.palette()
        settings_view.paint_preview(preview, self.colors, tint, intensity, radius, acrylic,
                                    self.cfg["material"])

    def widget_size(self, name):
        from tkinter import simpledialog
        current = self.widgets.geometry(name)
        value = simpledialog.askstring(name, "Width × height (DIP)", parent=self.prefs,
                                       initialvalue=f"{current['w']} × {current['h']}")
        if value:
            try:
                w, h = (int(n.strip()) for n in value.lower().replace("×", "x").split("x"))
                if not (156 <= w <= 480 and 100 <= h <= 420):
                    raise ValueError
            except ValueError:
                self.pref_status.set("Enter a width of 156–480 and height of 100–420.")
                return
            self.widgets.change_widget(name, w=w, h=h)

    def reset_appearance(self):
        from tkinter import messagebox
        if messagebox.askyesno("Reset appearance", "Restore the default glass, colors and dock dimensions?",
                               parent=self.prefs):
            for key in ("appearance", "material", "intensity", "opacity", "radius", "theme", "tint",
                        "dock_thickness", "dock_icon", "dock_spacing", "dock_transparency"):
                self.change(key, self.edition.normalize({})[key])

    def style_settings(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        colors = self.colors
        background, foreground = colors["solid"], colors["text"]
        style.configure(".", font=("Segoe UI", 10), background=background, foreground=foreground,
                        fieldbackground=colors["field"], bordercolor=colors["line"],
                        lightcolor=background, darkcolor=background, troughcolor=colors["field"],
                        arrowcolor=foreground)
        style.configure("TButton", padding=(12, 7), background=colors["tile"], borderwidth=1)
        style.map("TButton", background=[("active", colors["field"])])
        style.configure("Section.TButton", anchor="w", padding=(11, 9), background=background, borderwidth=0,
                        bordercolor=background)
        style.map("Section.TButton", background=[("selected", colors["tile"]), ("active", colors["field"])],
                  foreground=[("selected", foreground), ("!selected", colors["muted"])])
        style.configure("GlassDesk.TNotebook", tabmargins=0, borderwidth=1)
        style.layout("GlassDesk.TNotebook.Tab", [])
        style.configure("TCheckbutton", indicatorbackground=colors["field"], indicatorforeground=colors["accent"])
        self.style_slider(style)
        settings_view.theme(self, style)
        style.map("TCombobox", fieldbackground=[("readonly", colors["tile"])],
                  foreground=[("readonly", foreground)])
        style.map("TCheckbutton", background=[("active", colors["tile"])])
        self.prefs.configure(background=background)

    def style_slider(self, style):
        if not hasattr(self, "slider_images"):
            track, thumb = (tk.PhotoImage(master=self.root, width=14, height=14) for _ in range(2))
            self.slider_images = track, thumb
            style.element_create("GlassDesk.Scale.trough", "image", track, sticky="ew", border=0)
            style.element_create("GlassDesk.Scale.slider", "image", thumb, sticky="", border=0)
            style.layout("GlassDesk.Horizontal.TScale", [
                ("GlassDesk.Scale.trough", {"sticky": "ew", "children": [
                    ("GlassDesk.Scale.slider", {"side": "left", "sticky": ""}),
                ]}),
            ])
        track, thumb = self.slider_images
        track.put(self.colors["line"], to=(0, 6, 14, 8))
        for row in range(2, 12):
            span = int((25 - (row - 6.5) ** 2) ** .5)
            thumb.put(self.colors["accent"], to=(7 - span, row, 7 + span, row + 1))

    def sync_widget_controls(self):
        if self.prefs and self.prefs.winfo_exists():
            for name, value in self.widget_checks.items():
                value.set(self.widgets.shown(name))

    def reset_widgets(self):
        self.change("widget_layout", {key: {"show": self.widgets.shown(key)} for key in settings.WIDGETS})
        self.sync_widget_controls()

    def update_startup(self, mode):
        button, variable = self.startup_button, self.startup_var
        button.state(("disabled",))

        def received(result):
            if not button.winfo_exists():
                return
            if isinstance(result, Exception):
                self.status = str(result)
                self.pref_status.set(self.status)
                if mode != "read":
                    self.update_startup("read")
                return
            variable.set(result)
            button.state(("!disabled",))

        self.dock_controller.worker.submit(lambda: v08_startup.shortcut(
            mode, edition="09" if self.search_panel else "08"), received)

    def change_startup(self):
        self.update_startup("enable" if self.startup_var.get() else "disable")

    def add_settings_tabs(self, tabs, pages, option, check):
        pass

    def choose_tint(self):
        _, chosen = colorchooser.askcolor(parent=self.prefs, initialcolor=self.cfg["tint"] or TINTS[self.cfg["theme"]][self.light])
        if chosen:
            self.change("tint", chosen)

    def close(self):
        if not self.running:
            return
        self.running = False
        if self.taskbar:
            try:
                self.taskbar.stop()
            except (OSError, subprocess.SubprocessError):
                pass  # EOF was sent. The separate recovery launcher can retry a retained journal.
        if self.search_panel:
            self.search_panel.close()
        self.hotkeys.close()
        self.dock_controller.close()
        self.island_controller.close()
        for surface in reversed(self.surfaces):
            surface.close()
        self.root.destroy()


def main(edition=settings, version="0.8"):
    parser = argparse.ArgumentParser(description=f"GlassDesk v{version}")
    parser.add_argument("--settings", type=Path, default=edition.path())
    parser.add_argument("--safe", action="store_true")
    parser.add_argument("--show-settings", action="store_true", help="open Settings on launch")
    parser.add_argument("--experimental-backdrop", choices=("desktop", "accent", "solid"),
                        help="diagnostic-only renderer override; does not change saved preferences")
    args = parser.parse_args()
    native.enable_dpi()
    root = tk.Tk()
    root.withdraw()
    ttk.Style(root).theme_use("vista")
    Desktop(root, args.settings, args.safe, args.experimental_backdrop, args.show_settings, edition)
    root.mainloop()


if __name__ == "__main__":
    sys.exit(main())
