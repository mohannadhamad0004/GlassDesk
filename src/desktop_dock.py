"""Desktop dock methods."""

from desktop_common import BUILTINS


class DockMixin:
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
