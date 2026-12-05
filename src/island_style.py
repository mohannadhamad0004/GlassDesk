"""Geometry and painting for the top-attached island."""

from contextlib import contextmanager
from ctypes import byref, c_float

import theme
import v08_native as native
from v08_settings import TOKENS


class NotchShape:
    def radius(self, width, height, scale):
        return min(TOKENS["radius"]["island"] * scale, width / 2, height)

    def contains(self, width, height, scale, x, y):
        if not (0 <= x < width and 0 <= y < height):
            return False
        radius = self.radius(width, height, scale)
        dx = max(radius - x, x - (width - radius), 0)
        dy = max(y - (height - radius), 0)
        return dx * dx + dy * dy <= radius * radius

    def path(self, canvas, x, y, width, height, radius):
        """Create a GDI+ outline in device pixels, retaining fractional stroke insets."""
        if not getattr(canvas, "_notch_pixel_aligned", False):
            # Sample at pixel centers so the top row is covered completely.
            native.bind(native.gdiplus, "GdipSetPixelOffsetMode", native.I, native.P, native.I)(
                canvas.graphics, 4)  # PixelOffsetModeHalf
            canvas._notch_pixel_aligned = True
        scale = canvas.scale
        x, y, width, height, radius = (value * scale for value in (x, y, width, height, radius))
        if min(width, height) <= 0:
            return None
        r = min(max(0, radius), width / 2, height)
        right, bottom = x + width, y + height
        path = native.P()
        if native.gdip_path(0, byref(path)):
            return None
        line = native.bind(native.gdiplus, "GdipAddPathLine", native.I,
                           native.P, c_float, c_float, c_float, c_float)
        arc = native.bind(native.gdiplus, "GdipAddPathArc", native.I,
                          native.P, c_float, c_float, c_float, c_float, c_float, c_float)
        line(path, x, y, right, y)
        line(path, right, y, right, bottom - r)
        if r:
            arc(path, right - 2 * r, bottom - 2 * r, 2 * r, 2 * r, 0, 90)
        line(path, right - r, bottom, x + r, bottom)
        if r:
            arc(path, x, bottom - 2 * r, 2 * r, 2 * r, 90, 90)
        native.gdip_finish_path(path)
        return path

    @contextmanager
    def shadow_clip(self, canvas, bottom):
        clip = native.bind(native.gdiplus, "GdipSetClipRectI", native.I, native.P,
                           native.I, native.I, native.I, native.I, native.I)
        clip(canvas.graphics, 0, bottom, canvas.px(canvas.width), canvas.px(canvas.height) - bottom, 0)
        try:
            yield
        finally:
            native.bind(native.gdiplus, "GdipResetClip", native.I, native.P)(canvas.graphics)

    def resize_scene(self, surface, size, scale):
        width, height = size
        r = self.radius(width, height, scale)
        border = native.GLASS["border"]["width"] * scale
        margin = surface.margin
        scene = getattr(surface, "_notch_scene", None)
        if scene is None:
            scene = surface._notch_scene = NotchScene(surface)
        scene.clip.right, scene.clip.bottom = width, height
        scene.clip.bottom_left_radius = scene.clip.bottom_right_radius = (r, r)
        scene.shadows.size = (width + 2 * margin, height + 2 * margin)
        scene.shadow_clip.top_inset = margin + height
        surface.root_visual.center_point = (margin + width / 2, margin, 0)

        # Extend the rounded mask and rim above y=0. Their upper arcs are
        # outside the sampled mask and the card's clip, leaving square tops.
        surface.geometry.offset = (0, -r)
        surface.geometry.size = (width, height + r)
        surface.geometry.corner_radius = (r, r)
        surface.rim_geometry.offset = (border / 2, border / 2 - r)
        surface.rim_geometry.size = (width - border, height - border + r)
        inner = max(0, r - border / 2)
        surface.rim_geometry.corner_radius = (inner, inner)

        scene.top_edge.offset = (border, 0, 0)
        scene.top_edge.size = (max(0, width - 2 * border), border)
        scene.update_top_color(surface)


class NotchScene:
    def __init__(self, surface):
        from winrt.windows.ui.composition import CompositionBorderMode

        compositor = surface.compositor
        self.pill_clip = surface.card.clip
        self.card_border_mode = surface.card.border_mode
        self.clip = compositor.create_rectangle_clip()
        self.clip.left = self.clip.top = 0
        self.clip.top_left_radius = self.clip.top_right_radius = (0, 0)
        surface.card.clip = self.clip
        surface.card.border_mode = CompositionBorderMode.SOFT

        children = surface.interaction.children
        self.shadows = compositor.create_container_visual()
        self.shadow_clip = compositor.create_inset_clip()
        self.shadows.clip = self.shadow_clip
        children.insert_below(self.shadows, surface.card)
        for caster, _, _ in surface.casters:
            children.remove(caster)
            self.shadows.children.insert_at_top(caster)

        self.top_edge = compositor.create_sprite_visual()
        self.top_brush = compositor.create_color_brush()
        self.top_edge.brush = self.top_brush
        self.top_colors = None
        surface.card.children.insert_below(self.top_edge, surface.rim)

    def update_top_color(self, surface):
        colors = surface.appearance[5:7]
        if colors == self.top_colors:
            return
        contrast_rim, color_mode = colors
        self.top_brush.color = ((255, *bytes.fromhex(contrast_rim[1:])) if contrast_rim
                                else native.composition_color(theme.border(color_mode)["top"]))
        self.top_colors = colors

    def restore(self, surface):
        surface.card.clip = self.pill_clip
        surface.card.border_mode = self.card_border_mode
        surface.geometry.offset = (0, 0)
        surface.card.children.remove(self.top_edge)
        children = surface.interaction.children
        for caster, _, _ in surface.casters:
            self.shadows.children.remove(caster)
            children.insert_below(caster, surface.card)
        children.remove(self.shadows)


NOTCH = NotchShape()


def apply_style(surface, style, edge, inset):
    shape = NOTCH if style == "notch" else None
    previous = vars(surface).get("card_shape")
    scene = vars(surface).get("_notch_scene")
    if shape is not previous:
        surface.card_shape = shape
        # Surface.place otherwise treats a same-size move as position-only.
        surface.card_pixels = surface.skin = None
        surface.prepared = False
        if shape is None and scene is not None:
            if surface.target:
                scene.restore(surface)
            surface._notch_scene = None
    elif scene is not None and surface.target:
        scene.update_top_color(surface)
    return ("top", 0) if shape is NOTCH else (edge, inset)
