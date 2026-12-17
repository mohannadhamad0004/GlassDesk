"""Paint a deterministic glass sample at the Qt Quick window's device scale."""

from PySide6.QtCore import Property, QRectF
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from PySide6.QtQuick import QQuickPaintedItem


def color(rgba):
    red, green, blue, alpha = rgba
    return QColor(red, green, blue, round(255 * alpha))


def rounded(rect, radius):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


class GlassPreview(QQuickPaintedItem):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._recipe = {}

    @Property("QVariantMap")
    def recipe(self):
        return self._recipe

    @recipe.setter
    def recipe(self, recipe):
        if recipe == self._recipe:
            return
        self._recipe = recipe
        self.update()

    def paint(self, painter):
        if not self._recipe:
            return
        recipe = self._recipe
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bounds = QRectF(0, 0, self.width(), self.height())
        painter.setClipPath(rounded(bounds, recipe["frameRadius"]))
        if recipe.get("landscape"):
            landscape(painter, bounds, recipe["landscape"])
            if recipe.get("backdropOnly"):
                return
        glass = recipe["glass"]
        pad = recipe["padding"]
        if not recipe.get("landscape"):
            painter.fillRect(bounds, QColor(recipe["base"]))
            # Two soft color fields stand in for wallpaper without sampling the desktop.
            for x, y, tone in ((0.25, 0.85, recipe["accent"]), (0.82, 0.05, recipe["violet"])):
                wash = QColor(tone)
                gradient = QRadialGradient(bounds.width() * x, bounds.height() * y,
                                          bounds.width() * glass["sheen"]["height_fraction"])
                gradient.setColorAt(0, wash)
                wash.setAlpha(0)
                gradient.setColorAt(1, wash)
                painter.fillRect(bounds, gradient)

        panel = bounds.adjusted(pad, pad, -pad, -pad)
        radius = min(recipe["radius"], panel.height() / 2)
        if panel.isEmpty():
            return
        for layer in reversed(glass["shadow"]):
            shadow = color(layer["color"])
            blur = layer["blur"]
            rect = panel.translated(layer["x"], layer["y"])
            for spread in range(blur, -1, -1):
                shadow.setAlphaF(layer["color"][3] * (1 - spread / (blur + 1)) / (blur + 1))
                painter.fillPath(rounded(rect.adjusted(-spread, -spread, spread, spread),
                                         radius + spread), shadow)

        outline = rounded(panel, radius)
        tint = QColor(recipe["tint"])
        material = recipe["material"]
        if material == "Acrylic":
            tint = QColor.fromRgbF(*(channel * (1 - recipe["strength"]) + base * recipe["strength"]
                                     for channel, base in zip(tint.getRgbF()[:3],
                                                              QColor(recipe["base"]).getRgbF()[:3])))
        tint.setAlphaF(1 if material == "Solid" else recipe["opacity"])
        painter.fillPath(outline, tint)

        sheen = glass["sheen"]
        shine = QLinearGradient(0, panel.top(), 0, panel.top() + panel.height() * sheen["height_fraction"])
        shine.setColorAt(0, color(sheen["top"]))
        shine.setColorAt(1, color(sheen["bottom"]))
        painter.fillPath(outline, shine)
        border = glass["border"]
        line = QLinearGradient(0, panel.top(), 0, panel.bottom())
        line.setColorAt(0, color(border["top"]))
        line.setColorAt(1, color(border["bottom"]))
        width = border["width"]
        inset = panel.adjusted(width, width, -width, -width)
        painter.fillPath(outline.subtracted(rounded(inset, max(0, radius - width))), line)


def landscape(painter, bounds, key):
    """A scalable sample wallpaper. No desktop captures or per-frame blur."""
    sky, light, shade = {
        "clear": ("#366cc5", "#a3e0fa", "#15326a"),
        "minimal": ("#46536b", "#97abc4", "#19243b"),
        "frosted": ("#87a7d1", "#e6f6ff", "#447b9c"),
        "vibrant": ("#895acc", "#fcaaa7", "#27184f"),
        "wallpaper": ("#3b9695", "#ffca8c", "#113751"),
    }[key]
    w, h = bounds.width(), bounds.height()
    sky_gradient = QLinearGradient(0, 0, w, h)
    for at, tone in ((0, sky), (.34, light), (1, sky)):
        sky_gradient.setColorAt(at, QColor(tone))
    painter.fillRect(bounds, sky_gradient)
    for start, mid, end, tone in ((.24, .1, 1, sky), (.5, .9, .24, shade), (1, .96, .5, sky)):
        path = QPainterPath()
        path.moveTo(0, start * h)
        path.cubicTo(.4 * w, mid * h, .48 * w, mid * h, w, end * h)
        path.lineTo(w, h)
        path.lineTo(0, h)
        path.closeSubpath()
        gradient = QLinearGradient(0, h, w, 0)
        gradient.setColorAt(0, QColor(tone))
        gradient.setColorAt(1, QColor(shade))
        painter.fillPath(path, gradient)
