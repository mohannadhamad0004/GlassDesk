"""Small weather pictures drawn with the canvas, so they stay sharp at every scale."""

from math import cos, pi, sin

import theme


SUN, SUN_EDGE, RAIN, SNOW, BOLT = "#ffc93c", "#ffe08a", "#4aa8ff", "#e8f4ff", "#ffd23f"
MOON = "#e6ecf7"


def _sun(canvas, x, y, size):
    glow = size * 1.42
    canvas.plate(x - (glow - size) / 2, y - (glow - size) / 2, glow, glow, SUN_EDGE, glow / 2, 70)
    canvas.plate(x, y, size, size, SUN, size / 2, 255)


def _moon(canvas, x, y, size):
    canvas.plate(x, y, size, size, MOON, size / 2, 255)
    for dx, dy, part in ((.22, .24, .2), (.56, .18, .13), (.5, .56, .22)):
        canvas.plate(x + size * dx, y + size * dy, size * part, size * part, "#b9c4d8", size * part / 2, 190)


def _cloud(canvas, x, y, size, light):
    """A cloud in a size by size * .62 box, from overlapping opaque circles."""
    color = "#8ea3c0" if light else "#eef3fb"
    base = size * .30
    canvas.plate(x, y + size * .30, size, base, color, base / 2, 255)
    canvas.plate(x + size * .14, y + size * .12, size * .40, size * .40, color, size * .20, 255)
    canvas.plate(x + size * .38, y, size * .46, size * .46, color, size * .23, 255)


def paint_weather(canvas, x, y, size, picture, night=False):
    light = theme.mode() == "light"
    body = _moon if night else _sun
    if picture == "sun":
        inset = size * .16
        body(canvas, x + inset, y + inset, size - 2 * inset)
        if not night and size >= 40:
            center = size / 2
            for ray in range(8):
                angle = ray * pi / 4
                dot = size * .055
                canvas.plate(x + center + cos(angle) * size * .47 - dot / 2,
                             y + center + sin(angle) * size * .47 - dot / 2, dot, dot, SUN, dot / 2, 235)
        return
    if picture == "partly":
        body(canvas, x + size * .42, y + size * .10, size * .46)
        _cloud(canvas, x + size * .02, y + size * .34, size * .80, light)
        return
    top = y + size * (.18 if picture == "cloud" else .06)
    _cloud(canvas, x + size * .06, top, size * .88, light)
    below = top + size * .60
    if picture == "rain":
        for index in range(3):
            canvas.plate(x + size * (.26 + .22 * index), below + size * (.03 if index % 2 else 0),
                         size * .07, size * .22, RAIN, size * .035, 255)
    elif picture == "snow":
        dot = size * .11
        for index in range(3):
            canvas.plate(x + size * (.24 + .22 * index), below + size * (.10 if index % 2 else 0),
                         dot, dot, RAIN if light else SNOW, dot / 2, 255)
    elif picture == "storm":
        for start, end in (((.54, .02), (.42, .17)), ((.42, .17), (.56, .17)), ((.56, .17), (.44, .32))):
            canvas.line(x + size * start[0], below + size * start[1], x + size * end[0], below + size * end[1],
                        "#e0a100" if light else BOLT, max(1, size * .06))
    elif picture == "fog":
        for index in range(2):
            canvas.plate(x + size * (.14 + .08 * index), below + size * .13 * index, size * .62, size * .07,
                         "#8ea3c0" if light else "#cfd9e8", size * .035, 235)
