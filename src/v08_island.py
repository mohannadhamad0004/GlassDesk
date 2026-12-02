"""Independent Dynamic Island presentation and interaction state."""

from collections import deque
from datetime import datetime
from time import monotonic

import clock_model
import platform_api
import v08_media
import v08_native as native
import v08_shell as shell
import v08_telemetry as telemetry


COMPACT = (206, 40)
EXPANDED = (416, 202)


def timestamp(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f"{minutes}:{seconds:02d}"


class Island:
    def __init__(self, desktop):
        self.desktop, self.root = desktop, desktop.root
        self.surface = native.Surface("GlassDesk Island", self.paint, desktop.surface_event)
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
        self.meter = None
        self.levels = deque([0.0] * 38, maxlen=38)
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
            self.levels = deque([0.0] * 38, maxlen=38)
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
        duration = min(.6, .23 * 100 / speed) if speed else 0
        elapsed = min(1.0, (monotonic() - start) / duration) if duration else 1.0
        t = elapsed * elapsed * (3 - 2 * elapsed)
        self.progress = initial + (target - initial) * t
        self.desktop.place_island()
        if elapsed < 1 and self.surface.visible:
            native.flush_compositor()
        self.timer = self.root.after(10, self.animate, start, initial) if elapsed < 1 else None

    def paint(self, surface, canvas):
        d = self.desktop
        d.background(surface, canvas)
        width, height = canvas.width, canvas.height
        data = self.media.playback if d.cfg["media_enabled"] else v08_media.Playback()
        colors = d.colors
        accent = colors["accent"]
        expanded_body = height >= 106
        title = (data.title or "Now playing") if data.session else "GlassDesk"
        if expanded_body:
            title = "Now playing" if data.session else "Overview"
        compact_art = data.session and not expanded_body and canvas.artwork(10, 9, 22, self.media.art, 5)
        if not compact_art:
            canvas.plate(10, 9, 22, 22, colors["tile"], 7, 130)
            canvas.text(10, 9, 22, 22, "\ue189" if data.session else "\ue80f",
                        12, accent if data.playing else colors["muted"], 400, True, True)
        show_time = expanded_body or not data.session
        clock_width = 46 if d.cfg["clock_format"] == "12" else 35
        clock_x = width - 52 - clock_width
        canvas.text(39, 0, clock_x - 41 if show_time else width - 99, 40, title, 12,
                    colors["muted"] if expanded_body else colors["text"], 600)
        if show_time:
            clock = clock_model.time_text(datetime.now(), d.cfg["clock_format"], False)
            canvas.text(clock_x, 0, clock_width, 40, clock, 10 if d.cfg["clock_format"] == "12" else 11,
                        colors["muted"], center=True)
        d.button(canvas, width - 55, 5, 25, 30, "⌃" if self.expanded else "⌄", self.toggle, surface)
        d.button(canvas, width - 29, 5, 21, 30, "×", lambda: d.change("notch", False), surface)
        canvas.hit(0, 0, width - 56, 40, lambda: d.defer(self.toggle),
                   lambda: d.defer(self.notification_list))
        if not expanded_body:
            return
        if not data.session or not canvas.artwork(17, 43, 57, self.media.art, 11):
            canvas.plate(17, 43, 57, 57, colors["tile"], 11, 155)
            canvas.text(17, 43, 57, 57, "\ue189", 21, accent, 400, True, True)
        canvas.text(86, 46, width - 219, 27, data.title or ("Untitled track" if data.session else "No media playing"),
                    19, colors["text"], 600)
        subtitle = data.artist if data.session else ("Windows media" if data.available else "Media session unavailable")
        canvas.text(87, 73, width - 221, 20, subtitle, 12, colors["muted"])
        for i, (action, glyph) in enumerate((("previous", "\ue100"),
                                            ("toggle", "\ue103" if data.playing else "\ue102"),
                                            ("next", "\ue101"))):
            x = width - 128 + i * 37
            available = getattr(data, action)
            color = colors["text"] if available else colors["muted"]
            if i == 1:
                canvas.plate(x + 1, 52, 34, 34, colors["tile"], 17, 210 if available else 100)
            if surface.hover == action:
                canvas.plate(x + 1, 52, 34, 34, colors["rim"], 17, 120)
            canvas.text(x, 52, 36, 34, glyph, 17, color, 500, True, True)
            if available:
                canvas.hit(x, 52, 36, 34, lambda action=action: d.defer(self.media.action, action), key=action)
        if height < 140:
            return
        left, right, y = 17, width - 17, 113
        canvas.plate(left, y, right - left, 2.4, colors["line"], 1.2, 150)
        if data.duration:
            ratio = data.elapsed() / data.duration
            canvas.plate(left, y, (right - left) * ratio, 2.4, accent, 1.2, 235)
        if data.playing and self.meter and self.meter.pointer:
            for i, level in enumerate(self.levels):
                if level > .025:
                    x = left + (right - left) * i / len(self.levels)
                    canvas.line(x, y - 3, x, y - 3 - level * 11, accent, 1)
        if data.duration:
            canvas.text(left, 117, 49, 17, timestamp(data.elapsed()), 10, colors["muted"])
            canvas.text(right - 35, 117, 35, 17, timestamp(data.duration), 10, colors["muted"], center=True)
        if height < 190:
            return
        cpu, ram, gpu, battery, charging, _ = self.samples
        canvas.plate(left, 139, right - left, 35, colors["tile"], 10, 90)
        for i, (label, value) in enumerate((("CPU", cpu), ("GPU", gpu), ("RAM", ram), ("Battery", battery))):
            span = (right - left) / 4
            x = left + i * span + 9
            canvas.text(x, 140, span - 11, 12, label, 9, colors["muted"])
            metric = f"{value}%" if value is not None else "—"
            canvas.text(x, 153, span - 11, 19, metric + (" +" if i == 3 and charging else ""),
                        13, colors["text"], 600)
        footer = " · ".join(self.agents) + " running" if self.agents else "No agent processes"
        canvas.text(left, 178, width - 138, 18, footer, 10, colors["muted"])
        label = f"Notices ({len(self.notices)})" if self.notices else "Notices"
        d.button(canvas, width - 101, 175, 88, 23, label, self.notification_list, surface)

    def close(self):
        self.worker.close()
        self.telemetry.close()
        self.media.close()
        if self.meter is not None:
            self.meter.close()
