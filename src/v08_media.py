"""Own the lifetime and protocol of the Windows media-session helper."""

import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
from threading import Lock
from time import monotonic

import v08_native as native
import v08_shell as shell


@dataclass(frozen=True)
class Playback:
    available: bool = False
    session: bool = False
    title: str = ""
    artist: str = ""
    playing: bool = False
    position: float = 0
    duration: float = 0
    rate: float = 1
    previous: bool = False
    toggle: bool = False
    next: bool = False
    updated: float = 0
    seek: bool = False

    def elapsed(self):
        extra = max(0, monotonic() - self.updated) * self.rate if self.playing and self.updated else 0
        return min(self.duration, max(0, self.position + extra))


class Media:
    def __init__(self, root, changed):
        self.worker = shell.Worker(root)
        self.changed = changed
        self.process = None
        self.lock = Lock()
        self.closed = False
        self.pending = False
        self.retry = 0
        self.playback = Playback()
        self.art = native.Artwork(None)

    def request(self, verb):
        with self.lock:
            if self.closed:
                return {}
            if not self.process or self.process.poll() is not None:
                executable = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
                self.process = subprocess.Popen(
                    [str(executable), "-NoProfile", "-NonInteractive", "-File",
                     str(Path(__file__).with_suffix(".ps1"))],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW)
            process = self.process
        process.stdin.write(verb + "\n")
        process.stdin.flush()
        return json.loads(process.stdout.readline(3000000))

    def refresh(self):
        if self.pending or monotonic() < self.retry:
            return
        self.pending = True
        self.worker.submit(lambda: self.request("read"), self.received)

    def received(self, reply):
        self.pending = False
        if not isinstance(reply, dict) or not reply.get("available"):
            self.retry = monotonic() + 10
            reply = {}
        previous = self.playback
        values = {name: reply[name] for name in Playback.__dataclass_fields__ if name in reply}
        self.playback = Playback(**values, updated=monotonic())
        new_art = "art" in reply or (previous.session and not self.playback.session)
        if new_art:
            self.art.close()
            try:
                data = base64.b64decode(reply.get("art", ""), validate=True)
            except ValueError:
                data = b""
            self.art = native.Artwork(data)
        if new_art or self.playback.session or previous.available != self.playback.available:
            self.changed()

    def seek(self, fraction):
        if self.playback.seek and self.playback.duration > 0:
            ticks = round(self.playback.duration * min(1, max(0, fraction)) * 10_000_000)
            self.worker.submit(lambda: self.request(f"seek {ticks}"), lambda _: self.refresh())

    def action(self, verb):
        if getattr(self.playback, verb, False):
            self.worker.submit(lambda: self.request(verb), lambda _: self.refresh())

    def close(self):
        self.worker.close()
        with self.lock:
            self.closed = True
            if self.process and self.process.poll() is None:
                self.process.terminate()
                self.process.wait(timeout=2)
        self.art.close()
