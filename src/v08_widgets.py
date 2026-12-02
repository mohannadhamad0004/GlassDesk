"""Independent desktop widgets with shared media and telemetry data."""

import calendar
from datetime import datetime
from math import cos, pi, sin
import tkinter as tk

import clock_model
import v08_native as native
import v08_settings as settings
import v08_shell as shell


DIMENSIONS = {
    "Clock": (218, 112), "Date": (212, 104), "Calendar": (268, 218),
    "Performance": (228, 152), "Network": (204, 106), "Battery": (204, 106),
    "Music": (278, 146),
}


def constrain(box, width, height):
    x, y, w, h = box
    w = min(width, max(156, min(480, round(w))))
    h = min(height, max(100, min(420, round(h))))
    return {
        "x": min(width - w, max(0, round(x))),
        "y": min(height - h, max(0, round(y))),
        "w": w, "h": h,
    }


class Widgets:
    def __init__(self, desktop):
        self.desktop = desktop
        self.surfaces = {
            name: native.Surface(f"GlassDesk {name}",
                                 lambda surface, canvas, name=name: self.paint(name, surface, canvas),
                                 lambda event, surface, x, y, name=name: self.event(name, event, surface, x, y))
            for name in settings.WIDGETS
        }
        self.drag = None
        self.frame = None
        self.pending = False
        self.calendar_month = None
        self.selected_day = 0

    def visible(self, name):
        return self.surfaces[name].visible

    def telemetry_visible(self):
        return any(self.visible(name) for name in ("Performance", "Battery", "Network"))

    def shown(self, name):
        return self.desktop.cfg["widget_layout"].get(name, {}).get("show", name == "Clock")

    def limits(self):
        d = self.desktop
        left, top, right, bottom = d.area
        return round((right - left) / d.scale), round((bottom - top) / d.scale)

    def geometry(self, name):
        d = self.desktop
        width, height = self.limits()
        i = settings.WIDGETS.index(name)
        w, h = DIMENSIONS[name]
        x = width - w - 24 if d.cfg["clock_side"] == "right" else 24
        column = i // 3
        x += (-294 if d.cfg["clock_side"] == "right" else 294) * column
        y = 94 + (i % 3) * 229
        saved = d.cfg["widget_layout"].get(name, {})
        return constrain((saved.get("x", x), saved.get("y", y),
                          saved.get("w", w), saved.get("h", h)), width, height)

    def layout(self):
        d = self.desktop
        for name, surface in self.surfaces.items():
            if d.cfg["widget"] and d.summoned and self.shown(name) and not d.island_controller.fullscreen:
                self.place(name, self.geometry(name))
            else:
                surface.hide()

    def place(self, name, box):
        d = self.desktop
        left, top = d.area[:2]
        self.surfaces[name].place(left + round(box["x"] * d.scale), top + round(box["y"] * d.scale),
                                  box["w"], box["h"], d.scale, d.cfg["clock_topmost"])

    def refresh_data(self):
        for name in ("Performance", "Battery", "Network", "Music"):
            if self.visible(name):
                self.surfaces[name].redraw()

    def tick(self, minute_changed):
        for name in ("Clock", "Date", "Calendar"):
            if self.visible(name) and (minute_changed or (name == "Clock" and self.desktop.cfg["clock_seconds"])):
                self.surfaces[name].redraw()

    def change_widget(self, name, **values):
        layout = {key: dict(value) for key, value in self.desktop.cfg["widget_layout"].items()}
        layout.setdefault(name, {}).update(values)
        self.desktop.change("widget_layout", layout)
        self.desktop.sync_widget_controls()

    def event(self, name, event, surface, x, y):
        d = self.desktop
        d.surface_event(event, surface, x, y)
        if event == "context":
            d.defer(self.menu, name)
            return True
        if event == "cancel":
            if self.drag and self.drag[0] == name:
                self.drag = self.frame = None
                d.defer(self.layout)
            return
        if event not in ("down", "move", "up") or not surface.position:
            return
        left, top, w, h = surface.position
        px, py = left + x * d.scale, top + y * d.scale
        if event == "down" and not d.cfg["widgets_locked"]:
            resizing = x >= w / d.scale - 22 and y >= h / d.scale - 22
            moving = 0 <= y < 28 and not any(hit[0] <= x < hit[2] and hit[1] <= y < hit[3] for hit in surface.hits)
            if resizing or moving:
                self.drag = name, px, py, self.geometry(name), resizing
                return True
        if event in ("move", "up") and self.drag and self.drag[0] == name:
            _, start_x, start_y, origin, resizing = self.drag
            dx, dy = (px - start_x) / d.scale, (py - start_y) / d.scale
            x, y, w, h = (origin[k] for k in ("x", "y", "w", "h"))
            box = (x, y, w + dx, h + dy) if resizing else (x + dx, y + dy, w, h)
            self.frame = name, constrain(box, *self.limits())
            if event == "up":
                self.drag = None
                name, box = self.frame
                self.frame = None
                d.defer(self.save_geometry, name, box)
            elif not self.pending:
                self.pending = True
                d.defer(self.paint_frame)
            return True

    def paint_frame(self):
        self.pending = False
        if self.frame is not None:
            self.place(*self.frame)

    def save_geometry(self, name, box):
        self.change_widget(name, **box)

    def menu(self, name):
        d = self.desktop
        menu = tk.Menu(d.root, tearoff=False)
        menu.add_command(label=f"Hide {name}", command=lambda: self.change_widget(name, show=False))
        label = "Unlock widgets" if d.cfg["widgets_locked"] else "Lock widgets"
        menu.add_command(label=label, command=lambda: d.change("widgets_locked", not d.cfg["widgets_locked"]))
        menu.add_separator()
        menu.add_command(label="GlassDesk Settings", command=d.open_settings)
        d.dock_controller.popup(menu)

    def paint(self, name, surface, canvas):
        d = self.desktop
        d.background(surface, canvas)
        canvas.text(15, 3, canvas.width - 30, 24, name, 11, d.colors["muted"], 600)
        now = datetime.now()
        if name == "Clock":
            self.clock(surface, canvas, now)
        elif name == "Date":
            canvas.text(14, 27, canvas.width - 28, 34, now.strftime("%A"), 23, d.colors["text"], 600)
            date = clock_model.date_text(now, "short" if d.cfg["date_format"] == "full" else d.cfg["date_format"])
            canvas.text(15, 64, canvas.width - 30, 26, date, 14, d.colors["muted"])
        elif name == "Calendar":
            self.calendar(surface, canvas, now)
        elif name == "Music":
            self.music(surface, canvas)
        else:
            self.system(name, surface, canvas)
        if not d.cfg["widgets_locked"]:
            end_x, end_y = canvas.width - 7, canvas.height - 7
            for length in (4, 8, 12):
                canvas.line(end_x - length, end_y, end_x, end_y - length, d.colors["rim"])

    def clock(self, surface, canvas, now):
        d = self.desktop
        seconds = d.cfg["clock_seconds"]
        expanded = d.cfg["clock_mode"] == "expanded"
        if d.cfg["clock_face"] == "analog":
            r = min(canvas.width * .24, (canvas.height - (52 if expanded else 34)) / 2)
            x, y = canvas.width / 2, 27 + r
            canvas.plate(x - r, y - r, r * 2, r * 2, d.colors["tile"], r, 169)
            for i in range(12):
                angle = pi * i / 6
                distance = r - 5
                canvas.ellipse(x + sin(angle) * distance - 1, y - cos(angle) * distance - 1, 2,
                               d.colors["muted"])
            hands = [(now.hour * 5 + now.minute / 12, .46, 3),
                     (now.minute + now.second / 60, .69, 2)]
            if seconds:
                hands.append((now.second, .79, 1))
            for unit, length, line_width in hands:
                angle = pi * unit / 30
                canvas.line(x, y, x + sin(angle) * r * length, y - cos(angle) * r * length,
                            d.colors["text"], line_width)
        else:
            size = min(35, max(18, int((canvas.width - 24) / (8 if seconds else 6))))
            value = clock_model.time_text(now, d.cfg["clock_format"], seconds)
            canvas.text(13, 27, canvas.width - 26, canvas.height - (57 if expanded else 36), value,
                        size, d.colors["text"], 600, True)
        if expanded:
            canvas.text(9, canvas.height - 28, canvas.width - 18, 22,
                        clock_model.date_text(now, d.cfg["date_format"]), 11, d.colors["muted"], center=True)

    def calendar(self, surface, canvas, now):
        d = self.desktop
        year, month = self.calendar_month or (now.year, now.month)
        sunday = d.cfg["week_sunday"]
        width = (canvas.width - 22) / 7
        step = (canvas.height - 58) / 6
        canvas.text(13, 23, canvas.width - 90, 24, f"{calendar.month_abbr[month]} {year}", 17, d.colors["text"], 600)
        d.button(canvas, canvas.width - 68, 20, 26, 27, "‹", lambda: self.shift(-1), surface)
        d.button(canvas, canvas.width - 38, 20, 26, 27, "›", lambda: self.shift(1), surface)
        weekdays = "SMTWTFS" if sunday else "MTWTFSS"
        for i, weekday in enumerate(weekdays):
            canvas.text(11 + i * width, 45, width, 14, weekday, 9, d.colors["muted"], center=True)
        for row_index, row in enumerate(clock_model.month_rows(year, month, sunday)):
            for i, day in enumerate(row):
                if not day:
                    continue
                x, y = 11 + i * width, 58 + row_index * step
                today = (year, month, day) == (now.year, now.month, now.day)
                if today or self.selected_day == day:
                    canvas.plate(x + 3, y + 1, width - 6, step - 2, d.colors["tile"], 9, 190)
                canvas.text(x, y, width, step, str(day), 11 if step > 13 else 8,
                            d.colors["accent"] if today else d.colors["text"], 700 if today else 400, True)
                canvas.hit(x, y, width, step, lambda day=day: d.defer(self.select, day))

    def shift(self, delta):
        now = datetime.now()
        self.calendar_month = clock_model.month_shift(*(self.calendar_month or (now.year, now.month)), delta)
        self.select(0)

    def select(self, day):
        self.selected_day = day
        self.surfaces["Calendar"].redraw()

    def music(self, surface, canvas):
        d = self.desktop
        media = d.island_controller.media
        data = media.playback
        playing = d.cfg["media_enabled"] and data.session
        if not playing or not canvas.artwork(14, 31, 49, media.art, 9):
            canvas.plate(14, 31, 49, 49, d.colors["tile"], 9, 145)
            canvas.text(14, 31, 49, 49, "\ue189", 22, d.colors["text"], 500, True, True)
        canvas.text(74, 30, canvas.width - 85, 25, data.title if playing else "No media playing",
                    14, d.colors["text"], 600)
        if playing:
            canvas.text(74, 53, canvas.width - 85, 20, data.artist, 11, d.colors["muted"])
        bar_y = canvas.height - 40
        canvas.plate(73, bar_y - 7, canvas.width - 87, 2, d.colors["line"], 1, 125)
        if playing and data.duration:
            canvas.plate(73, bar_y - 7, (canvas.width - 87) * data.elapsed() / data.duration,
                         2, d.colors["accent"], 1, 228)
        for i, (action, glyph) in enumerate((("previous", "\ue100"), ("toggle", "\ue103" if data.playing else "\ue102"),
                                            ("next", "\ue101"))):
            if playing and getattr(data, action):
                d.button(canvas, canvas.width / 2 - 45 + i * 30, bar_y, 30, 27,
                         glyph, lambda action=action: media.action(action), surface, glyph=True)

    def system(self, name, surface, canvas):
        d = self.desktop
        cpu, ram, gpu, battery, charging, connected = d.island_controller.samples
        width = canvas.width - 30
        if name == "Performance":
            step = (canvas.height - 37) / 3
            for i, (label, value) in enumerate((("CPU", cpu), ("GPU", gpu), ("RAM", ram))):
                y = 26 + i * step
                canvas.text(15, y, width - 50, 17, label, 11, d.colors["text"], 600)
                canvas.text(canvas.width - 55, y, 40, 17, "—" if value is None else f"{value}%",
                            11, d.colors["muted"], center=True)
                canvas.plate(16, y + step - 8, width - 1, 2.4, d.colors["line"], 1.2, 110)
                if value is not None:
                    canvas.plate(16, y + step - 8, (width - 1) * value / 100, 2.4,
                                 d.colors["accent"], 1.2, 218)
        else:
            if name == "Battery":
                value = "Unavailable" if battery is None else f"{battery}%"
                detail = "Charging" if charging else "Power settings"
                page = "batterysaver"
            else:
                value = "Connected" if connected else "Offline"
                detail, page = "Network settings", "network-status"
            canvas.text(15, 25, width, 37, value, 21, d.colors["text"], 600)
            d.button(canvas, 13, 64, width, 24, detail, lambda: shell.open_setting(page), surface)
