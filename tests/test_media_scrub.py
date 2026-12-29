"""Moving through a song or video from a progress bar."""
from dataclasses import dataclass
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from media_scrub import HOLD_SECONDS, Scrubber, paint_track, timestamp


@dataclass
class Playback:
    session: bool = True
    seek: bool = True
    duration: float = 200
    position: float = 50
    playing: bool = True
    rate: float = 1
    title: str = "Song"

    def elapsed(self):
        return self.position


class Media:
    def __init__(self):
        self.playback, self.jumps = Playback(), []

    def seek(self, fraction):
        self.jumps.append(fraction)


class ScrubTests(unittest.TestCase):
    def setUp(self):
        self.media, self.now = Media(), 10.0
        self.scrub = Scrubber(lambda: self.media, lambda: self.now)
        self.scrub.place(100, 20, 200, 22)

    def test_click_jumps_once_and_holds_until_the_player_answers(self):
        self.assertEqual(self.scrub.event("down", 200, 30), (True, True))
        self.assertEqual(self.media.jumps, [])
        self.assertEqual(self.scrub.event("up", 200, 30), (True, True))
        self.assertEqual(self.media.jumps, [.5])
        self.assertEqual(self.scrub.elapsed(), 100)
        self.now += 1
        self.assertEqual(self.scrub.elapsed(), 101)
        self.now += HOLD_SECONDS
        self.assertEqual(self.scrub.elapsed(), 50)

    def test_drag_follows_past_both_ends_and_shows_the_time(self):
        self.scrub.event("down", 150, 30)
        self.assertEqual(self.scrub.elapsed(), 50)
        self.scrub.event("move", 900, 400)
        self.assertEqual(self.scrub.elapsed(), 200)
        self.scrub.event("move", -50, 400)
        self.assertEqual(self.scrub.elapsed(), 0)
        self.scrub.event("up", 250, 400)
        self.assertEqual(self.media.jumps, [.75])

    def test_cancel_and_presses_elsewhere_never_jump(self):
        self.assertEqual(self.scrub.event("down", 200, 80), (False, False))
        self.assertEqual(self.scrub.event("up", 200, 30), (False, False))
        self.scrub.event("down", 200, 30)
        self.assertEqual(self.scrub.event("cancel", 0, 0), (True, True))
        self.assertEqual(self.scrub.event("up", 200, 30), (False, False))
        self.assertEqual(self.media.jumps, [])

    def test_players_without_seeking_keep_a_plain_bar(self):
        self.media.playback.seek = False
        self.assertEqual(self.scrub.event("down", 200, 30), (False, False))
        plates = []
        paint_track(lambda *a: plates.append(a), self.scrub, 0, 10, 200, "track", "fill")
        self.assertEqual(len(plates), 2)

    def test_a_new_song_drops_the_held_position(self):
        self.scrub.event("down", 200, 30)
        self.scrub.event("up", 200, 30)
        self.media.playback.title = "Next"
        self.assertEqual(self.scrub.elapsed(), 50)

    def test_long_videos_show_hours(self):
        self.assertEqual([timestamp(v) for v in (0, 65, 3725)], ["0:00", "1:05", "1:02:05"])


if __name__ == "__main__":
    unittest.main()
