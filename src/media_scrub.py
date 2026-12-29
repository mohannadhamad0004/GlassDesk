"""Click or drag a progress bar to move through the current song or video."""

from time import monotonic


HOLD_SECONDS = 1.6  # Players report the new position a moment after a jump.


def timestamp(seconds):
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


class Scrubber:
    """One pointer gesture on one painted track. The jump is sent once, on release."""

    def __init__(self, media, clock=monotonic):
        self.media, self.clock = media, clock
        self.track = None
        self.dragged = None
        self.hovered = False
        self.sent = None

    @property
    def active(self):
        return self.dragged is not None

    def available(self):
        data = self.media().playback
        return bool(data.session and data.seek and data.duration > 0)

    def place(self, left, top, width, height):
        """Record where the track was painted, with room for an easy grab."""
        self.track = left, top, width, height

    def elapsed(self):
        """The time to show: under the pointer, just requested, or reported by the player."""
        data = self.media().playback
        if self.dragged is not None:
            return self.dragged * data.duration
        if self.sent is not None:
            seconds, began, identity = self.sent
            age = self.clock() - began
            if age < HOLD_SECONDS and identity == (data.title, data.duration):
                return min(data.duration, seconds + (age * data.rate if data.playing else 0))
            self.sent = None
        return data.elapsed()

    def fraction(self):
        data = self.media().playback
        return min(1.0, max(0.0, self.elapsed() / data.duration)) if data.duration > 0 else 0.0

    def inside(self, x, y):
        if self.track is None:
            return False
        left, top, width, height = self.track
        return left - 6 <= x <= left + width + 6 and top <= y <= top + height

    def event(self, event, x, y):
        """Return (handled, repaint) for one pointer event."""
        if event in ("cancel", "leave") and self.dragged is None:
            changed, self.hovered = self.hovered, False
            return False, changed
        if event == "cancel":
            self.dragged, self.hovered = None, False
            return True, True
        if self.dragged is None:
            if event not in ("move", "down"):
                return False, False
            hovered = self.inside(x, y) and self.available()
            changed, self.hovered = hovered != self.hovered, hovered
            if event != "down" or not hovered:
                return False, changed
        if event not in ("down", "move", "up"):
            return self.dragged is not None, False
        left, _, width, _ = self.track
        self.dragged = min(1.0, max(0.0, (x - left) / width)) if width > 0 else 0.0
        if event == "up":
            fraction, self.dragged = self.dragged, None
            self.hovered = self.inside(x, y)
            if self.available():
                media = self.media()
                data = media.playback
                self.sent = fraction * data.duration, self.clock(), (data.title, data.duration)
                media.seek(fraction)
        return True, True


def paint_track(plate, scrubber, left, center, width, track, fill, *, thickness=5):
    """Paint the bar, and a round handle while the pointer can move it."""
    fraction = scrubber.fraction()
    grown = thickness + (2 if scrubber.active or scrubber.hovered else 0)
    plate((left, center - grown / 2, width, grown), track, grown / 2)
    played = width * fraction
    if played >= 1:
        plate((left, center - grown / 2, max(grown, played), grown), fill, grown / 2)
    if scrubber.available() and (scrubber.active or scrubber.hovered):
        size = 15 if scrubber.active else 13
        x = min(left + width - size, max(left, left + played - size / 2))
        plate((x, center - size / 2, size, size), fill, size / 2)
    scrubber.place(left, center - 11, width, 22)
