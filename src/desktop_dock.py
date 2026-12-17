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
        if manager and manager.active and self.cfg.get("taskbar_mode") == v09_taskbar.ONLY:
            screen = self.dock_screen
            area = list(screen)
            if self.dock_flush:
                self.dock_band = screen
                if not self.cfg.get("windows_behind_dock"):
                    edge = v09_taskbar.EDGES.index(self.cfg["dock_position"])
                    thickness = round(dimensions[edge % 2] * self.scale)
                    area[edge] += thickness if edge < 2 else -thickness
            try:
                manager.set_work_area(tuple(area))
            except OSError as error:
                self.status = f"Could not request the dock work area: {error}"
        self.dock_controller.place(*dimensions)
