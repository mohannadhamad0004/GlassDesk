"""Current weather and a short forecast for the city chosen in Settings.

Open-Meteo needs no account. GlassDesk sends it only the chosen city's name or
coordinates. It never looks up the computer's own location.
"""

from dataclasses import dataclass
from datetime import date


# WMO weather codes, grouped into the conditions people name.
_CONDITIONS = (
    ((0,), "Clear", "sun"), ((1,), "Mostly clear", "sun"), ((2,), "Partly cloudy", "partly"),
    ((3,), "Cloudy", "cloud"), ((45, 48), "Fog", "fog"), ((51, 53, 55, 56, 57), "Drizzle", "rain"),
    ((61, 63, 65, 66, 67), "Rain", "rain"), ((71, 73, 75, 77), "Snow", "snow"),
    ((80, 81, 82), "Showers", "rain"), ((85, 86), "Snow showers", "snow"),
    ((95, 96, 99), "Thunderstorm", "storm"),
)


def condition(code):
    for codes, label, picture in _CONDITIONS:
        if code in codes:
            return label, picture
    return "Weather", "cloud"


@dataclass(frozen=True)
class Day:
    label: str
    picture: str
    high: int
    low: int


@dataclass(frozen=True)
class Reading:
    place: str
    temperature: int
    feels: int
    condition: str
    picture: str
    night: bool
    days: tuple = ()

    @property
    def summary(self):
        return f"{self.place}  {self.temperature} °C"


FIELDS = dict(current="temperature_2m,apparent_temperature,weather_code,is_day",
              daily="weather_code,temperature_2m_max,temperature_2m_min",
              temperature_unit="celsius", timezone="auto", forecast_days=5)


def reading(place, data):
    """Turn one Open-Meteo forecast into the values GlassDesk shows."""
    current, daily = data["current"], data.get("daily", {})
    days = tuple(
        Day(date.fromisoformat(day).strftime("%a"), condition(code)[1], round(high), round(low))
        for day, code, high, low in zip(daily.get("time", ()), daily.get("weather_code", ()),
                                        daily.get("temperature_2m_max", ()), daily.get("temperature_2m_min", ()))
        if None not in (code, high, low))
    label, picture = condition(current.get("weather_code"))
    temperature = current["temperature_2m"]
    feels = current.get("apparent_temperature")
    return Reading(place, round(temperature), round(temperature if feels is None else feels),
                   label, picture, current.get("is_day") == 0, days)
