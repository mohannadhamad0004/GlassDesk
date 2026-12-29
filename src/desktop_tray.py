"""Desktop tray methods."""

import tkinter as tk

from desktop_common import edge_position
import theme
import v08_native as native
from v08_dock import content_ink, token_color


class TrayMixin:
    def place_recovery(self):
        # The tray icon, shortcuts and screen edge reopen GlassDesk. The button is
        # a fallback for when Windows refused every one of them.
        reachable = self.hotkey_registered or (self.cfg["win_tap"] and not self.safe) or not self.cfg["on_demand"]
        if self.island_controller.fullscreen or not (
                self.cfg.get("recovery_button", True) or self.safe or not reachable):
            self.recovery.hide()
            return
        x, y = edge_position(self.area, self.scale, 44, 22, "bottom", "end", 8)
        self.recovery.place(x, y, 44, 22, self.scale, True)

    def background(self, surface, canvas):
        """The native surface paints its material beneath the content canvas."""

    def button(self, canvas, x, y, w, h, label, action, surface, key=None, glyph=False, context=None):
        key = label if key is None else key
        canvas.hit(x, y, w, h, lambda: self.defer(action),
                   (lambda: self.defer(context)) if context else None, key)
        hover = surface.motion.hover(key)
        scale = 1 + (native.MOTION["press_scale"] - 1) * surface.motion.press(key)
        x += w * (1 - scale) / 2
        y += h * (1 - scale) / 2 + native.MOTION["hover_lift"] * hover
        w, h = w * scale, h * scale
        if hover:
            color, opacity = token_color(theme.border()["top"])
            if self.contrast:
                color, opacity = self.colors["tile"], 180
            canvas.plate(x + 1, y + 1, w - 2, h - 2, color, 8, round(opacity * hover))
        color, _ = token_color(content_ink(self, "icon" if glyph else "text_primary"))
        canvas.text(x + 2, y, w - 4, h, label, (19 if glyph else 13) * scale,
                    color, 600, True, glyph)

    def paint_recovery(self, surface, canvas):
        self.background(surface, canvas)
        self.button(canvas, 2, 1, 40, 20, "GD", self.toggle, surface, context=self.menu)

    def tray_action(self, context):
        self.defer(self.menu if context else self.toggle)

    def build_tray_menu(self):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Hide overlays" if self.summoned else "Show overlays", command=self.toggle)
        menu.add_command(label="Settings", command=self.open_settings)
        if self.search_panel:
            from studio_bridge import open_studio
            menu.add_command(label="GlassDesk Studio", command=lambda: open_studio(self))
            menu.add_command(label="Search", command=self.open_search)
            menu.add_command(label="Restore Windows taskbar", command=self.restore_taskbar)
        menu.add_command(label="Reset appearance", command=self.reset_appearance)
        menu.add_separator()
        for key, label in (("dock", "Dock"), ("notch", "Dynamic Island"), ("widget", "Widgets")):
            menu.add_command(label=("Hide " if self.cfg[key] else "Show ") + label,
                             command=lambda key=key: self.change(key, not self.cfg[key]))
        hidden = self.widgets.hidden_widget_items()
        if hidden:
            submenu = tk.Menu(menu, tearoff=False)
            for label, action in hidden:
                submenu.add_command(label=label, command=action)
            menu.add_cascade(label="Hidden widgets", menu=submenu)
        menu.add_command(label="Exit GlassDesk", command=self.close)
        return menu

    def menu(self):
        self.dock_controller.popup(self.build_tray_menu())

    def reset_appearance(self):
        from settings_qt.pages import APPEARANCE_KEYS

        defaults = self.edition.normalize({})
        values = self.edition.load(self.path)
        values.update((key, defaults[key]) for key in APPEARANCE_KEYS)
        self.apply_settings(values, save=True)
