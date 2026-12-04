"""Desktop island methods."""


class IslandMixin:
    def island_geometry(self, dock_visible):
        w, h = self.island_controller.dimensions()
        edge = self.cfg["island_edge"]
        same_edge = dock_visible and self.cfg["dock_position"] == edge and self.cfg["island_align"] == "center"
        inset = self.cfg["dock_thickness"] + 22 if same_edge else 12
        w = min(w, max(180, round((self.area[2] - self.area[0]) / self.scale) - 2 * inset))
        return w, h, inset

    def place_island(self):
        # An expand/collapse can finish after its HWND has started closing.
        self.prepared_layout = None
        w, h, inset = self.island_geometry(self.dock.visible)
        self.place(self.island, self.cfg["notch"] and not self.island_controller.fullscreen,
                   w, h, self.cfg["island_edge"], self.cfg["island_align"], inset)
