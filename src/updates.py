"""Compare this build with the latest GitHub release, only when the user asks."""

import json
import os
import re
from urllib.request import Request, urlopen


PROJECT = "https://github.com/mohannadhamad0004/GlassDesk"
LATEST = "https://api.github.com/repos/mohannadhamad0004/GlassDesk/releases/latest"


def current():
    return os.environ.get("GLASSDESK_VERSION") or "development build"


def number(version):
    """Return a comparable version, or None for anything else."""
    match = re.fullmatch(r"v?(\d+(?:\.\d+){0,3})", version.strip())
    if not match:
        return None
    parts = [int(part) for part in match[1].split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


def check():
    """Return one sentence that describes the result."""
    request = Request(LATEST, headers={"Accept": "application/vnd.github+json", "User-Agent": "GlassDesk"})
    with urlopen(request, timeout=8) as response:
        tag = str(json.loads(response.read(1 << 20)).get("tag_name", ""))
    latest, installed = number(tag), number(current())
    if latest is None:
        return "No published version was found"
    if installed is None or latest > installed:
        return f"{tag} is available to download"
    return "You have the latest version"
