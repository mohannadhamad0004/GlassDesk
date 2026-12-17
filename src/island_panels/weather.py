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


def temperature(city):
    def fetch(host, path, **params):
        with urlopen(f"https://{host}/{path}?" + urlencode(params), timeout=4) as response:
            return json.loads(response.read(65536))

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
                    longitude=place["longitude"], current="temperature_2m", temperature_unit="celsius")
    return f'{place["name"]}  {weather["current"]["temperature_2m"]:.0f} °C'


def create(host):
    return WeatherPanel(host)


class WeatherPanel(Panel):
    id = "weather"
    priority = 10

    def __init__(self, host):
        self.host = host
        self.worker = None
        self.city = None
        self.summary = ""
        self.due = 0

    def refresh(self):
        city = self.host.desktop.cfg.get("weather_city", "")
        code = self.host.desktop.cfg.get("weather_city_id")
        if city and code:
            city = (city, code)
        if city == self.city and monotonic() < self.due:
            return
        self.city = city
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
        self.summary = "Weather unavailable" if failed else result
        self.host.request_redraw()

    def size(self, scale):
        return 320, 56

    def on_show(self, host):
        self.refresh()

    def paint(self, host, canvas):
        text = token_color(content_ink(host.desktop, "text_primary"))[0]
        canvas.text(16, 16, 288, 24, self.summary or "Choose a city in Settings", 15, text, 600)

    def close(self):
        if self.worker is not None:
            self.worker.close()
