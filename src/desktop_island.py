"""Desktop island methods."""

from desktop_common import edge_position


class IslandMixin:
    def _island_geometry(self, dock_visible):
        host = self.island_controller
        host.sync_style()
        w, h = host.dimensions()
        edge = self.cfg["island_edge"]
        same_edge = dock_visible and self.cfg["dock_position"] == edge and self.cfg["island_align"] == "center"
        inset = self.cfg["dock_thickness"] + 22 if same_edge else 12
        w, h, edge, inset = host.style_geometry(w, h, edge, inset)
        w = min(w, max(180, round((self.area[2] - self.area[0]) / self.scale) - 2 * inset))
        return w, h, edge, inset

    def island_geometry(self, dock_visible):
        w, h, _, inset = self._island_geometry(dock_visible)
        return w, h, inset

    def place_island(self):
        # An expand/collapse can finish after its HWND has started closing.
        self.prepared_layout = None
        w, h, edge, inset = self._island_geometry(self.dock.visible)
        # A level change is a short-lived system indicator. It owns only this
        # surface, even in on-demand mode or when normal island UI is disabled.
        if getattr(self.island_controller, "level_popup", False):
            scale = self.scale * self.cfg.get("island_size", 100) / 100
            x, y = edge_position(self.area, scale, w, h, edge, self.cfg["island_align"], inset)
            self.island.place(x, y, w, h, scale, True)
            return
        reveal = getattr(self.island_controller, "edge_reveal", None)
        manual = (self.cfg.get("on_demand", False) and getattr(reveal, "edge_active", False)
                  and self.summoned)
        if manual and self.cfg["notch"] and reveal.visible:
            self.place(self.island, True, w, h, edge, self.cfg["island_align"], inset, topmost=True)
            return
        visible = self.cfg["notch"] and not self.island_controller.fullscreen and (not reveal or reveal.visible)
        self.place(self.island, visible,
                   w, h, edge, self.cfg["island_align"], inset)
