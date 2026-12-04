import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from threading import Event, Thread, get_ident
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def fake_session(title):
    controls = SimpleNamespace(is_previous_enabled=True, is_next_enabled=True,
                               is_play_pause_toggle_enabled=True, is_playback_position_enabled=True)
    info = SimpleNamespace(controls=controls, playback_status=SimpleNamespace(name="PAUSED"),
                           playback_rate=None)
    timeline = SimpleNamespace(start_time=timedelta(seconds=5), end_time=timedelta(seconds=95),
                               position=timedelta(seconds=25), last_updated_time=datetime.now(timezone.utc))
    metadata = SimpleNamespace(title=title, artist="Artist", album_title="Album", thumbnail=object())
    session = Mock()
    session.get_playback_info.return_value = info
    session.get_timeline_properties.return_value = timeline
    session.try_get_media_properties_async = AsyncMock(return_value=metadata)
    for verb in ("skip_previous", "skip_next", "toggle_play_pause", "change_playback_position"):
        setattr(session, f"try_{verb}_async", AsyncMock(return_value=True))
    return session


@unittest.skipUnless(sys.platform == "win32", "requires Windows media backend")
class MediaTests(unittest.TestCase):
    def setUp(self):
        import v08_media

        self.root = SimpleNamespace()
        self.owner = get_ident()
        self.deliveries = []
        self.manager = Mock()
        self.session = fake_session("First")
        self.manager.get_current_session.return_value = self.session
        self.open_manager = self.enterContext(patch.object(
            v08_media, "request_manager", new_callable=AsyncMock, return_value=self.manager))
        self.fetch_art = self.enterContext(patch.object(
            v08_media, "read_art", new_callable=AsyncMock, return_value=b"art"))
        self.artwork = self.enterContext(patch.object(v08_media.native, "Artwork"))
        self.media = v08_media.Media(self.root, lambda: self.deliveries.append(get_ident()))
        self.closed = Event()
        close_session = self.media.close_session

        def close():
            try:
                close_session()
            finally:
                self.closed.set()

        self.media.close_session = close
        self.addCleanup(self.shutdown)

    def shutdown(self):
        self.media.close()
        self.assertTrue(self.closed.wait(3))

    def pump_until(self, ready):
        deadline = monotonic() + 3
        while not ready():
            callback, args = self.root.glassdesk_actions.get(timeout=max(0, deadline - monotonic()))
            callback(*args)

    def start_media(self):
        self.media.refresh()
        self.pump_until(lambda: not self.media.pending)

    def test_metadata_controls_seek_and_cached_refresh(self):
        self.start_media()
        data = self.media.playback
        self.assertEqual((data.title, data.artist, data.position, data.duration, data.rate),
                         ("First", "Artist", 20, 90, 1))
        self.assertTrue(data.available and data.session and not data.playing)
        self.artwork.assert_called_with(b"art")
        for _ in range(3):
            self.media.refresh()
        self.manager.get_current_session.assert_called_once()
        self.open_manager.assert_awaited_once()

        for verb, operation in (
            ("previous", self.session.try_skip_previous_async),
            ("toggle", self.session.try_toggle_play_pause_async),
            ("next", self.session.try_skip_next_async),
        ):
            count = len(self.deliveries)
            self.media.action(verb)
            self.pump_until(lambda: len(self.deliveries) > count)
            operation.assert_awaited_once()

        count = len(self.deliveries)
        self.media.seek(.25)
        self.pump_until(lambda: len(self.deliveries) > count)
        self.session.try_change_playback_position_async.assert_awaited_once_with(275_000_000)
        self.session.try_get_media_properties_async.assert_awaited_once()
        self.fetch_art.assert_awaited_once()

    def test_events_deliver_on_ui_queue_and_detach_on_session_switch(self):
        self.start_media()
        info = self.session.get_playback_info.return_value
        info.playback_status.name = "PLAYING"
        timeline = self.session.get_timeline_properties.return_value
        timeline.last_updated_time = datetime.now(timezone.utc) - timedelta(seconds=2)
        playback_changed = self.session.add_playback_info_changed.call_args.args[0]
        thread = Thread(target=playback_changed, args=(self.session, None))
        thread.start()
        thread.join()
        self.assertFalse(self.media.playback.playing)
        self.assertEqual(self.deliveries, [self.owner])
        self.pump_until(lambda: self.media.playback.playing)
        self.assertGreaterEqual(self.media.playback.position, 21.9)
        self.assertEqual(self.deliveries, [self.owner, self.owner])
        reads = self.manager.get_current_session.call_count
        self.media.refresh()
        self.assertEqual(self.manager.get_current_session.call_count, reads)
        self.assertEqual(self.deliveries, [self.owner] * 3)

        metadata = self.session.try_get_media_properties_async.return_value
        metadata.title = "Updated"
        media_changed = self.session.add_media_properties_changed.call_args.args[0]
        media_changed(self.session, None)
        self.pump_until(lambda: self.media.playback.title == "Updated")

        replacement = fake_session("Second")
        self.manager.get_current_session.return_value = replacement
        session_changed = self.manager.add_current_session_changed.call_args.args[0]
        session_changed(self.manager, None)
        self.pump_until(lambda: self.media.playback.title == "Second")
        self.session.remove_playback_info_changed.assert_called_once_with(
            self.session.add_playback_info_changed.return_value)

        self.manager.get_current_session.return_value = None
        session_changed(self.manager, None)
        self.pump_until(lambda: not self.media.playback.session)
        self.assertTrue(self.media.playback.available)
        self.assertEqual(self.media.playback.title, "")
        self.artwork.assert_called_with(b"")
        replacement.remove_media_properties_changed.assert_called_once()
        self.shutdown()
        self.manager.remove_current_session_changed.assert_called_once()

    def test_missing_manager_event_polls_from_no_session(self):
        self.manager.add_current_session_changed.side_effect = NotImplementedError
        self.manager.get_current_session.return_value = None
        self.start_media()
        self.assertTrue(self.media.playback.available)
        self.assertFalse(self.media.playback.session)
        self.manager.get_current_session.return_value = self.session
        self.start_media()
        self.assertEqual(self.media.playback.title, "First")


@unittest.skipUnless(sys.platform == "win32", "requires Windows media backend")
class ArtworkTests(unittest.TestCase):
    def test_oversize_thumbnail_is_closed_without_reading(self):
        from v08_media import MAX_ART_BYTES, read_art

        stream = MagicMock()
        stream.__enter__.return_value = stream
        stream.size = MAX_ART_BYTES + 1
        thumbnail = SimpleNamespace(open_read_async=AsyncMock(return_value=stream))
        self.assertEqual(asyncio.run(read_art(thumbnail)), b"")
        stream.get_input_stream_at.assert_not_called()
        stream.__exit__.assert_called_once()
