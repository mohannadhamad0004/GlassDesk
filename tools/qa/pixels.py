"""Image measurements shared by the live harness and synthetic tests."""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def rgb(image):
    return np.asarray(image.convert("RGB"), dtype=float)


def luma(values):
    return values @ np.array((0.2126, 0.7152, 0.0722))


def zoom(image):
    return image.resize((image.width * 4, image.height * 4), Image.Resampling.NEAREST)


def icon_fringe(image, tone, threshold=18):
    """Find edge pixels beyond both the local glass background and inner icon."""
    colors = rgb(image)
    values = luma(colors)
    if min(values.shape) < 7:
        return {"pass": False, "reason": "icon crop too small"}
    # The two-pixel perimeter is outside the draw bounds. Interpolate the
    # backdrop from both axes and choose the axis with the calmer endpoints.
    left, right = np.median(colors[:, :2], axis=1), np.median(colors[:, -2:], axis=1)
    top, bottom = np.median(colors[:2], axis=0), np.median(colors[-2:], axis=0)
    horizontal = left[:, None] + (right - left)[:, None] * np.linspace(0, 1, values.shape[1])[None, :, None]
    vertical = top + (bottom - top) * np.linspace(0, 1, values.shape[0])[:, None, None]
    horizontal_change = np.max(abs(right - left), axis=1)
    vertical_change = np.max(abs(bottom - top), axis=1)
    background = np.where((horizontal_change[:, None] <= vertical_change)[..., None], horizontal, vertical)
    ink = np.max(abs(colors - background), axis=2) > 12
    # Only background connected to the crop perimeter can be outside the
    # icon. A similar-coloured pixel inside a logo cannot start an edge scan.
    exterior = np.zeros((values.shape[0] + 2, values.shape[1] + 2), dtype=np.uint8)
    exterior[1:-1, 1:-1] = np.where(ink, 255, 0)
    outside = Image.fromarray(exterior).copy()
    ImageDraw.floodfill(outside, (0, 0), 127)
    outside = np.asarray(outside)[1:-1, 1:-1] == 127
    edge = values[2:-2, 2:-2]
    signed = 1 if tone == "dark" else -1
    backdrop = signed * (edge - luma(background)[2:-2, 2:-2])
    scores = np.zeros_like(edge)
    scans = np.zeros_like(edge, dtype=bool)
    height, width = edge.shape
    for dy, dx in ((1, 0), (0, 1), (1, 1), (1, -1), (-1, 0), (0, -1), (-1, -1), (-1, 1)):
        exterior_neighbor = outside[2-dy:2-dy+height, 2-dx:2-dx+width]
        near = values[2+dy:2+dy+height, 2+dx:2+dx+width]
        far = values[2+2*dy:2+2*dy+height, 2+2*dx:2+2*dx+width]
        core = ink[2+2*dy:2+2*dy+height, 2+2*dx:2+2*dx+width]
        boundary = exterior_neighbor & core
        scans |= boundary
        # A one-pixel gap between two native strokes is not an inner
        # foreground sample. Use the stronger of both inward samples.
        excess = np.minimum(signed * (edge - near), signed * (edge - far))
        scores = np.maximum(scores, np.where(boundary, np.minimum(backdrop, excess), 0))
    points = np.argwhere(scores > threshold)
    return {"pass": bool(scans.any() and not len(points)), "edge_samples": int(scans.sum()),
            "threshold_luma": threshold, "worst_luma": round(float(scores.max()), 2),
            "halo_pixels": len(points), "points_xy": [[int(x)+2, int(y)+2] for y, x in points]}


def shell_reference(source, size):
    """Independently area-filter original premultiplied BGRA to the draw size."""
    height, width = source.shape[:2]
    factor = min(1, size / max(width, height))
    w, h = max(1, round(width * factor)), max(1, round(height * factor))

    def weights(count, output):
        boundaries = np.arange(output + 1) * count / output
        texels = np.arange(count)
        overlap = np.minimum(boundaries[1:, None], texels + 1) - np.maximum(boundaries[:-1, None], texels)
        return np.maximum(0, overlap) * (output / count)

    reference = np.zeros((size, size, 4), dtype=float)
    left, top = (size - w) // 2, (size - h) // 2
    wy, wx = weights(height, h), weights(width, w)
    filtered = np.stack([wy @ channel @ wx.T for channel in source.transpose(2, 0, 1)])
    reference[top:top + h, left:left + w] = filtered[[2, 1, 0, 3]].transpose(1, 2, 0)
    return reference


def shell_prediction(image, reference):
    """Composite the original icon over the estimated glass at its snapped bounds."""
    actual = rgb(image)
    if actual.shape[:2] != (reference.shape[0] + 4, reference.shape[1] + 4):
        return None
    rgba = np.pad(reference, ((2, 2), (2, 2), (0, 0)))
    alpha = rgba[:, :, 3]
    h, w = alpha.shape
    left, right = actual[:, :1], actual[:, -1:]
    top, bottom = actual[:1], actual[-1:]
    x = np.linspace(0, 1, w)[None, :, None]
    y = np.linspace(0, 1, h)[:, None, None]
    # Use only the outermost border as a backdrop reference. The calmer
    # opposing edges are less likely to contain unrelated neighbourhood ink.
    horizontal = left * (1 - x) + right * x
    vertical = top * (1 - y) + bottom * y
    background = np.where(
        (np.max(abs(right-left), axis=2) <= np.max(abs(bottom-top), axis=2))[..., None],
        horizontal, vertical)
    return rgba[:, :, :3] + background * (1 - alpha[..., None] / 255), alpha


def shell_fringe(image, reference, threshold=8):
    """Compare fractional source-over and clear exterior at their snapped coordinates."""
    model = shell_prediction(image, reference)
    if model is None:
        return {"pass": False, "reason": "source and snapped crop dimensions differ"}
    predicted, alpha = model
    actual = rgb(image)
    residual = luma(actual - predicted)
    fractional = (alpha > 0) & (alpha < 250)
    opaque = alpha >= 250
    outline = Image.fromarray(np.uint8(alpha > 0) * 255).filter(ImageFilter.MaxFilter(5))
    exterior = (alpha == 0) & (np.asarray(outline) > 0)
    # The padding is for backdrop estimation. Running dots and other UI
    # drawn beyond the snapped icon belong to the surrounding surface.
    exterior[:2, :] = False
    exterior[-2:, :] = False
    exterior[:, :2] = False
    exterior[:, -2:] = False

    def stats(mask):
        values = residual[mask]
        points = np.argwhere(mask & (abs(residual) > threshold))
        return {"samples": len(values), "min_luma": round(float(values.min()), 2) if len(values) else None,
                "max_luma": round(float(values.max()), 2) if len(values) else None,
                "failures": len(points), "points_xy": [[int(x), int(y)] for y, x in points]}

    edge, clear = stats(fractional), stats(exterior)
    return {"pass": bool((fractional | opaque).any() and not edge["failures"] and not clear["failures"]),
            "method": "area-source-over", "threshold_luma": threshold,
            "fractional": edge, "clear_exterior": clear, "opaque_samples": int(opaque.sum())}


def longest_run(values):
    longest = current = 0
    for value in values:
        current = current + 1 if value else 0
        longest = max(current, longest)
    return longest


def corner(frame, backdrop, origin, radius):
    """Project corner pixels onto the observed backdrop-to-body colour segment."""
    x, y = origin
    if radius < 7 or x < 2 or y < 0 or x + radius + 8 > frame.width or y + radius > frame.height:
        return {"pass": False, "reason": "insufficient pixels for corner profile"}
    actual, reference = rgb(frame), rgb(backdrop)
    inside = np.median(actual[y + 2:y + radius, x + radius + 2:x + radius + 8], axis=1)
    inside = np.vstack((inside[:1], inside[:1], inside))
    rows, edges, fractions, rings, chroma = [], [], [], [], []
    for row in range(max(2, round(radius * 0.14)), round(radius * 0.82)):
        observed = actual[y + row, x - 2:x + radius + 2]
        outside = reference[y + row, x - 2:x + radius + 2]
        direction = inside[row] - outside
        length = np.einsum("ij,ij->i", direction, direction)
        coverage = np.einsum("ij,ij->i", observed - outside, direction) / np.maximum(length, 1)
        hits = np.flatnonzero(coverage >= 0.55)
        if not hits.size or np.median(length) < 225:
            continue
        edge = int(hits[0])
        start, end = max(0, edge - 1), edge + 2
        local = coverage[start:end]
        inferred = outside[start:end] + np.clip(local, 0, 1)[:, None] * direction[start:end]
        residual = observed[start:end] - inferred
        rows.append(row)
        edges.append(edge - 2)
        fractions.append(bool(np.any((local > 0.18) & (local < 0.82))))
        rings.append(float(np.max(np.abs(luma(residual)))))
        chroma.append(float(np.max(np.ptp(residual, axis=1))))
    if len(rows) < 5 or max(edges) - min(edges) < 2:
        return {"pass": False, "reason": "insufficient measurable arc", "rows": len(rows)}

    steps = longest_run(not item for item in fractions)
    coverage = float(np.mean(fractions))
    fringe = float(np.percentile(chroma, 80))
    halo = float(np.percentile(rings, 80))
    shape = (np.array(edges) + np.sqrt(np.maximum(0, radius ** 2 - (radius - np.array(rows)) ** 2)))
    # Fit the horizontal centre for radii measured in whole screen pixels.
    arc_error = float(np.median(np.abs(shape - np.median(shape))))
    return corner_verdict({"rows": len(rows), "radius_px": radius, "intermediate_fraction": coverage,
                           "longest_hard_run_px": steps, "fringe_rgb": fringe,
                           "halo_luma": halo, "arc_error_px": arc_error})


def corner_verdict(stats):
    radius = stats["radius_px"]
    smooth = stats["intermediate_fraction"] >= 0.40 and stats["longest_hard_run_px"] <= max(4, round(radius / 4))
    fringe = stats["fringe_rgb"] <= 34
    halo = stats["halo_luma"] <= 23
    return {**stats, "radius_px": radius, "steps_pass": smooth, "fringe_pass": fringe,
            "halo_pass": halo, "pass": smooth and fringe and halo}


def edge_profile(image):
    """Summarise locally monotonic edge scans in both pixel axes."""
    values = luma(rgb(image))
    strengths, widths = [], []
    for axis in (values, values.T):
        if axis.shape[1] < 5:
            continue
        # Measure the strongest step against a five-sample local contrast.
        segments = np.lib.stride_tricks.sliding_window_view(axis, 5, axis=1)
        changes = np.diff(segments, axis=-1)
        span = np.abs(segments[..., -1] - segments[..., 0])
        gradient = np.abs(changes).max(axis=-1)
        monotone = np.abs(changes).sum(axis=-1) <= (span + 10)
        usable = (span >= 35) & monotone & (np.argmax(np.abs(changes), axis=-1) == 1)
        for scan in segments[usable]:
            curve = (scan - scan[0]) / (scan[-1] - scan[0])
            curve = np.maximum.accumulate(np.clip(curve, 0, 1))
            widths.append(float(np.interp(0.9, curve, np.arange(5)) -
                                np.interp(0.1, curve, np.arange(5))))
        strengths.extend((gradient[usable] / span[usable]).tolist())
    if not widths:
        return {"edges": 0}
    return {"edges": len(widths), "gradient": float(np.percentile(strengths, 75)),
            "rise_px": float(np.percentile(widths, 25))}


def sharpness(image, reference):
    actual, expected = edge_profile(image), edge_profile(reference)
    # A one-level luma rounding error on the shortest eligible 35-level
    # edge can shift the normalized gradient by about 0.03. Edge interpolation
    # adds up to 0.15 px of tolerance to the two threshold crossings.
    gradient_noise, rise_noise = .03, .15
    passed = (actual["edges"] >= 5 and expected["edges"] >= 5
              and actual["gradient"] + gradient_noise >= expected["gradient"]
              and actual["rise_px"] <= expected["rise_px"] + rise_noise)
    return {"pass": passed, "sample": actual, "native": expected,
            "noise": {"gradient": gradient_noise, "rise_px": rise_noise}}


def match_reference_contrast(reference, sample, *, dark_reference=False):
    """Match the observed contrast without changing the native edge geometry."""
    levels = luma(rgb(sample))
    background = float(np.median(np.r_[levels[:2].ravel(), levels[-2:].ravel(),
                                      levels[:, :2].ravel(), levels[:, -2:].ravel()]))
    low, high = np.percentile(levels, [1, 99])
    ink = low if background - low > high - background else high
    coverage = luma(rgb(reference)) / 255
    if dark_reference:
        coverage = 1 - coverage
    return Image.fromarray(np.rint(background + coverage * (ink - background)).astype(np.uint8))


def shell_sharpness(image, reference):
    model = shell_prediction(image, reference)
    if model is None:
        return {"pass": False, "reason": "source and snapped crop dimensions differ"}
    native = Image.fromarray(np.rint(model[0]).clip(0, 255).astype(np.uint8))
    return sharpness(image, native)


def band(image):
    """Keep the fixture's narrow stripes around 7–15 pixels, rejecting broad tint."""
    values = luma(rgb(image))
    return (2 * values[4:-4, 4:-4] -
            (values[4:-4, :-8] + values[4:-4, 8:] +
             values[:-8, 4:-4] + values[8:, 4:-4]) * 0.5)


def stripe_transfer(captured, fixture):
    observed, source = band(captured), band(fixture)
    if not observed.size:
        return None
    # Ignore high-contrast foreground strokes and estimate transmission in robust tiles.
    transfers, contrasts = [], []
    for y in range(0, observed.shape[0] - 15, 16):
        for x in range(0, observed.shape[1] - 15, 16):
            local = np.s_[y:y + 16, x:x + 16]
            a, b = observed[local].ravel(), source[local].ravel()
            keep = np.abs(a - np.median(a)) < 12
            if keep.sum() < 175 or np.std(b[keep]) < 4:
                continue
            a, b = a[keep], b[keep]
            transfers.append(float(np.cov(a, b, ddof=0)[0, 1] / np.var(b)))
            contrasts.append(float(np.std(a) / np.std(b)))
    if not transfers:
        return None
    return {"tiles": len(transfers), "stripe_gain": float(np.median(transfers)),
            "contrast_ratio": float(np.median(contrasts))}


def exterior_error(capture, fixture, origin, size, minimum_clear=None):
    x, y = origin
    right, lower = x + size[0], y + size[1]
    a, b = rgb(capture), rgb(fixture)
    corners = [(slice(top, top + 8), slice(left, left + 8))
               for top in (0, capture.height - 8) for left in (0, capture.width - 8)
               if (top + 8 <= y or top >= lower) and (left + 8 <= x or left >= right)]
    errors = sorted(float(np.abs(a[box] - b[box]).mean()) for box in corners)
    if minimum_clear is not None:
        return errors[minimum_clear - 1] if len(errors) >= minimum_clear else None
    return max(errors, default=None)


def wallpaper_match(capture, fixture):
    difference = np.max(np.abs(rgb(capture) - rgb(fixture)), axis=2)
    return not difference.size or float(np.mean(difference > 12)) < 0.03


def body_offset(frame, fixture, bounds, tolerance=6):
    """Find the visible top and left edge around the expected body origin."""
    x, y, right, bottom = bounds
    signal = luma(rgb(frame) - rgb(fixture))
    horizontal = signal[y - tolerance:y + tolerance + 1, x + (right - x) // 3:right - (right - x) // 3]
    vertical = signal[y + (bottom - y) // 3:bottom - (bottom - y) // 3, x - tolerance:x + tolerance + 1]
    dy = int(np.argmax(np.median(np.abs(np.diff(horizontal, axis=0)), axis=1))) - tolerance + 1
    dx = int(np.argmax(np.median(np.abs(np.diff(vertical, axis=1)), axis=0))) - tolerance + 1
    return dx, dy


def glass(light, dark):
    """Require both stripe attenuation and low-frequency wallpaper transmission."""
    if any(item is None for item in (light, dark)):
        return {"pass": False, "reason": "missing matched light/dark interiors"}
    light_frame, light_fixture = light
    dark_frame, dark_fixture = dark
    if light_frame.size != dark_frame.size:
        return {"pass": False, "reason": "interior size changed between wallpapers"}
    stats = [stripe_transfer(*pair) for pair in (light, dark)]
    delta = np.median(np.abs(luma(rgb(light_frame)) - luma(rgb(dark_frame))))
    source_delta = np.median(np.abs(luma(rgb(light_fixture)) - luma(rgb(dark_fixture))))
    retention = float(delta / max(source_delta, 1))
    return {"pass": bool(all(stat and abs(stat["stripe_gain"]) <= 0.55 for stat in stats)
                         and 0.07 <= retention <= 0.80),
            "light": stats[0], "dark": stats[1], "wallpaper_retention": retention}
