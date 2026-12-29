"""The four glance cards: a picture on the left, one large value and one line beside it."""

from functools import partial

import theme
from focus_timer import PRESETS
from glass_draw import ring
from weather_art import paint_weather


VALUE, DETAIL = (28, 600), (13, 400)


def ink(role):
    red, green, blue, opacity = theme.color(role)
    return "#" + bytes((red, green, blue)).hex(), round(opacity * 255)


def split(bounds):
    """Return the square for the picture and the column for the text."""
    x, y, width, height = bounds
    size = min(height, width * .42)
    left = x + size + 14
    return (x, y + (height - size) / 2, size), (left, max(0, x + width - left), y + height / 2)


def value_lines(text, canvas, column, value, *details, tabular=False):
    left, room, middle = column
    if room <= 0:
        return
    top = middle - (30 if len(details) < 2 else 37)
    text(canvas, (left, top, room, 36), value, *VALUE, "text_primary", tabular=tabular)
    for index, detail in enumerate(details):
        text(canvas, (left, top + 36 + 17 * index, room, 18), detail, *DETAIL, "text_secondary")


def gauge(canvas, square, fraction, color):
    x, y, size = square
    track, track_alpha = ink("icon")
    ring(canvas, x, y, size, fraction, *color, track, round(track_alpha * .22), max(5, size * .1))


def battery(text, canvas, bounds, percent, charging, detail, glyph, low):
    square, column = split(bounds)
    x, y, size = square
    good = ("#0f8a4f" if theme.mode() == "light" else "#8ff0b4", 255)
    color = ink("warning") if percent <= low and not charging else good
    gauge(canvas, square, percent / 100, color)
    extent = round(size * .34)
    text(canvas, (x + (size - extent) / 2, y + (size - extent) / 2, extent, extent),
         "\ue945" if charging else glyph, extent, 400, "icon", icon=True, center=True, cache=True)
    value_lines(text, canvas, column, f"{percent}%", *detail.split(" · ")[:2], tabular=True)
    return x, y, size, size


def date(text, canvas, bounds, now, detail):
    x, y, width, height = bounds
    size = min(height * .78, width * .32, 96)
    digits = size * 1.28
    text(canvas, (x, y, digits, height), str(now.day), size, 600, "text_primary", center=True)
    left = x + digits + 12
    room, middle = x + width - left, y + height / 2
    day = now.strftime("%A" if room >= 84 else "%a")
    text(canvas, (left, middle - 24, room, 24), day, 16, 600, "text_primary")
    text(canvas, (left, middle, room, 20), detail, *DETAIL, "text_secondary")


def weather(text, canvas, bounds, reading, message):
    (x, y, size), column = split(bounds)
    if reading is None:
        paint_weather(canvas, x + size * .08, y + size * .08, size * .84, "partly")
        left, room, middle = column
        text(canvas, (left, middle - 20, room, 20), "Weather", 15, 600, "text_primary")
        text(canvas, (left, middle, room, 18), message or "Set your city", *DETAIL, "text_secondary")
    else:
        paint_weather(canvas, x + size * .05, y + size * .05, size * .9, reading.picture, night=reading.night)
        value_lines(text, canvas, column, f"{reading.temperature}°", reading.place, reading.condition)


def timer(text, canvas, bounds, clock, motion, act):
    """A focus timer: press the ring to start or pause, or pick another length."""
    square, column = split(bounds)
    x, y, size = square
    color = ink("text_primary")
    gauge(canvas, square, clock.fraction, color)
    key = "timer-toggle"
    hover = motion.hover(key) if motion else 0
    if hover:
        inner = size * .66
        canvas.plate(x + (size - inner) / 2, y + (size - inner) / 2, inner, inner, color[0], inner / 2,
                     round(40 * hover))
    extent = round(size * .32)
    text(canvas, (x + (size - extent) / 2, y + (size - extent) / 2, extent, extent),
         "\ue769" if clock.running else "\uf5b0", extent, 400, "icon", icon=True, center=True, cache=True)
    canvas.hit(x, y, size, size, partial(act, clock.toggle), key=key)

    left, room, middle = column
    if room <= 0:
        return
    text(canvas, (left, middle - 30, room, 36), clock.text(), *VALUE, "text_primary", tabular=True)
    row = middle + 8
    if clock.started:
        text(canvas, (left, row - 2, max(0, room - 24), 18), "Focus timer", *DETAIL, "text_secondary")
        text(canvas, (left + room - 20, row - 2, 18, 18), "\ue72c", 13, 400, "icon", icon=True, center=True, cache=True)
        canvas.hit(left + room - 22, row - 4, 22, 22, partial(act, clock.reset), key="timer-reset")
        return
    step = room / len(PRESETS)
    for index, minutes in enumerate(PRESETS):
        chosen = minutes == clock.minutes
        cell = left + index * step
        width = min(step - 3, 26)
        if chosen:
            canvas.plate(cell, row, width, 18, color[0], 9, 46)
        text(canvas, (cell, row, width, 18), str(minutes), 12, 600 if chosen else 400,
             "text_primary" if chosen else "text_secondary", center=True, cache=True)
        canvas.hit(cell, row - 2, step, 22, partial(act, clock.reset, minutes), key=("timer", minutes))
