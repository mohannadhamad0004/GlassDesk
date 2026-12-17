"""The island's right-click quick controls panel."""

from functools import partial
import logging


from island_host import Panel
from system_controls import ControlState, SystemControls, open_settings
import system_levels
import theme
from v08_dock import content_ink, token_color
from v08_settings import TOKENS
from v08_shell import Worker


_log = logging.getLogger(__name__)
PAD = TOKENS["space"]["widget_padding"]
MOTION = TOKENS["motion"]
WIDTH, HEIGHT = 492, 248
CELL = (WIDTH - 2 * PAD) / 5
TILE, TILE_Y = 44, 52
TOGGLES = (
    ("wifi", "Wi-Fi", 0xE701),
    ("bluetooth", "Bluetooth", 0xE702),
    ("dnd", "Do Not Disturb", 0xE708),
    ("dark", "Dark mode", 0xE7A1),
    ("night", "Night light", 0xEA80),
)
SLIDERS = (("volume", "Volume", 0xE767, 168), ("brightness", "Brightness", 0xE706, 210))
TRACK_X, TRACK_END = 120, WIDTH - 64


def create(host):
    return TogglesPanel(host)


class TogglesPanel(Panel):
    id = "toggles"
    priority = 10

    def __init__(self, host):
        self.host = host
        self.controls = SystemControls()
        self.states = {key: ControlState() for key in ("dnd", "night")}
        self.levels = dict.fromkeys(("volume", "brightness"))
        self.revisions = dict.fromkeys(self.levels, 0)
        self.worker = self.level_worker = self.unsubscribe = self.poll = None
        self.visible = self.refreshing = False
        self.drag = None
        self.pending = set()
        self.denied = set()
        # Native pointer delivery invokes this callback on the desktop's UI queue.
        # Keep the media panel's existing context actions and host event routing.
        self.previous_event = getattr(host.surface, "event", None)
        host.surface.event = self._surface_event

    def links(self):
        return sorted((panel.quick_link, key) for key, panel in self.host._panels.items()
                      if getattr(panel, "quick_link", None))

    def _media(self):
        panel = getattr(self.host, "media_panel", None)
        if (panel and self.host.desktop.cfg.get("media_enabled", False)
                and panel.media.playback.session):
            return panel
        return None

    def _offset(self):
        return 104 if self._media() else 0

    def size(self, scale):
        return WIDTH, HEIGHT + self._offset() + (40 if self.links() else 0)

    def _surface_event(self, event, surface, x, y):
        if event == "context" and self.host.current() == "media":
            hit = next((item for item in reversed(surface.hits)
                        if item[0] <= x < item[2] and item[1] <= y < item[3]), None)
            if hit is None or hit[5] is None:
                self.host.show(self.id)
                return True
        return self.previous_event(event, surface, x, y) if self.previous_event else False

    def on_show(self, host):
        self.visible = True
        self.denied.clear()
        if self.worker is None:
            self.controls.access_request = self.controls.request_radio_access()
            self.worker = Worker(host.root)
            self.level_worker = Worker(host.root)
            self.unsubscribe = system_levels.subscribe(self._level_changed)
        for name in self.levels:
            self.level_worker.submit(partial(self._read_level, name),
                                   partial(self._level_received, name, self.revisions[name]))
        self._refresh()

    def on_hide(self, host):
        self.visible = False
        self.drag = None
        if self.poll is not None:
            host.root.after_cancel(self.poll)
            self.poll = None

    def close(self):
        self.on_hide(self.host)
        if self.host.surface.event == self._surface_event:
            self.host.surface.event = self.previous_event
        if self.unsubscribe is not None:
            self.unsubscribe()
            self.unsubscribe = None
        if self.level_worker is not None:
            self.level_worker.close()
            self.level_worker = None
        if self.worker is not None:
            self.worker.close()
            self.worker = None

    def _refresh(self):
        self.poll = None
        if self.visible and not self.refreshing:
            weather = self.host._panels.get("weather")
            if weather and self.host.desktop.cfg.get("island_weather", True):
                weather.refresh()
            self.refreshing = True
            self.worker.submit(self.controls.read, self._states_received)

    def _states_received(self, states):
        self.refreshing = False
        if isinstance(states, Exception):
            _log.warning("Could not read quick controls: %s", states)
            states = {key: ControlState() for key, _, _ in TOGGLES}
        self.states = states
        if self.visible:
            self.host.request_redraw()
            self.poll = self.host.root.after(500, self._refresh)

    def _activate(self, key):
        state = self.states.get(key)
        if not self.visible or state is None or key in self.pending:
            return
        if state.opens_settings or key in self.denied:
            self._open_windows_control(key)
            return
        self.pending.add(key)
        self.host.request_redraw()
        enabled = not state.enabled
        self.worker.submit(partial(self.controls.set_enabled, key, enabled),
                           partial(self._toggle_received, key, enabled))

    def _open_windows_control(self, key):
        label = next(label for name, label, _ in TOGGLES if name == key)
        self.host.desktop.status = f"Windows manages {label} on this device. Change it in Settings."
        try:
            open_settings(key)
        except OSError as error:
            self.host.desktop.status = f"Could not open Windows Settings for {label}: {error}"
            _log.warning("%s", self.host.desktop.status)
        else:
            self.host.hide(self.id)

    def _toggle_received(self, key, enabled, result):
        self.pending.discard(key)
        if result is not True:
            self.denied.add(key)
            if self.visible:
                self._open_windows_control(key)
        else:
            self.states[key] = ControlState(enabled, False)
            if key == "dark":
                theme._refresh_system_mode()
        if self.poll is not None:
            self.host.root.after_cancel(self.poll)
            self.poll = None
        self._refresh()
        if self.visible:
            self.host.request_redraw()

    @staticmethod
    def _read_level(name):
        return system_levels.volume()[0] if name == "volume" else system_levels.brightness()

    @staticmethod
    def _write_level(name, value):
        setter = system_levels.set_volume if name == "volume" else system_levels.set_brightness
        setter(value)
        return TogglesPanel._read_level(name)

    def _level_received(self, name, revision, value):
        if self.revisions[name] == revision:
            if isinstance(value, Exception):
                _log.warning("Could not read %s: %s", name, value)
                value = None
            self._level_changed(name, value, None)

    def _level_changed(self, name, value, _muted):
        self.revisions[name] += 1
        self.levels[name] = value
        if self.visible:
            self.host.request_redraw()

    def event(self, host, event, x, y):
        if event == "context":
            host.hide(self.id)
            return True
        if event == "cancel" and self.drag is not None:
            self.drag = None
            host.request_redraw()
            return True
        if event == "down" and TRACK_X - 8 <= x <= TRACK_END + 8:
            for name, _, _, center in SLIDERS:
                if abs(y - self._offset() - center) <= 14 and self.levels[name] is not None:
                    self.drag = name, self.levels[name]
                    break
        if self.drag is None or event not in ("down", "move", "up"):
            return False
        name, _ = self.drag
        value = max(0.0, min(1.0, (x - TRACK_X) / (TRACK_END - TRACK_X)))
        self.drag = name, value
        if event == "up":
            # A system_levels notification can bring the transient levels panel
            # forward. Commit once the current pointer gesture is complete.
            self.drag = None
            self._level_changed(name, value, None)
            self.level_worker.submit(partial(self._write_level, name, value),
                               partial(self._level_received, name, self.revisions[name]))
        else:
            host.request_redraw()
        return True

    def paint(self, host, canvas):
        ink = content_ink(host.desktop, "icon")
        text = token_color(content_ink(host.desktop, "text_primary"))[0]
        accent = ink if host.desktop.contrast else theme.color("accent")
        canvas.text(PAD, PAD, WIDTH - 2 * PAD - 28, 24, "Quick toggles", 15, text, 600)
        weather = host._panels.get("weather")
        if weather and host.desktop.cfg.get("island_weather", True):
            canvas.text(152, PAD, WIDTH - 216, 24, weather.summary, 13, text, 500, True)
        close_x = WIDTH - PAD - 24
        canvas.icon(0xE8BB, close_x + 5, PAD + 5, 14, ink)
        canvas.hit(close_x, PAD, 24, 24, partial(host.hide, self.id), key="toggles-close")

        offset = self._offset()
        if offset:
            panel = self._media()
            song = panel.media.playback
            panel.metadata(canvas, PAD, WIDTH - PAD - 130, 80, 60, song,
                           song.title or "Untitled track", song.artist, "title")
            for index, action in enumerate(("previous", "toggle", "next")):
                glyph = ("pause" if song.playing else "play") if action == "toggle" else action
                enabled = getattr(song, action)
                panel.control(canvas, (WIDTH - PAD - 120 + index * 40, 62, 36, 36),
                              action, glyph, partial(panel.media.action, action) if enabled else None, 0)
            if song.duration > 0:
                start = PAD + 48
                width = WIDTH - 2 * start
                def stamp(seconds):
                    minutes, seconds = divmod(int(seconds), 60)
                    return f"{minutes}:{seconds:02d}"
                canvas.text(PAD, 116, 42, 20, stamp(song.elapsed()), 12, text, 500, True)
                canvas.text(WIDTH - PAD - 42, 116, 42, 20, stamp(song.duration), 12, text, 500, True)
                canvas.plate(start, 125, width, 4, *self._plate_args((*ink[:3], .24), 2))
                played = width * song.elapsed() / song.duration
                if played >= 1:
                    canvas.plate(start, 125, played, 4, *self._plate_args(accent, 2))

        for index, (key, label, glyph) in enumerate(TOGGLES):
            left = PAD + index * CELL
            self._paint_toggle(host, canvas, left, key, label, glyph, ink, accent, text)
        for name, label, glyph, center in SLIDERS:
            self._paint_slider(canvas, name, label, glyph, center + offset, ink, accent, text)

        links = self.links()
        for index, (label, panel_id) in enumerate(links):
            width = (WIDTH - 2 * PAD) / len(links)
            host.desktop.button(canvas, PAD + index * width, HEIGHT + offset - 4, width, 30, label,
                                partial(host.show, panel_id), host.surface, key=panel_id)

    def _paint_toggle(self, host, canvas, left, key, label, glyph, ink, accent, text):
        state = self.states.get(key)
        motion_key = (self.id, key)
        motion = host.surface.motion
        hover = motion.hover(motion_key)
        size = TILE * (1 + (MOTION["press_scale"] - 1) * motion.press(motion_key))
        x = left + (CELL - size) / 2
        offset = self._offset()
        y = TILE_Y + offset + (TILE - size) / 2 + MOTION["hover_lift"] * hover
        active = state is not None and state.enabled is True
        fill = theme.color("control_fill_hover" if hover else "control_fill")
        if host.desktop.contrast:
            fill = (*ink[:3], fill[3])
        glyph_ink = ink
        if active and not host.desktop.contrast:
            fill = (*accent[:3], 1.0)
            brightness = sum(c * w for c, w in zip(accent, (.299, .587, .114)))
            glyph_ink = (13, 23, 38, 1.0) if brightness >= 145 else (255, 255, 255, 1.0)
        canvas.plate(x, y, size, size, *self._plate_args(fill, size / 2))
        if active and host.desktop.contrast:
            canvas.box(x + 1, y + 1, size - 2, size - 2, None, (size - 2) / 2, token_color(accent)[0])
        canvas.icon(glyph, x + (size - 20) / 2, y + (size - 20) / 2, 20, glyph_ink)
        canvas.text(left - 8, 100 + offset, CELL + 16, 20, label, 12, text, 600, True)
        if key in self.pending:
            status = "Updating…"
        elif state is None:
            status = "Checking…"
        elif state.opens_settings or key in self.denied:
            status = "Opens Settings"
        else:
            status = "Mixed" if state.enabled is None else "On" if active else "Off"
        canvas.text(left, 120 + offset, CELL, 18, status, 11, text, 400, True)
        canvas.hit(left, TILE_Y + offset, CELL, 86, partial(self._activate, key), key=motion_key)

    @staticmethod
    def _plate_args(rgba, radius):
        color, opacity = token_color(rgba)
        return color, radius, opacity

    def _paint_slider(self, canvas, name, label, glyph, center, ink, accent, text):
        value = self.drag[1] if self.drag and self.drag[0] == name else self.levels[name]
        canvas.icon(glyph, PAD, center - 8, 16, ink)
        canvas.text(PAD + 24, center - 10, TRACK_X - PAD - 24, 20, label, 13, text)
        width = TRACK_END - TRACK_X
        track = (*ink[:3], .27 if value is not None else .12)
        canvas.plate(TRACK_X, center - 3, width, 6, *self._plate_args(track, 3))
        if value is None:
            canvas.text(TRACK_X, center - 10, width, 20, "Unavailable", 11, text, 400, True)
            return
        fill = width * value
        if fill > 0:
            canvas.plate(TRACK_X, center - 3, fill, 6, *self._plate_args(accent, 3))
        canvas.plate(TRACK_X + fill - 6, center - 6, 12, 12, *self._plate_args(ink, 6))
        canvas.text(TRACK_END + 10, center - 10, 42, 20, f"{value:.0%}", 13, text)
