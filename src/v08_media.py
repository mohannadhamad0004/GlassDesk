"""Read and control Windows media sessions on the shared background worker."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from time import monotonic

import v08_native as native
import v08_shell as shell


MAX_ART_BYTES = 2 * 1024 * 1024
TICKS_PER_SECOND = 10_000_000
ACTION_METHODS = {
    "previous": "try_skip_previous_async",
    "toggle": "try_toggle_play_pause_async",
    "next": "try_skip_next_async",
}


async def request_manager():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager

    return await asyncio.wait_for(GlobalSystemMediaTransportControlsSessionManager.request_async(), 3)


async def read_art(thumbnail):
    from winrt.windows.storage.streams import DataReader

    if thumbnail is None:
        return b""
    with await asyncio.wait_for(thumbnail.open_read_async(), 3) as stream:
        size = stream.size
        if not 0 < size <= MAX_ART_BYTES:
            return b""
        with DataReader(stream.get_input_stream_at(0)) as reader:
            if await asyncio.wait_for(reader.load_async(size), 3) != size:
                return b""
            data = bytearray(size)
            reader.read_bytes(data)
            return bytes(data)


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
        self.actions = shell.ui_actions(root)
        self.worker = shell.Worker(root)
        self.changed = changed
        self.closed = False
        self.pending = False
        self.dirty = True
        self.metadata_dirty = True
        self.poll = False
        self.retry = 0
        self.playback = Playback()
        self.art = native.Artwork(None)

        # Only the worker uses WinRT objects, event tokens, and metadata caches.
        self.manager = None
        self.session = None
        self.manager_events = []
        self.session_events = []
        self.metadata = None
        self.art_key = None

    def subscribe(self, source, name, subscriptions, *, metadata=False):
        def notify(*_):
            if not self.closed:
                self.actions.put((self.invalidate, (metadata,)))

        try:
            remove = getattr(source, f"remove_{name}")
            token = getattr(source, f"add_{name}")(notify)
        except (AttributeError, NotImplementedError, OSError):
            return
        subscriptions.append((remove, token))

    @staticmethod
    def unsubscribe(subscriptions):
        while subscriptions:
            remove, token = subscriptions.pop()
            try:
                remove(token)
            except OSError:
                # A provider can disappear before its events are detached.
                pass

    def invalidate(self, metadata=False):
        self.dirty = True
        self.metadata_dirty |= metadata
        self.refresh()

    def refresh(self):
        if self.closed or self.pending or monotonic() < self.retry:
            return
        if not (self.dirty or self.poll):
            # The island's existing timer can paint elapsed time without querying WinRT.
            if self.playback.playing and self.playback.duration:
                self.changed()
            return
        self.pending = True
        self.dirty = False
        metadata = self.metadata_dirty
        self.metadata_dirty = False
        self.worker.submit(lambda: asyncio.run(self.read(metadata)), self.received)

    async def read(self, metadata_dirty):
        if self.manager is None:
            self.manager = await request_manager()
            self.subscribe(self.manager, "current_session_changed", self.manager_events)

        session = self.manager.get_current_session()
        if session != self.session:
            self.unsubscribe(self.session_events)
            self.session = session
            self.metadata = self.art_key = None
            if session is not None:
                self.subscribe(session, "media_properties_changed", self.session_events, metadata=True)
                self.subscribe(session, "playback_info_changed", self.session_events)
                self.subscribe(session, "timeline_properties_changed", self.session_events)

        poll = not self.manager_events or (session is not None and len(self.session_events) < 3)
        if session is None:
            return Playback(available=True), b"", poll

        if metadata_dirty or poll or self.metadata is None:
            self.metadata = await asyncio.wait_for(session.try_get_media_properties_async(), 3)
        metadata = self.metadata
        art = None
        key = (metadata.title, metadata.artist, metadata.album_title)
        if metadata_dirty or key != self.art_key:
            try:
                art = await read_art(metadata.thumbnail)
            except (OSError, TimeoutError):
                art = b""
            self.art_key = key

        info = session.get_playback_info()
        controls = info.controls
        timeline = session.get_timeline_properties()
        playing = info.playback_status.name == "PLAYING"
        rate = 1 if info.playback_rate is None else info.playback_rate
        duration = max(0, (timeline.end_time - timeline.start_time).total_seconds())
        position = (timeline.position - timeline.start_time).total_seconds()
        if playing and duration:
            age = (datetime.now(timezone.utc) - timeline.last_updated_time).total_seconds()
            position += max(0, age) * rate
        playback = Playback(
            available=True, session=True, title=metadata.title, artist=metadata.artist,
            playing=playing, position=max(0, min(duration, position)), duration=duration,
            rate=rate, previous=controls.is_previous_enabled,
            toggle=controls.is_play_pause_toggle_enabled, next=controls.is_next_enabled,
            updated=monotonic(), seek=controls.is_playback_position_enabled,
        )
        return playback, art, poll

    def received(self, reply):
        self.pending = False
        previous = self.playback
        if isinstance(reply, Exception):
            self.retry = monotonic() + 10
            self.dirty = self.metadata_dirty = True
            self.playback, art = Playback(), b""
        else:
            self.playback, art, self.poll = reply
            self.retry = 0
        new_art = art is not None and (bool(art) or previous.session)
        if new_art:
            self.art.close()
            self.art = native.Artwork(art)
        if new_art or self.playback.session or previous.available != self.playback.available:
            self.changed()
        if self.dirty:
            self.refresh()

    def request(self, verb):
        if not self.closed:
            return asyncio.run(self.control(verb))

    async def control(self, verb):
        if self.session is None or self.manager.get_current_session() != self.session:
            return False
        if verb.startswith("seek "):
            if not self.session.get_playback_info().controls.is_playback_position_enabled:
                return False
            timeline = self.session.get_timeline_properties()
            start = round(timeline.start_time.total_seconds() * TICKS_PER_SECOND)
            end = round(timeline.end_time.total_seconds() * TICKS_PER_SECOND)
            target = min(end, start + int(verb.removeprefix("seek ")))
            operation = self.session.try_change_playback_position_async(target)
        else:
            operation = getattr(self.session, ACTION_METHODS[verb])()
        return await asyncio.wait_for(operation, 3)

    def seek(self, fraction):
        if self.playback.seek and self.playback.duration > 0:
            ticks = round(self.playback.duration * min(1, max(0, fraction)) * TICKS_PER_SECOND)
            self.worker.submit(lambda: self.request(f"seek {ticks}"), lambda _: self.invalidate())

    def action(self, verb):
        if verb in ACTION_METHODS and getattr(self.playback, verb):
            self.worker.submit(lambda: self.request(verb), lambda _: self.invalidate())

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.art.close()
        self.worker.submit(self.close_session, lambda _: None)

    def close_session(self):
        try:
            self.unsubscribe(self.session_events)
            self.unsubscribe(self.manager_events)
            self.session = self.manager = self.metadata = None
        finally:
            self.worker.close()
