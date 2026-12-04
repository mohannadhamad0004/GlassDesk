"""Independent Dynamic Island presentation and interaction state."""

from collections import deque
from datetime import datetime
import json
from pathlib import Path
from time import monotonic

import clock_model
import platform_api
import v08_media
import v08_native as native
import v08_shell as shell
import v08_telemetry as telemetry
from v08_dock import FRAME_MS, Transition, ease
from v08_widgets import _battery_glyph, _music_artwork, _pixel_centered_plates, _widget_text


with (Path(__file__).resolve().parents[1] / "contracts" / "tokens.json").open(encoding="utf-8") as file:
    TOKENS = json.load(file)

SPACE, TYPE, COLOR, MOTION = (TOKENS[name] for name in ("space", "type", "color", "motion"))
BORDER = TOKENS["glass"]["border"]
GRID, PAD, GAP, ICON = (SPACE[name] for name in ("grid", "widget_padding", "widget_gap", "icon_small"))
RADIUS = TOKENS["radius"]["control"]
COMPACT_ART, EXPANDED_ART = 22, 57  # Media thumbnail sizes specified in L2-2.
CONTROL = ICON + 2 * GRID
TRANSPORT = ("previous", "toggle", "next")
GLYPHS = {"expand": "chevron_down", "collapse": "chevron_up", "hide": "close",
          "previous": "previous", "play": "play", "pause": "pause", "next": "next",
          "art": 0xE8D6, "home": "home", "notices": 0xEA8F}
CONTROL_KEYS = ("expand", "hide", *TRANSPORT, "notices")
IDLE = (1, 0)
METRICS = ("CPU", "GPU", "RAM", "BATTERY")
ART_Y = PAD + CONTROL
TRACK_Y = ART_Y + EXPANDED_ART + TYPE["caption"]["size"]
TIMES_Y = TRACK_Y + GRID
METRICS_Y = TIMES_Y + ICON + GRID
FOOTER_Y = METRICS_Y + 2 * ICON + GRID
FOOTER_HEIGHT = ICON + 2 * BORDER["width"]
# The compact title and artist each occupy an ICON-high row inside the padding.
COMPACT = (2 * PAD + COMPACT_ART + GAP + 2 * CONTROL + 3 * GRID + 2 * SPACE["dock_icon"],
           2 * PAD + 2 * ICON)
EXPANDED = (len(METRICS) * (SPACE["dock_icon"] + 3 * ICON + 2 * GRID) + 2 * PAD,
            FOOTER_Y + FOOTER_HEIGHT + PAD)
AUDIO_POINTS = (EXPANDED[0] - 2 * PAD) // (2 * GRID + 2 * BORDER["width"])


def metadata_layout(left, right, center, size):
    x = left + size + GAP
    return (x, center - ICON, right - x, ICON), (x, center, right - x, ICON)


def token_ink(rgba):
    return "#" + bytes(rgba[:3]).hex(), round(rgba[3] * 255)


def timestamp(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes}:{seconds:02d}"


class Island:
    def __init__(self, desktop):
        self.desktop, self.root = desktop, desktop.root
        self.surface = native.Surface("GlassDesk Island", self.paint, self.event)
        self.media = v08_media.Media(self.root, self.redraw)
        self.telemetry = telemetry.Telemetry()
        self.worker = shell.Worker(self.root)
        self.samples = (None, None, None, None, None, False)
        self.agents = []
        self.notices = deque(maxlen=8)
        self.last_notice = self.last_status = ""
        self.next_agents = 0
        self.sample_pending = False
        self.expanded = False
        self.fullscreen = False
        self.progress = 0.0
        self.timer = None
        self.controls = {}
        self.control_timer = None
        self.meter = None
        self.levels = deque([0.0] * AUDIO_POINTS, maxlen=AUDIO_POINTS)
        self.root.after(650, self.refresh)
        self.root.after(140, self.refresh_audio)

    def dimensions(self):
        return tuple(round(start + (end - start) * self.progress)
                     for start, end in zip(COMPACT, EXPANDED))

    def redraw(self):
        if self.surface.visible:
            self.surface.redraw()
        widgets = getattr(self.desktop, "widgets", None)
        if widgets is not None:
            widgets.refresh_data()

    def refresh(self):
        d = self.desktop
        if not d.running:
            return
        fullscreen = d.cfg["suppress_fullscreen"] and native.fullscreen_on(d.area)
        if fullscreen != self.fullscreen:
            self.fullscreen = fullscreen
            d.layout()
        widgets = getattr(d, "widgets", None)
        music_visible = widgets is not None and widgets.visible("Music")
        telemetry_visible = widgets is not None and widgets.telemetry_visible()
        if d.cfg["media_enabled"] and (self.surface.visible or music_visible):
            self.media.refresh()
        if (self.surface.visible and self.expanded or telemetry_visible) and not self.sample_pending:
            self.sample_pending = True
            due = self.next_agents <= monotonic() and self.surface.visible and self.expanded
            if due:
                self.next_agents = monotonic() + 8

            read_network = widgets and widgets.visible("Network")
            def sample():
                return (self.telemetry.sample(), platform_api.agent_processes() if due else None,
                        shell.network_interface() if read_network else None)

            def loaded(result):
                self.sample_pending = False
                if not isinstance(result, Exception):
                    values, agents, interface = result
                    if widgets:
                        widgets.history.append(values[:3])
                        widgets.network_detail = interface if values[-1] else None
                    self.samples = values
                    if agents is not None:
                        self.agents = [name for name in agents if name in ("Codex", "Claude")]
                    self.redraw()

            self.worker.submit(sample, loaded)
        if d.status and d.status != self.last_status:
            self.notify(d.status)
        self.last_status = d.status
        self.root.after(1100, self.refresh)

    def refresh_audio(self):
        if not self.desktop.running:
            return
        active = (self.desktop.cfg["media_enabled"] and self.surface.visible and self.expanded and
                  self.media.playback.playing)
        if active:
            if self.meter is None:
                self.meter = telemetry.AudioMeter()
            peak = self.meter.peak()
            if peak is not None:
                self.levels.append(peak)
            self.surface.redraw()
        elif self.meter is not None:
            self.meter.close()
            self.meter = None
            self.levels = deque([0.0] * AUDIO_POINTS, maxlen=AUDIO_POINTS)
        self.root.after(110 if active else 350, self.refresh_audio)

    def notify(self, message):
        if message != self.last_notice:
            self.notices.appendleft(message)
            self.last_notice = message
            self.redraw()

    def notification_list(self):
        import tkinter as tk
        menu = tk.Menu(self.root, tearoff=False)
        for message in self.notices or ("No GlassDesk notifications",):
            menu.add_command(label=message, state="disabled")
        if self.notices:
            menu.add_separator()
            menu.add_command(label="Clear", command=self.clear_notices)
        self.desktop.dock_controller.popup(menu)

    def clear_notices(self):
        self.notices.clear()
        self.last_notice = ""
        self.redraw()

    def toggle(self):
        self.expanded = not self.expanded
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.animate(monotonic(), self.progress)

    def animate(self, start, initial):
        target = float(self.expanded)
        speed = self.desktop.cfg["animation_speed"]
        duration = MOTION["open_close_ms"] / 1000 * 100 / speed if speed else 0
        elapsed = min(1.0, (monotonic() - start) / duration) if duration else 1.0
        self.progress = initial + (target - initial) * ease(elapsed)
        self.desktop.place_island()
        if elapsed < 1 and self.surface.visible:
            native.flush_compositor()
        self.timer = self.root.after(FRAME_MS, self.animate, start, initial) if elapsed < 1 else None

    def event(self, event, surface, x, y):
        if event == "display":
            return self.desktop.surface_event(event, surface, x, y)
        if event == "context":
            return
        hover = None
        if event not in ("leave", "cancel"):
            hover = next((key for left, top, right, bottom, _, _, key in reversed(surface.hits)
                          if left <= x < right and top <= y < bottom), None)
        press = surface.pressed[-1] if surface.pressed and event in ("move", "down") else None
        now, speed = monotonic(), self.desktop.cfg["animation_speed"]
        changed = False
        for key in CONTROL_KEYS:
            old = self.controls.get(key)
            target = (MOTION["press_scale"] if key == hover == press else 1,
                      MOTION["hover_lift"] if key == hover else 0)
            if target != (old.end if old else IDLE):
                self.controls[key] = Transition(old.sample(now, speed) if old else IDLE, target, now)
                changed = True
        if changed and self.control_timer is None:
            self.animate_controls()

    def animate_controls(self):
        self.control_timer = None
        if not self.surface.visible:
            self.controls.clear()
            return
        now, speed = monotonic(), self.desktop.cfg["animation_speed"]
        moving = False
        for key, transition in list(self.controls.items()):
            current = transition.sample(now, speed)
            moving |= current != transition.end
            if current == transition.end == IDLE:
                del self.controls[key]
        self.surface.redraw()
        if moving:
            self.control_timer = self.root.after(FRAME_MS, self.animate_controls)

    def paint(self, surface, canvas):
        d = self.desktop
        d.background(surface, canvas)
        data = self.media.playback if d.cfg["media_enabled"] else v08_media.Playback()
        left, right = PAD, canvas.width - PAD
        now = monotonic()
        expanded_body = canvas.height >= ART_Y + EXPANDED_ART + PAD
        title = (data.title or "Untitled track") if data.session else "No media playing"
        artist = data.artist if data.session else ("Windows media" if data.available else "Media session unavailable")

        compact_center = COMPACT[1] / 2
        controls_y = PAD if expanded_body else compact_center - CONTROL / 2
        # Keep the compact hover plate's antialiased edge inside the content inset.
        controls_right = right if expanded_body else right - BORDER["width"]
        controls_x = controls_right - 2 * CONTROL - GRID
        header_end = controls_x - GRID
        if expanded_body:
            clock = self.clock()
            clock_width = 2 * ICON + (ICON if d.cfg["clock_format"] == "12" else 0)
            header_end -= clock_width
            self.text(canvas, (header_end, controls_y, clock_width, CONTROL),
                      clock, "caption", "text_secondary", center=True, tabular=True)
            header_end -= GRID

        if expanded_body:
            label = "Now playing" if data.session else "Overview"
            self.text(canvas, (left, PAD, header_end - left, CONTROL),
                      label, "caption", "text_secondary")
        else:
            if not data.session:
                title, artist = "GlassDesk", self.clock()
            self.metadata(canvas, left, header_end, compact_center, COMPACT_ART,
                          data, title, artist, "body")

        self.control(canvas, (controls_x, controls_y, CONTROL, CONTROL), "expand",
                     "collapse" if self.expanded else "expand", self.toggle, now)
        self.control(canvas, (controls_right - CONTROL, controls_y, CONTROL, CONTROL), "hide",
                     "hide", lambda: d.change("notch", False), now)
        canvas.hit(0, 0, controls_x, PAD + CONTROL if expanded_body else canvas.height,
                   lambda: d.defer(self.toggle), lambda: d.defer(self.notification_list))
        if not expanded_body:
            return

        button_width = ICON + GAP
        buttons_x = right - len(TRANSPORT) * button_width
        art_center = ART_Y + EXPANDED_ART / 2
        self.metadata(canvas, left, buttons_x - GRID, art_center, EXPANDED_ART,
                      data, title, artist, "title")
        for index, action in enumerate(TRANSPORT):
            glyph = ("pause" if data.playing else "play") if action == "toggle" else action
            enabled = data.session and getattr(data, action)
            bounds = (buttons_x + index * button_width, art_center - button_width / 2,
                      button_width, button_width)
            self.control(canvas, bounds, action, glyph,
                         (lambda action=action: self.media.action(action)) if enabled else None, now)

        if canvas.height >= TIMES_Y + ICON + PAD:
            self.paint_progress(canvas, left, right, data)
        if canvas.height >= FOOTER_Y + FOOTER_HEIGHT + PAD:
            self.paint_status(canvas, left, right, now)

    def clock(self):
        return clock_model.time_text(datetime.now(), self.desktop.cfg["clock_format"], False)

    def ink(self, role):
        rgba = COLOR[role]
        palette = self.desktop.colors
        light_surface = sum(bytes.fromhex(palette["solid"][1:])) > sum(bytes.fromhex(palette["text"][1:]))
        if self.desktop.contrast or light_surface:
            color = palette["text" if role == "text_primary" else "muted"]
            alpha = 1 if self.desktop.contrast else rgba[3]
            return (*bytes.fromhex(color.removeprefix("#")), alpha)
        return rgba

    def text(self, canvas, bounds, value, style, role, **options):
        font = TYPE[style]
        if font.get("uppercase"):
            value = value.upper()
        _widget_text(canvas, bounds, value, font["size"], font["weight"], role,
                     ink=token_ink(self.ink(role)), cache=True, **options)

    def metadata(self, canvas, left, right, center, size, data, title, artist, style):
        top = center - size / 2
        if not (data.session and _music_artwork(canvas, left, top, size, self.media.art, RADIUS)):
            self.plate(canvas, (left, top, size, size), BORDER["top"])
            icon_x = left + (size - ICON) / 2
            glyph = "art" if data.session or size == EXPANDED_ART else "home"
            canvas.icon(GLYPHS[glyph], icon_x, center - ICON / 2, ICON,
                        self.ink("text_secondary"))
        title_bounds, artist_bounds = metadata_layout(left, right, center, size)
        self.text(canvas, title_bounds, title, style, "text_primary")
        self.text(canvas, artist_bounds, artist, "label", "label")

    def plate(self, canvas, bounds, rgba, radius=RADIUS):
        color, alpha = token_ink(rgba)
        canvas.plate(*bounds, color, radius, alpha)

    def control(self, canvas, bounds, key, glyph, action, now, label=""):
        x, y, width, height = bounds
        transition = self.controls.get(key)
        scale, lift = transition.sample(now, self.desktop.cfg["animation_speed"]) if action and transition else IDLE
        inset_x = width * (1 - scale) / 2
        inset_y = height * (1 - scale) / 2
        visual = (x + inset_x, y + inset_y + lift, width * scale, height * scale)
        if key == "toggle" or lift:
            self.plate(canvas, visual, BORDER["top"] if action else BORDER["bottom"], RADIUS * scale)
        role = "text_primary" if action else "text_secondary"
        size = ICON * scale
        icon_x = visual[0] + GRID if label else x + (width - size) / 2
        canvas.icon(GLYPHS[glyph], icon_x, y + (height - size) / 2 + lift, size, self.ink(role))
        if label:
            text_x = icon_x + size + GRID
            self.text(canvas, (text_x, visual[1], visual[0] + visual[2] - text_x, visual[3]),
                      label, "body", role)
        if action:
            canvas.hit(*bounds, lambda: self.desktop.defer(action), key=key)

    def paint_progress(self, canvas, left, right, data):
        thickness = 2 * BORDER["width"]
        width = right - left
        track = (left, TRACK_Y, width, thickness)
        accent = self.desktop.colors.get("accent", COLOR["accent"])
        elapsed = data.elapsed()
        with _pixel_centered_plates(canvas):
            self.plate(canvas, track, BORDER["top"], thickness / 2)
            if data.duration:
                fill = width * elapsed / data.duration
                if canvas.px(fill):
                    canvas.plate(left, TRACK_Y, fill, thickness, accent, thickness / 2,
                                 token_ink(COLOR["text_primary"])[1])
        if data.duration:
            time_width = 3 * ICON
            for x, seconds in ((left, elapsed), (right - time_width, data.duration)):
                self.text(canvas, (x, TIMES_Y, time_width, ICON),
                          timestamp(seconds), "caption", "text_secondary", center=x != left, tabular=True)
        if data.playing and self.meter and self.meter.pointer:
            step = width / len(self.levels)
            meter_height = TRACK_Y - GRID - ART_Y - EXPANDED_ART
            for index, level in enumerate(self.levels):
                h = level * meter_height
                if canvas.px(h):
                    x = left + index * step
                    canvas.plate(x, TRACK_Y - GRID - h, thickness, h, accent, thickness / 2,
                                 token_ink(COLOR["label"])[1])

    def paint_status(self, canvas, left, right, now):
        cpu, ram, gpu, battery, charging, _ = self.samples
        width = right - left
        span = width / len(METRICS)
        self.plate(canvas, (left, METRICS_Y, width, 2 * ICON), BORDER["bottom"])
        for index, (label, value) in enumerate(zip(METRICS, (cpu, gpu, ram, battery))):
            x = left + index * span + RADIUS
            line = (x, METRICS_Y, span - 2 * RADIUS, ICON)
            self.text(canvas, line, label, "caption", "text_secondary")
            value_text = "—" if value is None else f"{value}%"
            self.text(canvas, (x, line[1] + ICON, line[2], ICON),
                      value_text, "body", "text_primary", tabular=True)
            if label == "BATTERY" and charging:
                canvas.icon(_battery_glyph(battery, charging), x + line[2] - ICON, line[1] + ICON,
                            ICON, self.ink("text_secondary"))

        footer = " · ".join(self.agents) + " running" if self.agents else "No agent processes"
        notice_width = 2 * SPACE["dock_icon"] + GAP
        notice_x = right - notice_width
        self.text(canvas, (left, FOOTER_Y, notice_x - left - GRID, FOOTER_HEIGHT),
                  footer, "caption", "text_secondary")
        label = f"Notices ({len(self.notices)})" if self.notices else "Notices"
        self.control(canvas, (notice_x, FOOTER_Y, notice_width, FOOTER_HEIGHT),
                     "notices", "notices", self.notification_list, now, label)

    def close(self):
        for timer in (self.timer, self.control_timer):
            if timer is not None:
                self.root.after_cancel(timer)
        self.worker.close()
        self.telemetry.close()
        self.media.close()
        if self.meter is not None:
            self.meter.close()
