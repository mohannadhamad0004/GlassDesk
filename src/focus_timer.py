"""A countdown that keeps correct time while its widget is hidden."""

from math import ceil


PRESETS = (5, 15, 25, 50)


class FocusTimer:
    def __init__(self, clock, minutes=25):
        self.clock = clock
        self.minutes = minutes
        self.left = minutes * 60.0
        self.deadline = None

    @property
    def running(self):
        return self.deadline is not None

    @property
    def started(self):
        """Running, or paused part of the way through."""
        return self.running or self.left < self.minutes * 60

    def remaining(self):
        return max(0.0, self.deadline - self.clock()) if self.running else self.left

    @property
    def fraction(self):
        return self.remaining() / (self.minutes * 60)

    def text(self):
        minutes, seconds = divmod(ceil(self.remaining() - 1e-6), 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"

    def toggle(self):
        if self.running:
            self.left, self.deadline = self.remaining(), None
        else:
            if self.left <= 0:
                self.left = self.minutes * 60.0
            self.deadline = self.clock() + self.left

    def reset(self, minutes=None):
        if minutes is not None:
            self.minutes = minutes
        self.left, self.deadline = self.minutes * 60.0, None

    def expired(self):
        """Report the end of a countdown once, then get ready for the next one."""
        if not self.running or self.remaining() > 0:
            return False
        self.reset()
        return True
