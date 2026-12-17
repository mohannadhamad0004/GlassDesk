"""The island's file shelf."""

from functools import lru_cache, partial
import logging
from os import PathLike
from pathlib import Path
import tkinter as tk

from island_host import Panel
from shelf_drag import start_drag
from shelf_store import ShelfStore
import theme
from v08_dock import content_ink, token_color
from v08_settings import TOKENS
from v08_shell import fixed_icon_bitmap


_log = logging.getLogger(__name__)
PAD = TOKENS["space"]["widget_padding"]
RADIUS = TOKENS["radius"]["control"]
MOTION = TOKENS["motion"]
WIDTH = 480
COLUMNS, PAGE_SIZE = 4, 8
GAP, TILE_HEIGHT, TILE_TOP = 8, 76, 52
TILE_WIDTH = (WIDTH - 2 * PAD - (COLUMNS - 1) * GAP) / COLUMNS
ICON_SIZE = 24
DRAG_THRESHOLD = 4  # DIP


def create(host):
    profile = getattr(host.desktop, "path", None)
    location = Path(profile).with_name("shelf.json") if isinstance(profile, (str, PathLike)) else None
    panel = ShelfPanel(ShelfStore(location))
    panel.on_show(host)  # Restore the hidden indicator before the first reveal.
    return panel


class ShelfPanel(Panel):
    id = "shelf"
    priority = 10

    def __init__(self, store):
        self.store = store
        self.paths = []
        self.page = 0
        self.error = False
        self._tile_press = None
        self.dragging = False
        self._icon_bitmap = lru_cache(maxsize=2 * PAGE_SIZE)(fixed_icon_bitmap)

    @property
    def page_count(self):
        return max(1, (len(self.paths) + PAGE_SIZE - 1) // PAGE_SIZE)

    @property
    def visible_paths(self):
        start = self.page * PAGE_SIZE
        return self.paths[start:start + PAGE_SIZE]

    def _tiles_bottom(self):
        count = len(self.visible_paths)
        rows = max(1, (count + COLUMNS - 1) // COLUMNS)
        return TILE_TOP + rows * (TILE_HEIGHT + GAP) - GAP

    def size(self, scale):
        return WIDTH, self._tiles_bottom() + PAD + (28 if self.page_count > 1 or self.error else 0)

    def accepts_drop(self):
        return True

    def on_show(self, host):
        try:
            self.paths = self.store.load()
            self.page = min(self.page, self.page_count - 1)
            self.error = False
        except OSError:
            self.error = True
            _log.exception("Could not read the file shelf")

    def on_hide(self, host):
        self._tile_press = None

    def drop(self, host, paths):
        try:
            previous = self.paths
            self.paths = self.store.add(paths)
            if previous != self.paths:
                self.page = self.page_count - 1
            self.error = False
        except OSError:
            self.error = True
            _log.exception("Could not add files to the shelf")
        host.request_redraw()

    def clear(self, host):
        try:
            self.store.clear()
            self.paths = []
            self.page = 0
            self.error = False
        except OSError:
            self.error = True
            _log.exception("Could not clear the file shelf")
        host.request_redraw()

    def event(self, host, event, x, y):
        if event == "down":
            paths = self.drag_out(host, x, y)
            self._tile_press = (x, y, paths) if paths else None
        elif event in ("up", "cancel"):
            self._tile_press = None
        elif event == "move" and self._tile_press is not None:
            start_x, start_y, paths = self._tile_press
            if max(abs(x - start_x), abs(y - start_y)) >= DRAG_THRESHOLD:
                self._tile_press = None
                surface = host.surface
                surface.pressed = None
                surface.motion.set_keys(surface.hover, None)
                self.dragging = True
                try:
                    start_drag(paths, surface.hwnd)
                except OSError:
                    _log.exception("Could not start dragging a shelf file")
                finally:
                    self.dragging = False
                return True
        if event != "context":
            return False
        menu = tk.Menu(host.root, tearoff=False)
        menu.add_command(label="Clear shelf", command=partial(self.clear, host),
                         state="normal" if self.paths else "disabled")
        host.desktop.dock_controller.popup(menu)
        return True

    def drag_out(self, host, x, y):
        for path, left, top in self._tiles():
            if left <= x < left + TILE_WIDTH and top <= y < top + TILE_HEIGHT:
                try:
                    return [path] if Path(path).exists() else None
                except OSError:
                    return None
        return None

    def _tiles(self):
        for index, path in enumerate(self.visible_paths):
            column, row = index % COLUMNS, index // COLUMNS
            yield path, PAD + column * (TILE_WIDTH + GAP), TILE_TOP + row * (TILE_HEIGHT + GAP)

    def _turn_page(self, host, step):
        self.page = max(0, min(self.page + step, self.page_count - 1))
        host.request_redraw()

    def paint(self, host, canvas):
        ink = content_ink(host.desktop, "icon")
        text = token_color(content_ink(host.desktop, "text_primary"))[0]
        canvas.text(PAD, PAD, 180, 24, "File shelf", 15, text, 600)

        if self.paths:
            clear_x = WIDTH - PAD - 88
            self._plate(canvas, clear_x, PAD, 56, 24, self._control_fill(host, False))
            canvas.text(clear_x, PAD, 56, 24, "Clear", 13, text, center=True)
            canvas.hit(clear_x, PAD, 56, 24, partial(self.clear, host), key="shelf-clear")
        self._glyph_button(canvas, WIDTH - PAD - 24, PAD, 0xE8BB, ink,
                           partial(host.hide, self.id), "shelf-close")

        if not self.paths:
            canvas.icon(0xE8A5, (WIDTH - ICON_SIZE) / 2, TILE_TOP + 12, ICON_SIZE, ink)
            canvas.text(PAD, TILE_TOP + 44, WIDTH - 2 * PAD, 20, "Drop files here", 13, text, center=True)
        for path, x, y in self._tiles():
            self._paint_tile(host, canvas, path, x, y, ink, text)

        footer_y = self._tiles_bottom() + 4
        if self.error:
            canvas.text(PAD, footer_y, WIDTH - 2 * PAD - 108, 24,
                        "The shelf could not be updated.", 13, text)
        if self.page_count > 1:
            next_x = WIDTH - PAD - 24
            previous_x = next_x - 88
            canvas.text(previous_x + 24, footer_y, 64, 24,
                        f"{self.page + 1} / {self.page_count}", 13, text, center=True)
            if self.page > 0:
                self._glyph_button(canvas, previous_x, footer_y, 0xE76B, ink,
                                   partial(self._turn_page, host, -1), "shelf-previous")
            if self.page + 1 < self.page_count:
                self._glyph_button(canvas, next_x, footer_y, 0xE76C, ink,
                                   partial(self._turn_page, host, 1), "shelf-next")

    def _paint_tile(self, host, canvas, path, left, top, ink, text):
        key = (self.id, path)
        motion = host.surface.motion
        hover = motion.hover(key)
        scale = 1 + (MOTION["press_scale"] - 1) * motion.press(key)
        width, height = TILE_WIDTH * scale, TILE_HEIGHT * scale
        x, y = left + (TILE_WIDTH - width) / 2, top + (TILE_HEIGHT - height) / 2 + MOTION["hover_lift"] * hover
        target = Path(path)
        try:
            missing = not target.exists()
        except OSError:
            missing = True
        fill = self._control_fill(host, hover and not missing)
        if missing:
            fill = (*fill[:3], fill[3] / 2)
        self._plate(canvas, x, y, width, height, fill)

        icon_x, icon_y = x + (width - ICON_SIZE) / 2, y + 10
        icon = None if missing else self._icon_bitmap(path, canvas.px(ICON_SIZE))
        if icon:
            canvas.icon(icon_x, icon_y, ICON_SIZE, icon)
        else:
            glyph_ink = (*ink[:3], ink[3] * .55) if missing else ink
            canvas.icon(0xE8A5, icon_x, icon_y, ICON_SIZE, glyph_ink)
        canvas.text(x + 6, y + 36, width - 12, 20, target.name or path, 13, text, center=True)
        if missing:
            canvas.text(x + 6, y + 55, width - 12, 15, "Missing", 11, text, center=True)
        canvas.hit(left, top, TILE_WIDTH, TILE_HEIGHT, None, key=key)

    @staticmethod
    def _control_fill(host, hovered):
        role = "control_fill_hover" if hovered else "control_fill"
        fill = theme.color(role)
        return (*content_ink(host.desktop, "icon")[:3], fill[3]) if host.desktop.contrast else fill

    @staticmethod
    def _plate(canvas, x, y, width, height, rgba):
        color, alpha = token_color(rgba)
        canvas.plate(x, y, width, height, color, RADIUS, alpha)

    @staticmethod
    def _glyph_button(canvas, x, y, glyph, ink, action, key):
        canvas.icon(glyph, x + 5, y + 5, 14, ink)
        canvas.hit(x, y, 24, 24, action, key=key)
