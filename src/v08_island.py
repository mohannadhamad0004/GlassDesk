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


COMPACT = (248, 46)
EXPANDED = (406, 211)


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
        fullscreen = native.fullscreen_on(d.area)
        if fullscreen != self.fullscreen:
            self.fullscreen = fullscreen
            d.place_island()
            if hasattr(d, "widgets"):
                d.widgets.layout()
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

            def sample():
                return self.telemetry.sample(), platform_api.agent_processes() if due else None

            def loaded(result):
                self.sample_pending = False
                if not isinstance(result, Exception):
                    values, agents = result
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
        title = (data.title or "Now playing") if data.session else "GlassDesk"
        accent = "#78ded7" if not d.light else "#195e64"
        canvas.ellipse(13, 19, 7, accent if data.playing else d.colors["rim"])
        canvas.text(28, 0, width - 143, 45, title, 14, d.colors["text"], 600)
        time = clock_model.time_text(datetime.now(), d.cfg["clock_format"], False)
        canvas.text(width - 125, 0, 57, 45, time, 12, d.colors["muted"], 500, True)
        d.button(canvas, width - 64, 7, 28, 30, "−" if self.expanded else "+", self.toggle, surface)
        d.button(canvas, width - 34, 7, 25, 30, "×", lambda: d.change("notch", False), surface)
        canvas.hit(0, 0, width - 68, 44, lambda: d.defer(self.toggle),
                   lambda: d.defer(self.notification_list))
        if height < 112:
            return
        canvas.line(16, 45, width - 16, 45, d.colors["rim"])
        if not data.session or not canvas.artwork(16, 56, 51, self.media.art):
            canvas.box(16, 56, 51, 51, d.colors["tile"], 9)
            canvas.text(16, 56, 51, 51, "\ue189", 23, accent, 400, True, True)
        canvas.text(80, 51, width - 232, 29, data.title or ("Untitled track" if data.session else "No media playing"),
                    15, d.colors["text"], 600)
        subtitle = data.artist if data.session else ("Windows media" if data.available else "Media session unavailable")
        canvas.text(80, 79, width - 228, 24, subtitle, 12, d.colors["muted"])
        for i, (action, glyph) in enumerate((("previous", "\ue100"),
                                            ("toggle", "\ue103" if data.playing else "\ue102"),
                                            ("next", "\ue101"))):
            x = width - 122 + i * 35
            color = d.colors["text"] if getattr(data, action) else d.colors["muted"]
            canvas.text(x, 61, 31, 34, glyph, 19, color, 500, True, True)
            if getattr(data, action):
                canvas.hit(x, 61, 31, 34, lambda action=action: d.defer(self.media.action, action))
        if height < 153:
            return
        edge = width - 16
        y = 123
        canvas.line(16, y, edge, y, d.colors["rim"], 2)
        if data.duration:
            ratio = data.elapsed() / data.duration
            canvas.line(16, y, 16 + (edge - 16) * ratio, y, accent, 2)
        if data.playing and self.meter and self.meter.pointer:
            for i, level in enumerate(self.levels):
                x = 16 + (edge - 16) * i / 38
                canvas.line(x, y - 3, x, y - 3 - level * 14, accent, 2)
        canvas.text(16, 127, 59, 18, timestamp(data.elapsed()) if data.duration else "—",
                    10, d.colors["muted"])
        canvas.text(edge - 58, 127, 58, 18, timestamp(data.duration) if data.duration else "—",
                    10, d.colors["muted"], center=True)
        if height < 195:
            return
        cpu, ram, gpu, battery, charging, _ = self.samples
        labels = [f"{name} {value}%" if value is not None else f"{name} —"
                  for name, value in (("CPU", cpu), ("GPU", gpu), ("RAM", ram), ("Battery", battery))]
        if charging:
            labels[-1] += " +"
        for i, label in enumerate(labels):
            x = 16 + i * (width - 32) / 4
            canvas.text(x, 149, (width - 32) / 4, 20, label, 11, d.colors["text"], 600)
        footer = " · ".join(self.agents) + " running" if self.agents else "No agent processes"
        canvas.text(16, 177, width - 135, 23, footer, 11, d.colors["muted"])
        label = f"Notices ({len(self.notices)})" if self.notices else "Notices"
        d.button(canvas, width - 107, 174, 92, 28, label, self.notification_list, surface)

    def close(self):
        self.worker.close()
        self.telemetry.close()
        self.media.close()
        if self.meter is not None:
            self.meter.close()
