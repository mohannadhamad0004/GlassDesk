"""GlassDesk's Windows desktop shell. The v0.7 launchers remain available."""

import argparse
import ctypes as C
from datetime import datetime
from pathlib import Path
import queue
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
import v08_native as native
import v08_settings as settings
import window_tracker


PALETTES = {
    False: {"solid": "#151b2a", "tile": "#303c54", "text": "#f5f7ff", "muted": "#bcc9df", "rim": "#65748f"},
    True: {"solid": "#e6edf7", "tile": "#c5d4eb", "text": "#18243a", "muted": "#334868", "rim": "#8299ba"},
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
    def __init__(self, root, path, safe=False, backend=None):
        self.root, self.path, self.safe, self.backend = root, Path(path), safe, backend
        self.cfg = settings.load(path)
        if not self.path.exists():
            settings.save(self.cfg, self.path)
        self.summoned = safe or not self.cfg["on_demand"]
        self.expanded = False
        self.dock_page = 0
        self.prefs = None
        self.status = ""
        self.hotkey_registered = False
        self.layout_pending = False
        self.running = True
        self.window_list = []
        self.resolved = {}
        self.window_pending = False
        self.window_paths = None
        self.window_results = queue.SimpleQueue()
        self.native_actions = queue.SimpleQueue()
        self.clock_minute = datetime.now().replace(second=0, microsecond=0)
        if not native.gdiplus_ready():
            self.status = "GDI+ is unavailable; using the GDI text fallback."
        self.area, self.scale = native.desktop(primary=True)
        self.dock_controller = v08_dock.Dock(self)
        self.dock = self.dock_controller.surface
        self.island = native.Surface("GlassDesk Island", self.paint_island, self.surface_event)
        self.clock = native.Surface("GlassDesk Clock", self.paint_clock, self.surface_event)
        self.recovery = native.Surface("GlassDesk Recovery", self.paint_recovery, self.surface_event, self.tray_action)
        self.surfaces = [self.dock, self.dock_controller.reveal, self.dock_controller.preview,
                         self.island, self.clock, self.recovery]
        self.recovery.add_tray()
        self.recovery.on_close = lambda: self.defer(self.close)
        self.hotkeys = hotkeys.Hotkeys()
        self.hotkeys.start(self.cfg["win_tap"] and not safe, fallback=False)
        self.refresh_hotkey()
        self.layout()
        self.root.after(1000, self.tick)
        self.root.after(25, self.poll_hotkeys)
        self.root.after(60, self.poll_windows)
        self.root.after(500, self.scan_windows)
        if safe:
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

    def surface_event(self, event, surface, x, y):
        if event == "display" and not self.layout_pending:
            self.layout_pending = True
            self.defer(self.display_changed)

    def defer(self, action, *args):
        self.native_actions.put((action, args))

    def display_changed(self):
        self.layout_pending = False
        self.area, self.scale = native.desktop(primary=True)
        self.layout()

    def palette(self):
        appearance = self.cfg["appearance"]
        self.light = appearance == "Light" or (appearance == "System" and personalize("AppsUseLightTheme", False))
        self.colors = PALETTES[self.light].copy()
        contrast = high_contrast()
        if contrast:
            system = native.bind(native.user, "GetSysColor", native.D, native.I)
            for key, index in (("solid", 5), ("tile", 15), ("text", 8), ("muted", 8), ("rim", 8)):
                value = system(index)
                self.colors[key] = "#" + bytes((value & 255, value >> 8 & 255, value >> 16 & 255)).hex()
        tint = self.cfg["tint"] or TINTS[self.cfg["theme"]][self.light]
        acrylic = not self.safe and not contrast and self.cfg["material"] == "Acrylic" and personalize("EnableTransparency", True)
        intensity = round(self.cfg["intensity"] * self.cfg["opacity"] / 100)
        return acrylic, tint, intensity, self.cfg["radius"], self.light

    def layout(self):
        style = self.palette()
        for surface in self.surfaces:
            backend = self.backend or ("accent" if style[0] else "solid")
            surface.style(*style, backend=backend)
        self.place_dock()
        self.place_island()
        h = 92 if self.cfg["clock_mode"] == "expanded" else 64
        self.place(self.clock, self.cfg["widget"], 196, h,
                   "right" if self.cfg["clock_side"] == "right" else "left", "start", 22,
                   topmost=self.cfg["clock_topmost"])
        x, y = edge_position(self.area, self.scale, 44, 22, "bottom", "end", 8)
        self.recovery.place(x, y, 44, 22, self.scale, True)

    def place_island(self):
        w, h = (322, 152) if self.expanded else (240, 44)
        edge = self.cfg["island_edge"]
        inset = 82 if self.dock.visible and self.cfg["dock_position"] == edge and self.cfg["island_align"] == "center" else 12
        self.place(self.island, self.cfg["notch"], w, h, edge, self.cfg["island_align"], inset)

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
        slots = max(3, min(13, int((span - 40) // 50)))
        if len(items) + 1 > slots:
            capacity = slots - 2  # Reserve the page selector and Settings.
            pages = (len(items) + capacity - 1) // capacity
            page = self.dock_page % pages
            items = items[page * capacity:(page + 1) * capacity]
            items.append(("Next page", ("dock_page", page + 1), f"{page + 1}/{pages}"))
        return items + [("Settings", ("setup", None), "\ue713")]

    def place_dock(self):
        count = len(self.dock_items())
        edge = self.cfg["dock_position"]
        w, h = (count * 50 + 16, 62) if edge in ("top", "bottom") else (62, count * 50 + 16)
        self.dock_controller.place(w, h)

    def app_windows(self, target):
        if not target:
            return []
        if app_catalog.is_app_id(target):
            return window_tracker.matches_app_id(target[len(app_catalog.APP_PREFIX):], self.window_list)
        resolved = self.resolved.get(target, target)
        return window_tracker.matches(resolved, self.window_list)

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
        self.root.after(1500, self.scan_windows)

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
            else:
                changed = resolved != self.resolved or windows != self.window_list
                self.resolved, self.window_list = resolved, windows
                if changed and self.dock.visible:
                    self.dock.redraw()
            if self.prefs and self.prefs.winfo_exists():
                self.pref_status.set(self.status)
        self.root.after(60, self.poll_windows)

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
        self.root.after(25, self.poll_hotkeys)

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
        radius = min(self.cfg["radius"], canvas.width / 2, canvas.height / 2)
        canvas.box(1, 1, canvas.width - 1, canvas.height - 1, None, radius, self.colors["rim"])

    def button(self, canvas, x, y, w, h, label, action, surface, key=None, glyph=False, context=None):
        key = label if key is None else key
        if surface.hover == key:
            canvas.box(x, y, w, h, self.colors["tile"], 8)
        canvas.text(x + 2, y, w - 4, h, label, 19 if glyph else 13, self.colors["text"], 600, True, glyph)
        canvas.hit(x, y, w, h, lambda: self.defer(action),
                   (lambda: self.defer(context)) if context else None, key)

    def paint_island(self, surface, canvas):
        self.background(surface, canvas)
        canvas.text(16, 0, canvas.width - 76, 44, "GlassDesk   ·   " + datetime.now().strftime("%H:%M"),
                    14, self.colors["text"], 600)
        self.button(canvas, canvas.width - 74, 4, 34, 36, "−" if self.expanded else "+", self.expand, surface)
        self.button(canvas, canvas.width - 38, 4, 30, 36, "×", lambda: self.change("notch", False), surface)
        if self.expanded:
            canvas.text(16, 51, canvas.width - 32, 30, "Desktop controls", 18, self.colors["text"], 600)
            self.button(canvas, 16, 95, 100, 36, "Settings", self.open_settings, surface)
            self.button(canvas, 132, 95, 142, 36, "Hide overlays", self.toggle, surface)

    def paint_clock(self, surface, canvas):
        self.background(surface, canvas)
        now = datetime.now()
        canvas.text(14, 8, canvas.width - 28, 42,
                    clock_model.time_text(now, self.cfg["clock_format"], self.cfg["clock_seconds"]),
                    29 if not self.cfg["clock_seconds"] else 24, self.colors["text"], 600)
        if self.cfg["clock_mode"] == "expanded":
            canvas.text(14, 53, canvas.width - 28, 24, clock_model.date_text(now, self.cfg["date_format"]),
                        13, self.colors["muted"])

    def paint_recovery(self, surface, canvas):
        self.background(surface, canvas)
        self.button(canvas, 2, 1, 40, 20, "GD", self.toggle, surface, context=self.menu)

    def expand(self):
        self.expanded = not self.expanded
        self.place_island()

    def toggle(self):
        self.summoned = not self.summoned
        if self.summoned:
            self.area, self.scale = native.desktop()
        self.layout()

    def tray_action(self, context):
        self.defer(self.menu if context else self.toggle)

    def menu(self):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Hide overlays" if self.summoned else "Show overlays", command=self.toggle)
        menu.add_command(label="Settings", command=self.open_settings)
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
        if self.clock.visible:
            self.clock.redraw()
        minute = datetime.now().replace(second=0, microsecond=0)
        if minute != self.clock_minute:
            self.clock_minute = minute
            if self.dock.visible:
                self.dock.redraw()
            if self.island.visible:
                self.island.redraw()
        self.root.after(1000, self.tick)

    def change(self, key, value):
        self.cfg[key] = value
        try:
            settings.save(self.cfg, self.path)
        except OSError as exc:
            self.status = f"Settings could not be saved. {exc}"
        if key == "on_demand":
            self.summoned = not value
        if key == "overlay_hotkey":
            self.refresh_hotkey()
        if key == "win_tap":
            self.hotkeys.enabled = value and not self.safe
        self.layout()
        if self.prefs and self.prefs.winfo_exists():
            variable = self.pref_values.get(key)
            if variable is not None and variable.get() != value:
                variable.set(value)
            self.pref_status.set(self.status)

    def open_settings(self):
        if self.prefs and self.prefs.winfo_exists():
            self.prefs.deiconify()
            self.prefs.lift()
            return
        win = self.prefs = tk.Toplevel(self.root)
        win.title("GlassDesk Settings")
        win.minsize(565, 455)
        body = ttk.Frame(win, padding=(22, 14))
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="GlassDesk", font=("Segoe UI", 23, "bold")).pack(anchor="w")
        ttk.Label(body, text="Desktop overlays", font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 13))
        tabs = ttk.Notebook(body)
        tabs.pack(fill="both", expand=True)
        pages = {}
        for title in ("Appearance", "Placement", "Clock", "Recovery"):
            pages[title] = ttk.Frame(tabs, padding=16)
            tabs.add(pages[title], text=title)
        self.pref_values = {}

        def option(page, key, label, choices):
            row = ttk.Frame(pages[page])
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label).pack(side="left")
            variable = self.pref_values[key] = tk.StringVar(win, self.cfg[key])
            combo = ttk.Combobox(row, textvariable=variable, state="readonly", values=choices, width=21)
            combo.pack(side="right")
            combo.bind("<<ComboboxSelected>>", lambda _: self.change(key, variable.get()))

        def check(page, key, label):
            variable = self.pref_values[key] = tk.BooleanVar(win, self.cfg[key])
            ttk.Checkbutton(pages[page], text=label, variable=variable,
                            command=lambda: self.change(key, variable.get())).pack(anchor="w", pady=3)

        def slider(page, key, label, start, end):
            row = ttk.Frame(pages[page])
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label).pack(side="left")
            variable = self.pref_values[key] = tk.IntVar(win, self.cfg[key])
            ttk.Label(row, textvariable=variable, width=4).pack(side="right")
            ttk.Scale(row, from_=start, to=end, variable=variable,
                      command=lambda value: self.change(key, round(float(value)))).pack(side="right")

        option("Appearance", "appearance", "Color mode", ("System", "Dark", "Light"))
        option("Appearance", "theme", "Tint preset", tuple(TINTS))
        option("Appearance", "material", "Material", ("Acrylic", "Solid"))
        slider("Appearance", "intensity", "Glass intensity", 40, 95)
        slider("Appearance", "opacity", "Tint opacity", 80, 100)
        slider("Appearance", "radius", "Corner radius", 4, 40)
        tint = ttk.Frame(pages["Appearance"])
        tint.pack(fill="x", pady=4)
        ttk.Button(tint, text="Choose custom tint", command=self.choose_tint).pack(side="left")
        ttk.Button(tint, text="Use preset", command=lambda: self.change("tint", "")).pack(side="left", padx=6)
        for key, label in (("dock", "Show dock"), ("notch", "Show Dynamic Island"), ("widget", "Show widgets"),
                           ("topmost", "Keep dock and island above other windows"),
                           ("dock_autohide", "Auto-hide dock"), ("magnification", "Magnify dock icons on hover"),
                           ("builtins", "Show Browser, Files, and Terminal")):
            check("Placement", key, label)
        option("Placement", "dock_position", "Dock edge", settings.EDGES)
        ttk.Button(pages["Placement"], text="Manage dock pins", command=self.dock_controller.library).pack(anchor="w", pady=4)
        option("Placement", "island_edge", "Island edge", settings.EDGES)
        option("Placement", "island_align", "Island alignment", ("start", "center", "end"))
        option("Clock", "clock_format", "Time format", ("12", "24"))
        option("Clock", "date_format", "Date format", ("full", "short", "iso"))
        option("Clock", "clock_mode", "Clock layout", ("compact", "expanded"))
        option("Clock", "clock_side", "Side", ("left", "right"))
        check("Clock", "clock_seconds", "Show seconds")
        check("Clock", "clock_topmost", "Keep clock above other windows")
        option("Recovery", "overlay_hotkey", "Summon shortcut", tuple(settings.HOTKEYS))
        check("Recovery", "on_demand", "Start with overlays hidden")
        check("Recovery", "dismiss_on_launch", "Dismiss on app launch in on-demand mode")
        ttk.Button(pages["Recovery"], text="Show or hide overlays", command=self.toggle).pack(anchor="w", pady=8)
        ttk.Button(pages["Recovery"], text="Exit GlassDesk", command=self.close).pack(anchor="w")
        self.add_settings_tabs(tabs, pages, option, check)
        self.pref_status = tk.StringVar(win, self.status)
        ttk.Label(body, textvariable=self.pref_status, wraplength=500).pack(anchor="w", pady=(7, 0))
        win.bind("<Escape>", lambda _: win.destroy())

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
        self.hotkeys.close()
        self.dock_controller.close()
        for surface in reversed(self.surfaces):
            surface.close()
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description="GlassDesk v0.8")
    parser.add_argument("--settings", type=Path, default=settings.path())
    parser.add_argument("--safe", action="store_true")
    parser.add_argument("--experimental-backdrop", choices=("desktop", "accent", "solid"),
                        help="diagnostic-only renderer override; does not change saved preferences")
    args = parser.parse_args()
    native.enable_dpi()
    root = tk.Tk()
    root.withdraw()
    ttk.Style(root).theme_use("vista")
    Desktop(root, args.settings, args.safe, args.experimental_backdrop)
    root.mainloop()


if __name__ == "__main__":
    sys.exit(main())
