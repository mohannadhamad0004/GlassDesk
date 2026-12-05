"""Measure composited ink against the same pixels with the ink hidden."""

import numpy as np
from PIL import Image, ImageFilter


MIN_RATIO = 4.5
CHART_MIN_RATIO = 3.0


def luminance(rgb):
    channels = np.asarray(rgb, dtype=float) / 255
    linear = np.where(channels <= 0.04045, channels / 12.92, ((channels + 0.055) / 1.055) ** 2.4)
    return linear @ (0.2126, 0.7152, 0.0722)


def ratio(ink, background):
    ink, background = luminance(ink), luminance(background)
    return (np.maximum(ink, background) + 0.05) / (np.minimum(ink, background) + 0.05)


def paired_pixels(frame, clean):
    """Return RGB pixels and the mask of ink removed in the paired capture."""
    frame, clean = np.asarray(frame, dtype=np.int16), np.asarray(clean, dtype=np.int16)
    if frame.shape != clean.shape or frame.ndim != 3 or frame.shape[2] != 3 or not frame.size:
        raise ValueError("contrast requires aligned, nonempty RGB samples")
    return frame, clean, np.max(np.abs(frame - clean), axis=2) >= 2


def measure_ring(frame, changed, box, rgba, *, minimum=MIN_RATIO):
    """Measure theme ink at full glyph coverage on the live background of a draw."""
    left, top, right, bottom = box
    ys, xs = np.nonzero(changed[top:bottom, left:right])
    if len(xs) < 3:
        return {"ratio": None, "reason": "fewer than three changed pixels"}
    left, right = left + int(xs.min()), left + int(xs.max()) + 1
    top, bottom = top + int(ys.min()), top + int(ys.max()) + 1
    height, width = changed.shape
    x0, x1 = max(0, left - 4), min(width, right + 4)
    y0, y1 = max(0, top - 4), min(height, bottom + 4)
    x, y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
    dx = np.maximum(left - x, x - right + 1)
    dy = np.maximum(top - y, y - bottom + 1)
    distance = np.maximum(dx, dy)
    ring = (2 <= distance) & (distance <= 4) & ~changed[y0:y1, x0:x1]
    samples = frame[y0:y1, x0:x1][ring]
    if not len(samples):
        return {"ratio": None, "reason": "no clean pixels in the background ring"}
    # Choose the median-luminance sample, keeping its observed RGB channels
    # together so alpha composition is calculated against the same color.
    order = np.argsort(luminance(samples), kind="stable")
    background = samples[order[(len(order) - 1) // 2]]
    ink = np.asarray(rgba[:3]) * rgba[3] + background * (1 - rgba[3])
    value = float(ratio(ink, background))
    return {"ratio": value, "pass": value >= minimum, "samples": len(samples),
            "ink_box": (left, top, right, bottom), "background_rgb": background.tolist(),
            "effective_rgb": ink.tolist(), "background_luminance": float(luminance(background))}


def measure(ink, background, *, minimum=MIN_RATIO):
    """Use stroke interiors and preserve the local background at every sampled pixel."""
    ink, background = np.asarray(ink, dtype=np.int16), np.asarray(background, dtype=np.int16)
    if ink.shape != background.shape or ink.ndim != 3 or ink.shape[2] != 3 or not ink.size:
        raise ValueError("contrast requires aligned, nonempty RGB samples")
    change = np.max(np.abs(ink - background), axis=2)
    changed = change >= 2
    if changed.sum() < 3:
        return {"ratio": None, "samples": 0, "reason": "fewer than three changed pixels"}
    # Local peaks reject antialiased edges without favoring one end of a wallpaper gradient.
    peak = np.asarray(Image.fromarray(change.astype(np.uint8)).filter(ImageFilter.MaxFilter(7)))
    core = changed & (change >= 0.97 * peak) & (peak >= 0.5 * np.quantile(change[changed], 0.9))
    if core.sum() < 3:
        return {"ratio": None, "samples": int(core.sum()), "reason": "too few ink interior pixels"}
    values = ratio(ink[core], background[core])
    result = float(np.quantile(values, 0.1))
    return {"ratio": result, "samples": int(core.sum()), "pass": result >= minimum}
