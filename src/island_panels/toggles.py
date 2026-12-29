"""The island's right-click quick controls panel."""

from datetime import datetime
from functools import partial
import logging

from island_host import Panel
from system_controls import ControlState, SystemControls, open_settings
import system_levels
import theme
from v08_dock import content_ink, token_color
from v08_settings import TOKENS
from v08_shell import Worker
from weather_art import paint_weather


_log = logging.getLogger(__name__)
MOTION = TOKENS["motion"]
WIDTH, PAD, GAP = 476, 16, 10
HEIGHT = 322  # Without the song card
MEDIA_Y, MEDIA_HEIGHT = 48, 92 + GAP
BIG_Y, BIG_HEIGHT = 48, 56
SMALL_Y, SMALL_HEIGHT = BIG_Y + BIG_HEIGHT + GAP, 58
RADIUS = 20
TOGGLES = (
    ("wifi", "Wi-Fi", 0xE701),
    ("bluetooth", "Bluetooth", 0xE702),
    ("dnd", "Do not disturb", 0xE708),
    ("dark", "Dark mode", 0xE7A1),
    ("night", "Night light", 0xEA80),
)
SLIDER = 34
SLIDERS = (("volume", "Volume", 0xE767, 199), ("brightness", "Brightness", 0xE706, 242))
TRACK_X, TRACK_END = PAD + SLIDER / 2, WIDTH - PAD - SLIDER / 2
LINK_Y, LINK_HEIGHT = 269, 34
STUDIO = (("Windows", "Windows", 0xE8A9), ("Clipboard", "Clipboard", 0xF0E3),
          ("Activities", "Timers", 0xE916), ("Overview", "Studio", 0xE9E9))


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

    def _media(self):
        panel = getattr(self.host, "media_panel", None)
        if (panel and self.host.desktop.cfg.get("media_enabled", False)
                and panel.media.playback.session):
            return panel
        return None

    def _offset(self):
        return MEDIA_HEIGHT if self._media() else 0

    def size(self, scale):
        return WIDTH, HEIGHT + self._offset() - (0 if self._studio() else LINK_HEIGHT + GAP)

    def _studio(self):
        return getattr(self.host.desktop, "search_panel", None) is not None

    def _available(self, key):
        return key in self.host._panels and self.host.desktop.cfg.get("island_" + key, True)

    def scrubbing(self):
        panel = self._media()
        return self.drag is not None or bool(panel and panel.scrub.active)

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
        panel = self._media()
        if panel:
            panel.scrub_event("cancel", 0, 0)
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
        panel = self._media()
        if panel and self.drag is None and panel.scrub_event(event, x, y):
            return True
        if event == "cancel" and self.drag is not None:
            self.drag = None
            host.request_redraw()
            return True
        if event == "down" and PAD <= x <= WIDTH - PAD:
            for name, _, _, center in SLIDERS:
                if abs(y - self._offset() - center) <= SLIDER / 2 + 2 and self.levels[name] is not None:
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
        desktop = host.desktop
        ink = content_ink(desktop, "icon")
        text = token_color(content_ink(desktop, "text_primary"))[0]
        canvas.text(PAD + 2, 15, 170, 24, datetime.now().strftime("%a %d %b").replace(" 0", " "), 15, text, 600)
        self._paint_header(host, canvas, ink, text)

        offset = self._offset()
        if offset:
            self._media().paint_player(canvas, PAD, MEDIA_Y, WIDTH - 2 * PAD)

        big = (WIDTH - 2 * PAD - GAP) / 2
        small = (WIDTH - 2 * PAD - 3 * GAP) / 4
        for index, (key, label, glyph) in enumerate(TOGGLES):
            if index < 2:
                bounds = PAD + index * (big + GAP), BIG_Y + offset, big, BIG_HEIGHT
            else:
                bounds = PAD + (index - 2) * (small + GAP), SMALL_Y + offset, small, SMALL_HEIGHT
            self._paint_toggle(host, canvas, bounds, key, label, glyph, ink, text)
        bounds = PAD + 3 * (small + GAP), SMALL_Y + offset, small, SMALL_HEIGHT
        if self._available("shelf"):
            count = len(getattr(host._panels["shelf"], "paths", ()))
            self._paint_link(host, canvas, bounds, "shelf", f"File shelf ({count})" if count else "File shelf",
                             0xE8B7, partial(host.show, "shelf"), ink, text, stacked=True)

        for name, _, glyph, center in SLIDERS:
            self._paint_slider(canvas, name, glyph, center + offset, ink, text)

        if self._studio():
            from studio_bridge import open_studio
            for index, (page, label, glyph) in enumerate(STUDIO):
                bounds = PAD + index * (small + GAP), LINK_Y + offset, small, LINK_HEIGHT
                self._paint_link(host, canvas, bounds, page, label, glyph,
                                 partial(self._leave, host, partial(open_studio, desktop, page)), ink, text)

    def _leave(self, host, action):
        """Get out of the way of the window the action opens."""
        host.hide(self.id)
        action()

    def _paint_header(self, host, canvas, ink, text):
        desktop, motion = host.desktop, host.surface.motion
        right = WIDTH - PAD
        buttons = [("toggles-close", "close", 13, partial(host.hide, self.id))]
        open_window = getattr(desktop, "open_settings", None)
        if open_window:
            buttons.append(("toggles-settings", "settings", 17, partial(self._leave, host, partial(desktop.defer, open_window))))
        for key, glyph, size, action in buttons:
            hover = motion.hover(key)
            if hover:
                canvas.plate(right - 30, 12, 30, 30, *self._plate_args((*ink[:3], .16 * hover), 15))
            canvas.icon(glyph, right - 15 - size / 2, 27 - size / 2, size, ink)
            canvas.hit(right - 30, 12, 30, 30, action, key=key)
            right -= 34
        weather = host._panels.get("weather") if self._available("weather") else None
        if weather is None:
            return
        reading = getattr(weather, "reading", None)
        label = f"{reading.place}  {reading.temperature}°" if reading else weather.summary or "Set your city"
        width = min(200, 22 + 6.9 * len(label) + (24 if reading else 0))
        left = right - 6 - width
        x, y, w, h = self._tile(host, canvas, (left, 12, width, 30), "toggles-weather", False, ink)
        if reading:
            paint_weather(canvas, x + 9, y + 5, 20, reading.picture, night=reading.night)
            canvas.text(x + 34, y, w - 44, h, label, 13, text, 600)
        else:
            canvas.text(x + 8, y, w - 16, h, label, 13, text, 600, True)
        canvas.hit(left, 12, width, 30, partial(host.show, "weather"), key="toggles-weather")

    def _tile(self, host, canvas, bounds, key, active, ink):
        """Paint one tile and return where its content belongs after hover and press motion."""
        motion = host.surface.motion
        hover = motion.hover(key)
        scale = 1 + (MOTION["press_scale"] - 1) * motion.press(key)
        x, y, w, h = bounds
        x, y = x + w * (1 - scale) / 2, y + h * (1 - scale) / 2
        w, h = w * scale, h * scale
        fill = (*ink[:3], .92) if active else (*ink[:3], .14 + .08 * hover)
        canvas.plate(x, y, w, h, *self._plate_args(fill, min(RADIUS, h / 2)))
        return x, y, w, h

    @staticmethod
    def _inverse(ink):
        """Readable content for a tile or slider filled with the text color."""
        return (16, 24, 36, 1.0) if sum(ink[:3]) > 382 else (255, 255, 255, 1.0)

    def _paint_link(self, host, canvas, bounds, name, label, glyph, action, ink, text, *, stacked=False):
        key = self.id, name
        x, y, w, h = self._tile(host, canvas, bounds, key, False, ink)
        if stacked:
            canvas.icon(glyph, x + (w - 19) / 2, y + 10, 19, ink)
            canvas.text(x + 2, y + 33, w - 4, 18, label, 12, text, 600, True)
        else:
            space = 22 + min(w - 30, 6.6 * len(label))
            left = x + max(6, (w - space) / 2)
            canvas.icon(glyph, left, y + (h - 15) / 2, 15, ink)
            canvas.text(left + 21, y, x + w - left - 23, h, label, 12, text, 600)
        canvas.hit(*bounds, action, key=key)

    def _paint_toggle(self, host, canvas, bounds, key, label, glyph, ink, text):
        state = self.states.get(key)
        motion_key = (self.id, key)
        active = state is not None and state.enabled is True
        x, y, w, h = self._tile(host, canvas, bounds, motion_key, active, ink)
        if active:
            ink = self._inverse(ink)
            text = token_color(ink)[0]
        if key in self.pending:
            status = "Updating…"
        elif state is None:
            status = "Checking…"
        elif state.opens_settings or key in self.denied:
            status = "Opens Settings"
        else:
            status = "Mixed" if state.enabled is None else "On" if active else "Off"
        if w > 180:
            canvas.icon(glyph, x + 16, y + (h - 21) / 2, 21, ink)
            canvas.text(x + 50, y + 9, w - 84, 20, label, 13, text, 600)
            canvas.text(x + 50, y + 28, w - 84, 18, status, 12, text)
        else:
            canvas.icon(glyph, x + (w - 18) / 2, y + 7, 18, ink)
            canvas.text(x + 1, y + 26, w - 2, 16, label, 12, text, 600, True)
            canvas.text(x + 1, y + 40, w - 2, 15, status, 11, text, 400, True)
        canvas.hit(*bounds, partial(self._activate, key), key=motion_key)
        if w > 180 and self._available(key):
            left, top, width, height = bounds
            detail = self.id, key, "details"
            hover = host.surface.motion.hover(detail)
            if hover:
                canvas.plate(left + width - 40, top + 13, 30, 30, *self._plate_args((*ink[:3], .14 * hover), 15))
            canvas.icon("chevron_right", x + w - 31, y + (h - 12) / 2, 12, ink)
            canvas.hit(left + width - 44, top, 44, height, partial(host.show, key), key=detail)

    @staticmethod
    def _plate_args(rgba, radius):
        color, opacity = token_color(rgba)
        return color, radius, opacity

    def _paint_slider(self, canvas, name, glyph, center, ink, text):
        value = self.drag[1] if self.drag and self.drag[0] == name else self.levels[name]
        left, top, width = PAD, center - SLIDER / 2, WIDTH - 2 * PAD
        canvas.plate(left, top, width, SLIDER, *self._plate_args((*ink[:3], .16), SLIDER / 2))
        if value is None:
            canvas.icon(glyph, left + 10, center - 8, 16, ink)
            canvas.text(left + 40, top, width - 80, SLIDER, "Unavailable", 12, text, 400, True)
            return
        # The capsule never gets narrower than its round end, so the icon stays on it.
        fill = SLIDER + (width - SLIDER) * value
        canvas.plate(left, top, fill, SLIDER, *self._plate_args((*ink[:3], .93), SLIDER / 2))
        canvas.icon(glyph, left + 10, center - 8, 16, self._inverse(ink))
        color = token_color(self._inverse(ink))[0] if fill > width - 50 else text
        canvas.text(left + width - 58, top, 46, SLIDER, f"{value:.0%}", 13, color, 600, True)
