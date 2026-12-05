"""Desktop dock methods."""

from dock_items import _apps, _layout_items, build_items, load_extensions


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
        dimensions, _, _ = self.dock_controller.geometry(self.dock_items())
        self.dock_controller.place(*dimensions)
