"""Desktop dock methods."""

from dock_items import _apps, _layout_items, build_items, load_extensions
import v09_taskbar


def _legacy_entries(items):
    return [(item.label, item.action, item.label[:1].upper() if item.kind == "pin" else item.glyph)
            for item in items]


class DockMixin:
    def entries(self):
        return _legacy_entries(_apps(self))

    def dock_items(self):
        """Legacy layout snapshot used by hotkey prewarming and icon prefetch."""
        return _legacy_entries(_layout_items(self))

    def build_dock_items(self):
        return build_items(self)

    def place_dock(self):
        load_extensions()
        manager = getattr(self, "taskbar", None)
        self.dock_flush = bool(manager and manager.active and self.cfg.get("dock")
                               and self.cfg.get("taskbar_mode") == v09_taskbar.ONLY)
        dimensions, _, _ = self.dock_controller.geometry(self.dock_items())
        self.dock_band = None
        if self.dock_flush:
            edge = self.cfg["dock_position"]
            thickness = dimensions[1] if edge in ("top", "bottom") else dimensions[0]
            try:
                self.dock_band = manager.appbar.reserve(
                    manager.dock_hwnd, self.dock_screen, edge, round(thickness * self.scale), self.scale)
                manager.appbar.place_window()
            except OSError as error:
                self.status = str(error)
                self.dock_flush = False
                manager.appbar.remove()
                dimensions, _, _ = self.dock_controller.geometry(self.dock_items())
        elif manager:
            manager.appbar.remove()
        self.dock_controller.place(*dimensions)

    def dock_appbar_message(self, msg, wp, lp):
        from v08_native import shell_message

        bar = self.taskbar.appbar
        if msg == shell_message:
            bar.forget()
            self.defer(self.display_changed)
        elif bar.hwnd and msg == v09_taskbar.APPBAR_CALLBACK and wp == 1:  # ABN_POSCHANGED
            bar.request = None
            self.defer(self.display_changed)
            return 0
        elif bar.hwnd and msg in (0x0006, 0x0047):  # WM_ACTIVATE / WM_WINDOWPOSCHANGED
            message = 6 if msg == 0x0006 else 9
            data = v09_taskbar.AppBarData()
            data.size, data.hwnd = v09_taskbar.C.sizeof(data), bar.hwnd
            v09_taskbar.appbar_message(message, data)
