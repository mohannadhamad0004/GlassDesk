"""Local search categories, ranking, and bounded Windows Index access."""

from contextlib import suppress
from dataclasses import dataclass
import json
import ntpath
import os
from pathlib import Path
import re
import subprocess
from threading import Lock, Timer, current_thread
from urllib.parse import urlencode, urlsplit

import app_catalog


SETTINGS = (
    ("Display", "display"), ("Sound", "sound"), ("Bluetooth and devices", "bluetooth"),
    ("Wi-Fi", "network-wifi"), ("Network and internet", "network-status"),
    ("Power and battery", "powersleep"), ("Windows Update", "windowsupdate"),
    ("Personalization", "personalization"), ("Taskbar", "taskbar"),
    ("Apps and installed apps", "appsfeatures"), ("Default apps", "defaultapps"),
    ("Privacy and security", "privacy"), ("Accessibility", "easeofaccess"),
    ("Storage", "storagesense"), ("Date and time", "dateandtime"),
    ("Notifications", "notifications"), ("Startup apps", "startupapps"),
    ("Windows Security", "windowsdefender"), ("Printers and scanners", "printers"),
)

CATEGORIES = ("Pinned", "Desktop apps", "Store apps", "Windows settings", "Files and folders", "Recent", "Web")


@dataclass(frozen=True)
class Result:
    name: str
    target: str
    category: str
    description: str = ""

    @property
    def pinnable(self):
        return self.category not in ("Windows settings", "GlassDesk") and not self.description == "Web search"

    @property
    def location(self):
        if self.category != "Recent" and re.match(r"^[A-Za-z]:[\\/]", self.target):
            return ntpath.dirname(self.target.rstrip("\\/"))
        return ""


def website(query):
    candidate = query if "://" in query else "https://" + query
    try:
        parsed = urlsplit(candidate)
        host = parsed.hostname
        if (host and "." in host and not parsed.username and not parsed.password and
                not re.match(r"^[A-Za-z]:[\\/]", query) and app_catalog.is_web_link(candidate)):
            return candidate
    except ValueError:
        pass
    return ""


def recent_items():
    if not os.environ.get("APPDATA"):
        return []
    root = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Recent"
    entries = []
    try:
        for item in root.glob("*.lnk"):
            try:
                entries.append((item.stat().st_mtime, item))
            except OSError:
                continue
    except OSError:
        return []
    return [Result(item.stem, str(item), "Recent")
            for _, item in sorted(entries, reverse=True)[:100]]


def discover():
    return [
        Result(item["name"], item["path"],
               "Store apps" if app_catalog.is_app_id(item["path"]) and "!" in item["path"] else "Desktop apps")
        for item in app_catalog.discover()
    ]


def results_for(query, pins, applications, indexed, recent, web_enabled):
    query = query.strip()
    words = query.casefold().split()
    items = [Result(pin["name"], pin["path"], "Pinned") for pin in pins]
    items.extend(applications)
    if words:
        items.extend(Result(name, "ms-settings:" + page, "Windows settings") for name, page in SETTINGS)
        items.extend(indexed)
        items.extend(recent)
    elif not items:
        items.extend(recent[:8])
    matches = []
    seen = set()
    for category in CATEGORIES:
        group = [item for item in items if item.category == category and all(
            word in f"{item.name} {item.description}".casefold() for word in words)]
        group.sort(key=lambda item: (not item.name.casefold().startswith(query.casefold()), item.name.casefold()))
        count = 0
        for item in group:
            identity = app_catalog.path_key(item.target)
            if identity not in seen:
                matches.append(item)
                seen.add(identity)
                count += 1
                if count >= (6 if words else 5):
                    break
    target = website(query) if query else ""
    if target and app_catalog.path_key(target) not in seen:
        matches.append(Result(query, target, "Web", "Open website"))
    if query and web_enabled and not target:
        matches.append(Result("Search the web for " + query, "https://www.bing.com/search?" + urlencode({"q": query}),
                              "Web", "Web search"))
    return matches


class Index:
    idle_seconds = 1
    query_timeout = 8

    def __init__(self):
        self.process = None
        self.closed = False
        self.lock = Lock()
        self.query_lock = Lock()
        self.timer = None

    def query(self, query):
        with self.query_lock:
            with self.lock:
                if self.closed:
                    return False, []
                if self.process is not None and self.process.poll() is not None:
                    self._stop()
                if self.process is None:
                    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
                    self.process = subprocess.Popen(
                        [str(exe), "-NoProfile", "-NonInteractive", "-File",
                         str(Path(__file__).with_name("v09_index.ps1"))],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
                process = self.process
                self._expire_after(self.query_timeout, graceful=False)
            try:
                process.stdin.write(" ".join(query.split())[:180] + "\n")
                process.stdin.flush()
                reply = json.loads(process.stdout.readline(180000))
            except (OSError, ValueError):
                with self.lock:
                    if self.process is process:
                        self._stop()
                return False, []
            with self.lock:
                if self.process is not process:
                    return False, []
                # Keep the connection warm for nearby keystrokes only.
                self._expire_after(self.idle_seconds, graceful=True)

        import ctypes as C
        drive_type = C.windll.kernel32.GetDriveTypeW
        files = []
        for item in reply["items"]:
            target = item["path"]
            if re.match(r"^[A-Za-z]:[\\/]", target) and drive_type(target[:3]) in (2, 3, 5, 6):
                files.append(Result(item["name"], target, "Files and folders", target))
        return reply["available"], files

    def _expire_after(self, seconds, *, graceful):
        if self.timer:
            self.timer.cancel()
        self.timer = Timer(seconds, self._expire, args=(graceful,))
        self.timer.daemon = True
        self.timer.start()

    def _expire(self, graceful):
        with self.lock:
            if self.timer is current_thread():
                self._stop(graceful=graceful)

    def _stop(self, *, graceful=False):
        # The state lock excludes a new query until this child is reaped.
        if self.timer:
            self.timer.cancel()
            self.timer = None
        process, self.process = self.process, None
        if process is None:
            return
        try:
            if graceful:
                # EOF exits the input loop and disposes the index connection.
                process.stdin.close()
            else:
                process.kill()
            process.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
            process.wait()
        finally:
            with suppress(OSError):
                process.stdin.close()
            process.stdout.close()

    def close(self):
        with self.lock:
            self.closed = True
            self._stop()
