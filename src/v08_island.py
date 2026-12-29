"""Independent Dynamic Island presentation and interaction state."""

from collections import deque
from datetime import datetime
from functools import cached_property, partial
from time import monotonic

import clock_model
from island_edge import EdgeReveal
from island_host import IslandHost, Panel
from media_scrub import Scrubber, paint_track, timestamp
import platform_api
import theme
import v08_media
import v08_native as native
import v08_shell as shell
import v08_telemetry as telemetry
from v08_dock import FRAME_MS, Transition, content_ink, token_color
from v08_settings import TOKENS
from v08_widgets import _battery_glyph, _music_artwork, _pixel_centered_plates, _widget_text


SPACE, TYPE, MOTION = (TOKENS[name] for name in ("space", "type", "motion"))
BORDER = TOKENS["glass"]["border"]
GRID, PAD, GAP, ICON = (SPACE[name] for name in ("grid", "widget_padding", "widget_gap", "icon_small"))
RADIUS = TOKENS["radius"]["control"]
COMPACT_ART, EXPANDED_ART = 22, 57  # Media thumbnail sizes specified in L2-2.
CONTROL = ICON + 2 * GRID
TRANSPORT = ("previous", "toggle", "next")
GLYPHS = {"expand": "chevron_down", "collapse": "chevron_up", "hide": "close",
          "previous": "previous", "play": "play", "play_solid": "play_solid", "pause": "pause", "next": "next",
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
COMPACT_SIZES = {"Classic": COMPACT, "Studio": (332, 76), "Focus": (256, 46)}
EXPANDED = (len(METRICS) * (SPACE["dock_icon"] + 3 * ICON + 2 * GRID) + 2 * PAD,
            FOOTER_Y + FOOTER_HEIGHT + PAD)
AUDIO_POINTS = (EXPANDED[0] - 2 * PAD) // (2 * GRID + 2 * BORDER["width"])


PLAYER_HEIGHT = 92


def on_solid(rgba):
    """Readable content for a control filled with the text color."""
    return (16, 24, 36, 1.0) if sum(rgba[:3]) > 382 else (255, 255, 255, 1.0)


def metadata_layout(left, right, center, size):
    x = left + size + GAP
    return (x, center - ICON, right - x, ICON), (x, center, right - x, ICON)


class MediaPanel(Panel):
    id = "media"
    priority = 0
    expanded = False

    def __init__(self, host):
        self.host = host

    @cached_property
    def scrub(self):
        return Scrubber(lambda: self.media)

    @property
    def desktop(self):
        return self.host.desktop

    @property
    def surface(self):
        return self.host.surface

    def start(self):
        self.root = self.host.root
        self.media = v08_media.Media(self.root, self.redraw)
        self.telemetry = telemetry.Telemetry()
        self.worker = shell.Worker(self.root)
        self.samples = (None, None, None, None, None, False)
        self.agents = []
        self.notices = deque(maxlen=8)
        self.last_notice = self.last_status = ""
        self.next_agents = 0
        self.sample_pending = False
        self.controls = {}
        self.control_timer = None
        self.meter = None
        self.levels = deque([0.0] * AUDIO_POINTS, maxlen=AUDIO_POINTS)
        self.root.after(650, self.host.refresh)
        self.root.after(140, self.host.refresh_audio)

    def size(self, scale):
        return EXPANDED if self.expanded else self.compact_size()

    def compact_size(self):
        return COMPACT_SIZES.get(self.desktop.cfg.get("island_look"), COMPACT)

    def redraw(self):
        if self.surface.visible and self.host.current() == self.id:
            self.surface.redraw()
        elif self.surface.visible and self.host.current() == "toggles":
            self.host.request_redraw()
        widgets = getattr(self.desktop, "widgets", None)
        if widgets is not None:
            widgets.refresh_data()

    def refresh(self):
        d = self.desktop
        if not d.running:
            return
        fullscreen = d.cfg["suppress_fullscreen"] and native.fullscreen_on(d.area)
        if fullscreen != self.host.fullscreen:
            self.host.fullscreen = fullscreen
            d.layout()
        widgets = getattr(d, "widgets", None)
        music_visible = widgets is not None and widgets.visible("Music")
        telemetry_visible = widgets is not None and widgets.telemetry_visible()
        if d.cfg["media_enabled"] and (self.surface.visible or music_visible):
            self.media.refresh()
            if (d.cfg.get("island_look") == "Studio" and self.surface.visible and not self.expanded
                    and self.host.current() == self.id and self.media.playback.playing
                    and self.media.playback.duration > 0):
                self.surface.redraw()
        media_expanded = self.surface.visible and self.expanded and self.host.current() == self.id
        if (media_expanded or telemetry_visible) and not self.sample_pending:
            self.sample_pending = True
            due = self.next_agents <= monotonic() and media_expanded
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
        self.root.after(1100, self.host.refresh)

    def refresh_audio(self):
        if not self.desktop.running:
            return
        active = (self.desktop.cfg["media_enabled"] and self.surface.visible and self.expanded and
                  self.host.current() == self.id and self.media.playback.playing)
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
        self.root.after(110 if active else 350, self.host.refresh_audio)

    def notify(self, message):
        if message != self.last_notice:
            if getattr(self.host, "edge_reveal", None):
                self.host.edge_reveal.notify()
            self.notices.appendleft(message)
            self.last_notice = message
            self.redraw()

    def notification_list(self):
        import tkinter as tk
        menu = tk.Menu(self.root, tearoff=False)
        if getattr(self.desktop,"search_panel",None):
            from studio_bridge import open_studio
            for page in ("Activities","Clipboard","Files"):
                menu.add_command(label=page,command=lambda page=page:open_studio(self.desktop,page))
            menu.add_separator()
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
        if self.host.current() == self.id:
            self.host._resize()

    def event(self, host, event, x, y):
        if event == "context":
            return False
        if self.scrub_event(event, x, y):
            return True
        surface = self.surface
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
        return False

    def scrubbing(self):
        return self.scrub.active

    def scrub_event(self, event, x, y):
        """Let a progress bar take the pointer before the controls around it."""
        handled, repaint = self.scrub.event(event, x, y)
        if repaint:
            self.surface.redraw()
        return handled

    def on_hide(self, host):
        self.scrub.event("cancel", 0, 0)
        if self.control_timer is not None:
            self.root.after_cancel(self.control_timer)
            self.control_timer = None
        self.controls.clear()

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

    def paint(self, host, canvas):
        d = self.desktop
        self.scrub.track = None
        data = self.media.playback if d.cfg["media_enabled"] else v08_media.Playback()
        left, right = PAD, canvas.width - PAD
        now = monotonic()
        expanded_body = canvas.height >= ART_Y + EXPANDED_ART + PAD
        title = (data.title or "Untitled track") if data.session else "No media playing"
        artist = data.artist if data.session else ("Windows media" if data.available else "Media session unavailable")

        look = d.cfg.get("island_look", "Classic")
        compact_center = (COMPACT[1] if look == "Classic" else canvas.height) / 2
        controls_y = PAD if expanded_body else compact_center - CONTROL / 2
        # Keep the compact hover plate's antialiased edge inside the content inset.
        controls_right = right if expanded_body else right - BORDER["width"]
        controls_x = controls_right - 2 * CONTROL - GRID
        header_end = controls_x - GRID
        if expanded_body:
            clock = self.clock()
            clock_width = 2 * ICON + (ICON if d.cfg["clock_format"] == "12" else 0)
            header_end -= clock_width
            host.text(canvas, (header_end, controls_y, clock_width, CONTROL),
                      clock, "caption", "text_secondary", center=True, tabular=True)
            header_end -= GRID

        if expanded_body:
            label = "Now playing" if data.session else "Overview"
            host.text(canvas, (left, PAD, header_end - left, CONTROL),
                      label, "caption", "text_secondary")
        else:
            if not data.session:
                title, artist = "GlassDesk", self.clock()
            activity = getattr(d, "activity_label", "")
            if isinstance(activity, str) and activity:
                canvas.icon(0xE823, left, compact_center - 8, 16, self.ink("icon"))
                host.text(canvas, (left+26,compact_center-10,header_end-left-26,20),
                          activity,"body","text_primary")
            elif look == "Focus":
                # Retain the original expand and close targets in the one-line view.
                icon = GLYPHS["art"] if data.session else GLYPHS["home"]
                canvas.icon(icon, left, compact_center - 8, 16, self.ink("icon"))
                value = title if data.session else artist
                host.text(canvas, (left + 26, compact_center - 10, header_end - left - 26, 20),
                          value, "body", "text_primary")
            elif look == "Studio":
                art_size = min(44, canvas.height - 2 * GRID)
                host.metadata(canvas, left, header_end, compact_center - 3, art_size,
                              data, title, artist, "title")
                if data.session and data.duration > 0 and canvas.height >= 68:
                    start = left + art_size + GAP
                    width = max(0, header_end - start)
                    paint_track(partial(self.plate, canvas), self.scrub, start, compact_center + 21, width,
                                theme.border()["top"], self.ink("accent"), thickness=4)
            else:
                host.metadata(canvas, left, header_end, compact_center, COMPACT_ART,
                              data, title, artist, "body")

        self.control(canvas, (controls_x, controls_y, CONTROL, CONTROL), "expand",
                     "collapse" if self.expanded else "expand", host.toggle, now)
        self.control(canvas, (controls_right - CONTROL, controls_y, CONTROL, CONTROL), "hide",
                     "hide", lambda: d.change("notch", False), now)
        canvas.hit(0, 0, controls_x, PAD + CONTROL if expanded_body else canvas.height,
                   lambda: d.defer(host.toggle), lambda: d.defer(host.notification_list))
        if not expanded_body:
            return

        button_width = ICON + GAP
        buttons_x = right - len(TRANSPORT) * button_width
        art_center = ART_Y + EXPANDED_ART / 2
        host.metadata(canvas, left, buttons_x - GRID, art_center, EXPANDED_ART,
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
        return content_ink(self.desktop, role)

    def text(self, canvas, bounds, value, style, role, **options):
        font = TYPE[style]
        if font.get("uppercase"):
            value = value.upper()
        _widget_text(canvas, bounds, value, font["size"], font["weight"], role,
                     ink=token_color(self.ink(role)), cache=True, **options)

    def metadata(self, canvas, left, right, center, size, data, title, artist, style):
        top = center - size / 2
        if not (data.session and _music_artwork(canvas, left, top, size, self.media.art, RADIUS)):
            self.plate(canvas, (left, top, size, size), theme.border()["top"])
            icon_x = left + (size - ICON) / 2
            glyph = "art" if data.session or size == EXPANDED_ART else "home"
            canvas.icon(GLYPHS[glyph], icon_x, center - ICON / 2, ICON,
                        self.ink("icon"))
        title_bounds, artist_bounds = metadata_layout(left, right, center, size)
        self.host.text(canvas, title_bounds, title, style, "text_primary")
        self.host.text(canvas, artist_bounds, artist, "label", "label")

    def plate(self, canvas, bounds, rgba, radius=RADIUS):
        color, alpha = token_color(rgba)
        canvas.plate(*bounds, color, radius, alpha)

    def control(self, canvas, bounds, key, glyph, action, now, label=""):
        x, y, width, height = bounds
        transition = self.controls.get(key)
        scale, lift = transition.sample(now, self.desktop.cfg["animation_speed"]) if action and transition else IDLE
        inset_x = width * (1 - scale) / 2
        inset_y = height * (1 - scale) / 2
        visual = (x + inset_x, y + inset_y + lift, width * scale, height * scale)
        if key == "toggle" or lift:
            fill = theme.color("control_fill")
            if action and not self.desktop.contrast and theme.mode() == "light":
                fill = theme.border()["top"]
            self.plate(canvas, visual, fill, min(width, height) * scale / 2 if key == "toggle" else RADIUS * scale)
        role = "text_primary" if action else "text_secondary"
        size = ICON * scale
        icon_x = visual[0] + GRID if label else x + (width - size) / 2
        canvas.icon(GLYPHS[glyph], icon_x, y + (height - size) / 2 + lift, size,
                    self.ink("icon" if action else "text_secondary"))
        if label:
            text_x = icon_x + size + GRID
            self.host.text(canvas, (text_x, visual[1], visual[0] + visual[2] - text_x, visual[3]),
                      label, "body", role)
        if action:
            canvas.hit(*bounds, lambda: self.desktop.defer(action), key=key)

    def paint_progress(self, canvas, left, right, data):
        thickness = 2 * BORDER["width"]
        width = right - left
        accent, accent_alpha = token_color(self.ink("accent"))
        elapsed = self.scrub.elapsed()
        with _pixel_centered_plates(canvas):
            if data.duration:
                paint_track(partial(self.plate, canvas), self.scrub, left, TRACK_Y + thickness / 2, width,
                            theme.border()["top"], self.ink("accent"), thickness=4)
            else:
                self.plate(canvas, (left, TRACK_Y, width, thickness), theme.border()["top"], thickness / 2)
        if data.duration:
            time_width = 3 * ICON
            for x, seconds in ((left, elapsed), (right - time_width, data.duration)):
                self.host.text(canvas, (x, TIMES_Y, time_width, ICON),
                          timestamp(seconds), "caption", "text_secondary", center=x != left, tabular=True)
        if data.playing and self.meter and self.meter.pointer:
            step = width / len(self.levels)
            meter_height = TRACK_Y - GRID - ART_Y - EXPANDED_ART
            for index, level in enumerate(self.levels):
                h = level * meter_height
                if canvas.px(h):
                    x = left + index * step
                    canvas.plate(x, TRACK_Y - GRID - h, thickness, h, accent, thickness / 2,
                                 round(accent_alpha * self.ink("label")[3]))

    def paint_player(self, canvas, x, y, width):
        """The song card in the control centre: large art, transport and a movable time."""
        data = self.media.playback
        motion = self.surface.motion
        ink, primary = self.ink("icon"), self.ink("text_primary")
        height, art = PLAYER_HEIGHT, PLAYER_HEIGHT - 20
        self.plate(canvas, (x, y, width, height), (*ink[:3], .13), 22)
        if not _music_artwork(canvas, x + 10, y + 10, art, self.media.art, 15):
            self.plate(canvas, (x + 10, y + 10, art, art), (*ink[:3], .14), 15)
            canvas.icon(GLYPHS["art"], x + 10 + (art - 28) / 2, y + 10 + (art - 28) / 2, 28, ink)
        right = x + width - 14
        buttons = right - 116
        left = x + art + 24
        fill, _ = token_color(primary)
        room = buttons - left - 8
        canvas.text(left, y + 12, room, 22, data.title or "Untitled track", 15, fill, 600)
        self.host.text(canvas, (left, y + 34, room, 18), data.artist, "label", "text_secondary")
        for index, action in enumerate(TRANSPORT):
            key = ("player", action)
            enabled = getattr(data, action)
            scale = 1 + (MOTION["press_scale"] - 1) * 3 * motion.press(key)
            size = 40 * scale if action == "toggle" else 34 * scale
            center_x, center_y = buttons + 18 + index * 40, y + 32
            bounds = center_x - size / 2, center_y - size / 2, size, size
            glyph = ("pause" if data.playing else "play_solid") if action == "toggle" else action
            color = ink if enabled else (*ink[:3], .38)
            if action == "toggle" and enabled:
                self.plate(canvas, bounds, (*primary[:3], .94), size / 2)
                color = on_solid(primary)
            elif motion.hover(key) and enabled:
                self.plate(canvas, bounds, (*ink[:3], .16 * motion.hover(key)), size / 2)
            extent = 17 * scale
            canvas.icon(GLYPHS[glyph], center_x - extent / 2, center_y - extent / 2, extent, color)
            if enabled:
                canvas.hit(center_x - 20, center_y - 20, 40, 40,
                           lambda action=action: self.desktop.defer(self.media.action, action), key=key)
        if data.duration > 0:
            stamps = (timestamp(self.scrub.elapsed()), timestamp(data.duration))
            space = 34 if max(map(len, stamps)) < 6 else 48
            row = y + height - 20
            for start, stamp in ((left, stamps[0]), (right - space, stamps[1])):
                self.host.text(canvas, (start, row - 9, space, 18), stamp, "body", "text_secondary",
                               center=start != left, tabular=True)
            paint_track(partial(self.plate, canvas), self.scrub, left + space + 6, row,
                        right - left - 2 * space - 12, (*ink[:3], .28), primary)

    def paint_status(self, canvas, left, right, now):
        cpu, ram, gpu, battery, charging, _ = self.samples
        width = right - left
        span = width / len(METRICS)
        self.plate(canvas, (left, METRICS_Y, width, 2 * ICON), theme.sheen()["top"])
        for index, (label, value) in enumerate(zip(METRICS, (cpu, gpu, ram, battery))):
            x = left + index * span + RADIUS
            line = (x, METRICS_Y, span - 2 * RADIUS, ICON)
            self.host.text(canvas, line, label, "caption", "text_secondary")
            value_text = "—" if value is None else f"{value}%"
            self.host.text(canvas, (x, line[1] + ICON, line[2], ICON),
                      value_text, "body", "text_primary", tabular=True)
            if label == "BATTERY" and charging:
                canvas.icon(_battery_glyph(battery, charging), x + line[2] - ICON, line[1] + ICON,
                            ICON, self.ink("icon"))

        footer = " · ".join(self.agents) + " running" if self.agents else "No agent processes"
        notice_width = 2 * SPACE["dock_icon"] + GAP
        notice_x = right - notice_width
        self.host.text(canvas, (left, FOOTER_Y, notice_x - left - GRID, FOOTER_HEIGHT),
                  footer, "caption", "text_secondary")
        label = f"Notices ({len(self.notices)})" if self.notices else "Notices"
        self.control(canvas, (notice_x, FOOTER_Y, notice_width, FOOTER_HEIGHT),
                     "notices", "notices", self.host.notification_list, now, label)

    def close(self):
        self.worker.close()
        self.telemetry.close()
        self.media.close()
        if self.meter is not None:
            self.meter.close()


def _media_property(name):
    """Expose the media model to widgets and existing off-screen renderers."""
    return property(lambda island: getattr(island.media_panel, name),
                    lambda island, value: setattr(island.media_panel, name, value))


class Island(IslandHost):
    """Desktop controller with the built-in media panel and shared media model."""

    media = _media_property("media")
    worker = _media_property("worker")
    samples = _media_property("samples")
    expanded = _media_property("expanded")
    controls = _media_property("controls")
    agents = _media_property("agents")
    notices = _media_property("notices")
    meter = _media_property("meter")
    levels = _media_property("levels")
    progress = 0.0

    def __init__(self, desktop):
        super().__init__(desktop)
        self.media_panel.start()
        self.register(self.media_panel)
        self.discover_panels()
        self.edge_reveal = EdgeReveal(self) if "island_trigger" in desktop.cfg else None

    def close(self):
        if getattr(self, "edge_reveal", None):
            self.edge_reveal.close()
        super().close()

    @cached_property
    def media_panel(self):
        return MediaPanel(self)

    def dimensions(self):
        if not hasattr(self, "_size"):
            # Off-screen callers can sample a legacy media frame without a HWND.
            return tuple(round(a + (b - a) * self.progress) for a, b in zip(COMPACT, EXPANDED))
        return super().dimensions()

    def paint(self, surface, canvas):
        if not hasattr(self, "_panels"):
            self.desktop.background(surface, canvas)
            self.media_panel.paint(self, canvas)
        else:
            super().paint(surface, canvas)

    def refresh(self):
        self.media_panel.refresh()

    def refresh_audio(self):
        self.media_panel.refresh_audio()

    def toggle(self):
        self.media_panel.toggle()

    def notification_list(self):
        self.media_panel.notification_list()

    def text(self, canvas, bounds, value, style, role, **options):
        self.media_panel.text(canvas, bounds, value, style, role, **options)

    def metadata(self, canvas, left, right, center, size, data, title, artist, style):
        self.media_panel.metadata(canvas, left, right, center, size, data, title, artist, style)
