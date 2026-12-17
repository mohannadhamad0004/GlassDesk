"""Transient island view of the current system volume or brightness."""

from collections import deque
from math import ceil
from time import monotonic

from island_host import Panel
import native_flyout
import system_levels
import theme
from v08_dock import FRAME_MS, content_ink, ease, token_color
from v08_settings import TOKENS


PAD = TOKENS["space"]["widget_padding"]
GAP = TOKENS["space"]["widget_gap"]
ICON = 24
BAR_HEIGHT = 8
EASE_MS = TOKENS["motion"]["hover_ms"]
INPUT_POLL_MS = 8
PREDICTION_MS = 50
SUN, MUTE, VOLUME_ZERO, VOLUME_LOW, VOLUME_HIGH = 0xE706, 0xE74F, 0xE992, 0xE993, 0xE995


def create(host):
    return LevelsPanel(host)


class LevelsPanel(Panel):
    id = "levels"
    priority = 20
    transient = True
    inactivity_ms = 1500

    def __init__(self, host):
        self.host = host
        self.kind = "volume"
        self.level = 0.0
        self.muted = False
        self._volume = (None, False)
        self._volume_report_pending = False
        self._volume_predictions = []
        self._prediction_timer = None
        self._input_timer = None
        self._flyout_timer = None
        self._brightness = None
        self._last_activity = None
        self._start = 0.0
        self._began = self._duration = 0.0
        self._timer = None
        pending_keys = deque()
        host.input_pending = pending_keys.__len__
        self._unsubscribe = system_levels.subscribe(
            self.level_changed, on_volume_key=self.volume_pressed,
            on_initial_volume=self.initial_volume, on_level_input=self.slider_committed,
            pending_volume_keys=pending_keys, volume_enabled=lambda: (
                host.desktop.cfg.get("volume_key_popup", True) and host.desktop.cfg.get("island_levels", True)))

    @property
    def hide_after_ms(self):
        timeout = self.host.desktop.cfg.get("level_timeout_ms", self.inactivity_ms)
        if self._last_activity is None:
            return timeout
        elapsed_ms = (monotonic() - self._last_activity) * 1000
        return max(0, ceil(timeout - elapsed_ms))

    def size(self, scale):
        return 288, 2 * PAD + ICON

    def initial_volume(self, level, muted):
        if self._volume[0] is not None:
            return
        self._volume = level, muted
        if self.host.current() == self.id and self.kind == "volume" and self.level is None:
            self.level, self.muted = self._volume
            self.host.request_redraw()

    def volume_pressed(self, startup_reading, pressed_at, step=None):
        """Show the popup and submit a repeated key's predicted fill this tick."""
        if self._unsubscribe is None:
            return
        if startup_reading is not None:
            self.initial_volume(*startup_reading)
        self._volume_report_pending = True
        self._record_activity(pressed_at)
        visible = self.host.current() == self.id
        if not visible or self.kind != "volume":
            self.kind = "volume"
            self.level, self.muted = self._volume
            self._duration = 0.0
        if step and self.level is not None:
            base = self._volume_predictions[-1] if self._volume_predictions else self.level
            predicted = max(0.0, min(1.0, base + step))
            if predicted != base:
                self._volume_predictions.append(predicted)
                if self._prediction_timer is not None:
                    self.host.root.after_cancel(self._prediction_timer)
                self._prediction_timer = self.host.root.after(PREDICTION_MS, self._expire_prediction)
            if visible:
                self.level = predicted
                self._duration = 0.0
        elif step is None:
            self._clear_prediction()
        if visible:
            self.host.poke(self.id)
            self.host.request_redraw(immediate=True)
        else:
            self.host.show(self.id)

    def _clear_prediction(self):
        self._volume_predictions.clear()
        if self._prediction_timer is not None:
            self.host.root.after_cancel(self._prediction_timer)
            self._prediction_timer = None

    def _expire_prediction(self):
        self._prediction_timer = None
        self._volume_predictions.clear()
        if self.host.current() == self.id and self.kind == "volume":
            self._correct_volume(*self._volume)

    def _correct_volume(self, level, muted):
        if (self.level, self.muted) == (level, muted) and not self._duration:
            return
        self.level, self.muted = level, muted
        self._duration = 0.0
        self.host.request_redraw(immediate=True)

    def _record_activity(self, at):
        if self._last_activity is None or at > self._last_activity:
            self._last_activity = at

    def slider_committed(self, kind, level, started):
        if self._unsubscribe is None:
            return
        if kind == "volume":
            if self.host.desktop.cfg.get("volume_key_popup", True):
                self.volume_pressed(None, started)
        else:
            self._brightness = level
            if not self.host.desktop.cfg.get("brightness_slider_popup", False):
                return
            self._record_activity(started)
            self._update_level(kind, level, None, activity=True)

    def level_changed(self, kind, level, muted):
        """Handle a system_levels notification on the Tk thread."""
        if self._unsubscribe is None or level is None or kind not in ("volume", "brightness"):
            return
        if kind == "volume":
            self._volume = level, muted
            pending = self._volume_report_pending
            # The first key's callback can arrive after the second key paints.
            # Keep the newer prediction while waiting for its own readback.
            if self._volume_predictions and abs(level - self._volume_predictions[-1]) > 1e-6:
                for index, predicted in enumerate(self._volume_predictions[:-1]):
                    if abs(level - predicted) <= 1e-6:
                        del self._volume_predictions[:index + 1]
                        return
            self._clear_prediction()
            self._volume_report_pending = False
            if self.host.current() == self.id and self.kind == kind:
                if pending:
                    self._correct_volume(level, muted)
                else:
                    self._update_level(kind, level, muted, activity=False)
            elif not pending and self._unsubscribe.volume_keys_active():
                # An external control can change the endpoint without a key event.
                self._last_activity = None
                self._update_level(kind, level, muted, activity=True)
        elif level != self._brightness:
            # Local slider commits set _brightness before the WMI echo arrives.
            # A distinct reading is hardware or an external display control.
            self._brightness = level
            if self.host.desktop.cfg.get("brightness_key_popup", True):
                self._record_activity(monotonic())
                self._update_level(kind, level, muted, activity=True)
                if (self.host.current() == self.id and getattr(self.host.surface, "hwnd", None)
                        and self.host.surface.visible and not getattr(self.host.desktop, "safe", False)):
                    self._dismiss_native()
            elif self.host.current() == self.id and self.kind == kind:
                self._update_level(kind, level, muted, activity=False)

    def _dismiss_native(self, retry=True):
        # WMI may arrive just before or after Explorer shows its own indicator.
        if self._flyout_timer is not None:
            if retry:
                self.host.root.after_cancel(self._flyout_timer)
            self._flyout_timer = None
        if self.kind != "brightness" or not self.host.surface.visible:
            return
        try:
            if not native_flyout.dismiss_level_bar() and retry:
                self._flyout_timer = self.host.root.after(90, self._dismiss_native, False)
        except (OSError, AttributeError):
            pass

    def _update_level(self, kind, level, muted, *, activity):
        host = self.host
        visible = host.current() == self.id
        now = monotonic()
        if not visible or kind != self.kind or level != self.level:
            self._start = (self._bar_level(now) or 0.0) if visible and kind == self.kind else 0.0
            self._began = now
            speed = host.desktop.cfg["animation_speed"]
            self._duration = EASE_MS / 1000 * 100 / speed if speed and self._start != level else 0.0
        self.kind, self.level, self.muted = kind, level, muted
        if visible:
            if activity:
                host.poke(self.id)
            host.request_redraw()
        else:
            host.show(self.id)
        self._schedule_frame(now)

    def _remaining(self, now):
        return self._began + self._duration - now

    def _bar_level(self, now):
        remaining = self._remaining(now)
        if not self._duration or remaining <= 1e-9:
            return self.level
        return self._start + (self.level - self._start) * ease((now - self._began) / self._duration)

    def _schedule_frame(self, now):
        remaining = self._remaining(now)
        if self._timer is None and remaining > 1e-9 and self.host.current() == self.id:
            delay = max(1, ceil(remaining * 1000 - 1e-6))
            self._timer = self.host.root.after(min(FRAME_MS, delay), self._frame)

    def _frame(self):
        self._timer = None
        self.host.request_redraw()
        self._schedule_frame(monotonic())

    def on_show(self, host):
        self._input_timer = host.root.after(INPUT_POLL_MS, self._poll_input)

    def _poll_input(self):
        self._input_timer = None
        self.host.drain_actions()
        if self._unsubscribe is not None and self.host.current() == self.id and self._input_timer is None:
            self.on_show(self.host)

    def on_hide(self, host):
        self._clear_prediction()
        if self._flyout_timer is not None:
            host.root.after_cancel(self._flyout_timer)
            self._flyout_timer = None
        if self._input_timer is not None:
            host.root.after_cancel(self._input_timer)
            self._input_timer = None
        if self._timer is not None:
            host.root.after_cancel(self._timer)
            self._timer = None

    def close(self):
        self.on_hide(self.host)
        self.host.input_pending = None
        if self._unsubscribe is not None:
            self._unsubscribe()
            self._unsubscribe = None

    def _glyph(self):
        if self.kind == "brightness":
            return SUN
        if self.muted:
            return MUTE
        if self.level == 0:
            return VOLUME_ZERO
        return VOLUME_LOW if self.level is not None and self.level < .5 else VOLUME_HIGH

    def paint(self, host, canvas):
        center = canvas.height / 2
        ink = content_ink(host.desktop, "icon")
        canvas.icon(self._glyph(), PAD, center - ICON / 2, ICON, ink)

        x = PAD + ICON + GAP
        right = canvas.width - PAD
        if self.level is not None and right - x >= 140 and host.desktop.cfg.get("show_level_percent", True):
            label = f"{round(self.level * 100)}%"
            canvas.text(right - 42, center - 11, 42, 22, label, 14, token_color(ink)[0], 600, True)
            right -= 42 + GAP
        width = right - x
        if width <= 0:
            return
        y = center - BAR_HEIGHT / 2
        radius = BAR_HEIGHT / 2
        track, opacity = token_color((*ink[:3], .24))
        canvas.plate(x, y, width, BAR_HEIGHT, track, radius, opacity)
        fill = width * (self._bar_level(monotonic()) or 0.0)
        if fill > 0:
            accent, opacity = token_color(theme.color("accent"))
            if host.desktop.contrast:
                accent, opacity = token_color(ink)
            canvas.plate(x, y, fill, BAR_HEIGHT, accent, radius, opacity)
