"""Expose exact-size premultiplied Windows shell icons to QML."""

from functools import lru_cache
import sys
from urllib.parse import unquote

from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from app_catalog import is_web_link


@lru_cache(maxsize=128)
def _load_icon(path, px):
    if sys.platform != "win32" or is_web_link(path):
        return QImage()

    import v08_shell

    try:
        icon = v08_shell.get_icon(path, px)
    except OSError:
        return QImage()
    if icon is None:
        return QImage()
    try:
        bitmap = icon.bitmap
        return QImage(bitmap.pixels, px, px, px * 4,
                      QImage.Format.Format_ARGB32_Premultiplied).copy()
    finally:
        v08_shell.destroy_icon(icon)


class ShellIconProvider(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        # A valid transparent pixel lets QML show the fallback without a load warning.
        self.missing = QImage(1, 1, QImage.Format.Format_ARGB32_Premultiplied)
        self.missing.fill(0)

    def requestImage(self, image_id, size, requested_size):
        path, separator, pixels = image_id.rpartition("?px=")
        try:
            px = int(pixels)
        except ValueError:
            px = 0
        image = _load_icon(unquote(path), px) if path and separator and px > 0 else self.missing
        if image.isNull():
            image = self.missing
        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())
        return QImage(image)
