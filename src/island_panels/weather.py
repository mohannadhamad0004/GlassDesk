"""Current temperature for the city explicitly selected in Settings."""
from functools import partial
import json
from time import monotonic
from urllib.parse import urlencode
from urllib.request import urlopen

from island_host import Panel
from settings_qt.location import city_center
from v08_dock import content_ink, token_color
from v08_shell import Worker
from weather_art import paint_weather
from weather_data import FIELDS, Reading, reading


def temperature(city):
    def fetch(host, path, **params):
        with urlopen(f"https://{host}/{path}?" + urlencode(params), timeout=4) as response:
            return json.loads(response.read(65536))

    # A tuple holds the exact city picked in Settings. Plain text is looked up by name.
    if isinstance(city, tuple):
        name, code = city
        center = city_center(code)
        if not center:
            return "Detect city again"
        place = dict(name=name, latitude=center[2], longitude=center[3])
    else:
        places = fetch("geocoding-api.open-meteo.com", "v1/search", name=city, count=1)
        if not places.get("results"):
            return "City not found"
        place = places["results"][0]
    weather = fetch("api.open-meteo.com", "v1/forecast", latitude=place["latitude"],
                    longitude=place["longitude"], **FIELDS)
    return reading(place["name"].partition(",")[0], weather)


WIDTH = 392


def create(host):
    return WeatherPanel(host)


class WeatherPanel(Panel):
    id = "weather"
    priority = 11

    def __init__(self, host):
        self.host = host
        self.worker = None
        self.city = None
        self.summary = ""
        self.reading = None
        self.due = self.read_at = 0
        self.timer = host.root.after(4000, self.poll)

    def poll(self):
        """Keep the reading current for the widget and the control center."""
        self.timer = self.host.root.after(60000, self.poll)
        widgets = getattr(self.host.desktop, "widgets", None)
        if self.host.current() in (self.id, "toggles") or (widgets and widgets.visible("Weather")):
            self.refresh()

    def changed(self):
        self.host.request_redraw()
        widgets = getattr(self.host.desktop, "widgets", None)
        if widgets is not None and widgets.visible("Weather"):
            widgets.surfaces["Weather"].redraw()

    def refresh(self):
        city = self.host.desktop.cfg.get("weather_city", "")
        code = self.host.desktop.cfg.get("weather_city_id")
        if city and code:
            city = (city, code)
        if city == self.city and monotonic() < self.due:
            return
        if city != self.city:
            self.reading = None
        self.city = city
        if self.reading is None:
            self.summary = "Loading weather…" if city else ""
        self.due = float("inf")
        if city:
            if self.worker is None:
                self.worker = Worker(self.host.root)
            self.worker.submit(partial(temperature, city), partial(self.received, city))

    def received(self, city, result):
        if city != self.city:
            return
        failed = isinstance(result, Exception)
        self.due = monotonic() + (60 if failed else 1800)
        if failed and self.reading and monotonic() - self.read_at < 3 * 3600:
            return  # Keep the last reading through a short network drop.
        self.reading = result if isinstance(result, Reading) else None
        self.read_at = monotonic()
        self.summary = "Weather unavailable" if failed else getattr(result, "summary", result)
        self.changed()

    def size(self, scale):
        return WIDTH, 200 if self.reading else 96

    def on_show(self, host):
        self.refresh()

    def paint(self, host, canvas):
        desktop, weather = host.desktop, self.reading
        ink, _ = token_color(content_ink(desktop, "text_primary"))
        canvas.icon("chevron_left", 16, 21, 13, content_ink(desktop, "icon"))
        canvas.hit(8, 10, 34, 34, partial(host.hide, self.id), key="weather-back")
        canvas.text(42, 15, WIDTH - 60, 24, weather.place if weather else "Weather", 15, ink, 600)
        if weather is None:
            canvas.text(18, 48, WIDTH - 36, 28, self.summary or "Choose a city in Settings", 13, ink)
            return
        paint_weather(canvas, 18, 48, 54, weather.picture, night=weather.night)
        canvas.text(86, 46, 96, 56, f"{weather.temperature}°", 40, ink, 600)
        canvas.text(190, 52, WIDTH - 206, 22, weather.condition, 14, ink, 600)
        host.text(canvas, (190, 74, WIDTH - 206, 20), f"Feels like {weather.feels}°", "body", "text_secondary")
        line, alpha = token_color((*content_ink(desktop, "icon")[:3], .18))
        canvas.plate(18, 110, WIDTH - 36, 1, line, .5, alpha)
        column = (WIDTH - 36) / max(1, len(weather.days))
        for index, day in enumerate(weather.days):
            x = 18 + index * column
            host.text(canvas, (x, 118, column, 18), "Today" if index == 0 else day.label,
                      "body", "text_secondary", center=True)
            paint_weather(canvas, x + (column - 26) / 2, 138, 26, day.picture)
            host.text(canvas, (x, 168, column, 18), f"{day.high}° / {day.low}°", "body", "text_primary",
                      center=True)

    def event(self, host, event, x, y):
        if event == "context":
            host.hide(self.id)
            return True
        return False

    def close(self):
        self.host.root.after_cancel(self.timer)
        if self.worker is not None:
            self.worker.close()
