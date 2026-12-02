"""Scrollable settings pages and their themed Tk controls."""

import ctypes
import tkinter as tk
from tkinter import ttk

import v08_native as native


SECTIONS = (
    ("Appearance", "\ue771"), ("Placement", "\ue91b"), ("Widgets", "\ueca5"),
    ("Clock", "\ue823"), ("Startup & Recovery", "\ue7ba"), ("Search & Taskbar", "\ue721"),
)


def titlebar(window, light):
    hwnd = native.bind(native.user, "GetAncestor", native.P, native.P, native.U)(window.winfo_id(), 2)
    if hwnd:
        native.dwm_attr(hwnd, 20, ctypes.byref(native.I(not light)), 4)
        caption, text = ("#eaf0f8", "#172238") if light else ("#111827", "#f5f8ff")
        native.dwm_attr(hwnd, 35, ctypes.byref(native.D(native.rgb(caption))), 4)
        native.dwm_attr(hwnd, 36, ctypes.byref(native.D(native.rgb(text))), 4)


class SettingsPages:
    def __init__(self, window, search):
        self.window = window
        self.body = ttk.Frame(window)
        self.body.pack(fill="both", expand=True)
        sidebar = ttk.Frame(self.body, padding=(12, 19))
        sidebar.pack(side="left", fill="y")
        ttk.Label(sidebar, text="GlassDesk", font=("Segoe UI Variable Display", 20, "bold")).pack(
            anchor="w", padx=7, pady=(0, 22))
        self.viewport = tk.Canvas(self.body, highlightthickness=0, borderwidth=0)
        bar = ttk.Scrollbar(self.body, command=self.viewport.yview)

        bar.pack(side="right", fill="y")
        self.viewport.pack(side="right", fill="both", expand=True)
        self.viewport.configure(yscrollcommand=bar.set, yscrollincrement=18)
        self.content = ttk.Frame(self.viewport, padding=(17, 16, 17, 12))
        self.slot = self.viewport.create_window(0, 0, anchor="nw", window=self.content)
        self.viewport.bind("<Configure>", lambda e: self.viewport.itemconfigure(self.slot, width=e.width))
        self.content.bind("<Configure>", lambda _: self.viewport.configure(scrollregion=self.viewport.bbox("all")))
        window.bind("<MouseWheel>", self.wheel, add="+")
        window.bind("<Prior>", lambda _: self.viewport.yview_scroll(-1, "pages"))
        window.bind("<Next>", lambda _: self.viewport.yview_scroll(1, "pages"))
        self.pages, self.buttons = {}, {}
        self.active = None
        self.previews = []
        for name, glyph in SECTIONS if search else SECTIONS[:-1]:
            page = self.pages[name] = ttk.Frame(self.content)
            title = {"Placement": "Dock & Island", "Widgets": "Widget gallery"}.get(name, name)
            ttk.Label(page, text=title, font=("Segoe UI Variable Display", 19, "bold")).pack(
                anchor="w", pady=(0, 10))
            row = ttk.Frame(sidebar, style="Nav.TFrame")
            row.pack(fill="x", pady=2)
            icon = ttk.Label(row, text=glyph, font=("Segoe MDL2 Assets", 12), style="Nav.TLabel")
            icon.pack(side="left", padx=(10, 0))
            button = ttk.Button(row, text=title, style="Section.TButton", command=lambda n=name: self.select(n))
            button.pack(side="left", fill="x", expand=True)
            icon.bind("<Button-1>", lambda _, n=name: self.select(n))
            self.buttons[name] = (row, icon, button)
        self.select("Appearance")

    def wheel(self, event):
        if self.viewport.yview() != (0.0, 1.0):
            self.viewport.yview_scroll(-int(event.delta / 120) * 3, "units")

    def select(self, name):
        if self.active:
            self.pages[self.active].pack_forget()
        self.active = name
        for key, (row, icon, button) in self.buttons.items():
            prefix = "Selected" if key == name else "Nav"
            row.configure(style=prefix + ".TFrame")
            icon.configure(style=prefix + ".TLabel")
            button.state(("selected",) if key == name else ("!selected",))
        self.pages[name].pack(fill="both", expand=True)
        self.viewport.yview_moveto(0)

    def card(self, section, title):
        card = ttk.Frame(self.pages[section], padding=(14, 10), style="Panel.TFrame")
        card.pack(fill="x", pady=(0, 8))
        ttk.Label(card, text=title, style="CardHeading.TLabel").pack(anchor="w", pady=(0, 5))
        return card


def toggle_image(master, active):
    image = tk.PhotoImage(master=master, width=36, height=20)
    paint_toggle(image, active, "#81c8ed", "#63728b")
    return image


def paint_toggle(image, active, accent, off):
    image.blank()
    for y in range(1, 19):
        dx = int(max(0, 9 ** 2 - (y - 9.5) ** 2) ** .5)
        image.put(accent if active else off, to=(10 - dx, y, 26 + dx, y + 1))
    for y in range(3, 17):
        dx = int(max(0, 7 ** 2 - (y - 9.5) ** 2) ** .5)
        center = 25 if active else 11
        image.put("#192637" if active else "#ffffff", to=(center - dx, y, center + dx + 1, y + 1))


def rounded_skin(image, color, surround, radius):
    import math
    edge = image.width()
    image.put(surround, to=(0, 0, edge, edge))
    for y in range(edge):
        dy = max(0, radius - y - .5, y + .5 - (edge - radius))
        start = max(0, round(radius - math.sqrt(max(0, radius ** 2 - dy ** 2))))
        image.put(color, to=(start, y, edge - start, y + 1))


def theme(desktop, style):
    c = desktop.colors
    for prefix, background in (("Card", c["field"]), ("Nav", c["solid"]), ("Selected", c["tile"])):
        style.configure(prefix + ".TFrame", background=background)
        style.configure(prefix + ".TLabel", background=background,
                        foreground=c["accent"] if prefix == "Selected" else c["text"])
    style.configure("CardHeading.TLabel", font=("Segoe UI Semibold", 11),
                    background=c["field"], foreground=c["accent"])
    style.configure("Segment.Toolbutton", padding=(9, 4), borderwidth=0, background=c["solid"])
    style.map("Segment.Toolbutton", background=[("selected", c["tile"]), ("active", c["line"])],
              foreground=[("selected", c["accent"])])
    style.configure("GlassDesk.Horizontal.TScale", background=c["field"])
    style.configure("Vertical.TScrollbar", background=c["tile"], troughcolor=c["solid"],
                    bordercolor=c["solid"], arrowsize=8, gripcount=0, relief="flat")
    style.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"sticky": "nswe", "expand": True})]})])
    if not hasattr(desktop, "control_skins"):
        desktop.control_skins = [tk.PhotoImage(master=desktop.root, width=size, height=size) for size in (96, 32, 32)]
        card, button, hover = desktop.control_skins
        style.element_create("GlassDesk.card", "image", card, border=12, sticky="nswe")
        style.layout("Panel.TFrame", [("GlassDesk.card", {"sticky":"nswe"})])
        style.element_create("GlassDesk.button", "image", button, ("active", hover), border=9, sticky="nswe")
        style.layout("Action.TButton", [("GlassDesk.button", {"sticky":"nswe", "children":[
            ("Button.padding", {"sticky":"nswe", "children":[
                ("Button.focus", {"sticky":"nswe", "children":[("Button.label", {"sticky":"nswe"})]})]})]})])
    card, button, hover = desktop.control_skins
    rounded_skin(card, c["field"], c["solid"], 12)
    rounded_skin(button, c["tile"], c["field"], 8)
    rounded_skin(hover, c["line"], c["field"], 8)
    style.configure("Panel.TFrame", background=c["field"])
    style.configure("Action.TButton", background=c["tile"], padding=(12, 5), borderwidth=0)
    if not hasattr(desktop, "switch_images"):
        off, on = desktop.switch_images = tuple(toggle_image(desktop.root, flag) for flag in (False, True))
        style.element_create("GlassDesk.switch", "image", off, ("selected", on))
        style.layout("Switch.TCheckbutton", [
            ("Checkbutton.padding", {"sticky": "nswe", "children": [
                ("GlassDesk.switch", {"side": "right"}),
                ("Checkbutton.focus", {"sticky": "w", "children": [
                    ("Checkbutton.label", {"sticky": "w"})]})]})])
    for image, active in zip(desktop.switch_images, (False, True)):
        paint_toggle(image, active, c["accent"], c["line"])
    style.configure("Switch.TCheckbutton", background=c["field"], padding=(0, 4))
    style.map("Switch.TCheckbutton", background=[("active", c["field"])])
    if hasattr(desktop, "settings_pages"):
        desktop.settings_pages.viewport.configure(background=c["solid"])
        for canvas, name in desktop.settings_pages.previews:
            miniature(canvas, name, c)
    desktop.prefs.after_idle(lambda: titlebar(desktop.prefs, desktop.light)
                             if desktop.prefs and desktop.prefs.winfo_exists() else None)


def mix(a, b, factor):
    left, right = bytes.fromhex(a[1:]), bytes.fromhex(b[1:])
    return "#" + bytes(round(x + (y - x) * factor) for x, y in zip(left, right)).hex()


def paint_preview(canvas, colors, tint, intensity, radius, acrylic, material):
    # Sample a colored backdrop through the current native tint transfer curve.
    import math
    canvas.delete("all")
    width, height = max(100, canvas.winfo_width()), 90
    left, right, top, bottom = 19, width - 19, 14, 76
    r = min(radius, 29)
    for x in range(0, width, 2):
        t = x / width
        base = mix("#405987", "#63949f", (1 + math.sin(t * 7 - 1.1)) / 2)
        base = mix(base, "#9c85b4", t ** 2)
        canvas.create_rectangle(x, 0, x + 2, height, fill=base, outline="")
        if left <= x < right:
            dx = max(0, left + r - x, x - (right - r))
            inset = r - math.sqrt(max(0, r * r - dx * dx))
            fill = mix(base, tint, intensity / 100) if acrylic else colors["solid"]
            canvas.create_line(x, top + inset + 3, x, bottom - inset + 3, width=2, fill=mix(base, "#0d192b", .28))
            canvas.create_line(x, top + inset, x, bottom - inset, width=2, fill=fill)
            canvas.create_line(x, top + inset, x + 2, top + inset, fill=mix(fill, "#ffffff", .47))
    ink = colors["text"] if not acrylic else "#ffffff"
    canvas.create_text(40, 36, anchor="w", text="Live appearance", fill=ink,
                       font=("Segoe UI Semibold", 14))
    canvas.create_text(41, 57, anchor="w", text=material, fill=ink, font=("Segoe UI", 9))
    for pos, glyph in enumerate(("\ue721", "\ue823", "\ue713")):
        canvas.create_text(right - 98 + pos * 31, 45, text=glyph, fill=ink, font=("Segoe MDL2 Assets", 13))


def miniature(canvas, name, colors):
    c, ink = colors["accent"], colors["text"]
    canvas.delete("all")
    canvas.configure(background=colors["solid"])
    if name == "Clock":
        canvas.create_text(36, 19, text="10:08", font=("Segoe UI Semibold", 13), fill=ink)
    elif name == "Date":
        canvas.create_text(36, 12, text="FRIDAY", font=("Segoe UI", 6), fill=c)
        canvas.create_text(36, 26, text="18", font=("Segoe UI Semibold", 13), fill=ink)
    elif name == "Calendar":
        for i in range(14):
            x, y = 9 + i % 7 * 8, 12 + i // 7 * 10
            canvas.create_oval(x, y, x + 4, y + 4, fill=c if i == 8 else colors["muted"], outline="")
    elif name == "Performance":
        canvas.create_line(7, 29, 16, 24, 23, 26, 30, 10, 37, 21, 43, 16, 51, 18, 64, 9, fill=c, width=2)
    elif name == "Battery":
        canvas.create_rectangle(15, 12, 54, 26, outline=c)
        canvas.create_rectangle(18, 15, 44, 23, fill=c, outline="")
        canvas.create_rectangle(55, 16, 58, 22, fill=c, outline="")
    elif name == "Music":
        canvas.create_text(19, 20, text="♫", fill=c, font=("Segoe UI Symbol", 15))
        for y, end in ((16, 58), (22, 50)):
            canvas.create_line(34, y, end, y, fill=ink, width=2)
    else:
        for i in range(4):
            x = 19 + i * 9
            canvas.create_rectangle(x, 24 - i * 5, x + 5, 29, fill=c, outline="")
