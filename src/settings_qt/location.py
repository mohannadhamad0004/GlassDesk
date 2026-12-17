"""One-shot Windows location. Only the matched public city survives the lookup."""
from functools import lru_cache
import gzip
import math
import os
from pathlib import Path
import subprocess


_QUERY = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Device
$watch = New-Object System.Device.Location.GeoCoordinateWatcher
try {
    if (!$watch.TryStart($false, [TimeSpan]::FromSeconds(8))) { exit 2 }
    $limit = [DateTime]::UtcNow.AddSeconds(5)
    while ($watch.Position.Location.IsUnknown -and [DateTime]::UtcNow -lt $limit) {
        Start-Sleep -Milliseconds 150
    }
    $point = $watch.Position.Location
    if ($point.IsUnknown) { exit 3 }
    $point.Latitude.ToString([Globalization.CultureInfo]::InvariantCulture)
    $point.Longitude.ToString([Globalization.CultureInfo]::InvariantCulture)
} finally {
    $watch.Stop()
    $watch.Dispose()
}
"""


def _cities():
    with gzip.open(Path(__file__).with_name("cities.tsv.gz"), "rt", encoding="utf-8") as data:
        for row in data:
            code, name, country, lat, lon, population = row.rstrip("\n").split("\t")
            yield code, name, country, float(lat), float(lon), int(population)


def nearest_city(lat, lon):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Windows did not provide a valid location. Enter a city instead.")
    longitude_scale = math.cos(math.radians(lat))
    def distance(city):
        delta = (city[4] - lon + 180) % 360 - 180
        return (city[3] - lat) ** 2 + (delta * longitude_scale) ** 2
    # Prefer a city center to a small borough when both fall within the
    # uncertainty of a typical network location fix (about one kilometre).
    def score(city):
        weight = min(1, city[5] / 1_000_000)
        return distance(city) - weight * (1 / 111) ** 2
    city = min(_cities(), key=score)
    if distance(city) > 1:
        raise ValueError("No nearby city found. Enter your city instead.")
    return city[0], f"{city[1]}, {city[2]}"


@lru_cache(maxsize=4)
def city_center(code):
    return next((city[1:5] for city in _cities() if city[0] == code), None)


def locate():
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        result = subprocess.run([str(powershell), "-NoLogo", "-NoProfile", "-NonInteractive",
                                 "-Command", _QUERY], capture_output=True, timeout=17,
                                creationflags=subprocess.CREATE_NO_WINDOW, check=True)
        lat, lon = result.stdout.split()
        point = float(lat), float(lon)
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ValueError("Location unavailable. Allow desktop location access in Windows or enter a city.") from None
    return nearest_city(*point)
