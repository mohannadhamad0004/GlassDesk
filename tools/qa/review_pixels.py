"""Numeric detectors for rendered acceptance evidence."""

import numpy as np

from .pixels import luma, rgb


def depth(frame, background, box, scale, design, padding=None, typography=None, *, ink_mask=None, radius=0):
    x, y, right, bottom = box
    width, height = right - x, bottom - y
    if not (0 <= x < right <= frame.width and 0 <= y < bottom <= frame.height):
        return {"pass": False, "reason": "depth bounds extend outside the capture"}
    glass = design["glass"]
    line = max(1, round(glass["border"]["width"] * scale))
    sheen = round(height * glass["sheen"]["height_fraction"])
    actual = luma(rgb(frame))
    reference = luma(rgb(background))
    # Start from the central scanline. The content mask lets us discard
    # both bright and dark foreground, even in densely painted dock rows.
    body = actual[y:bottom, x:right]
    rows = np.quantile(body[:, width // 4:width - width // 4], .25, axis=1)
    if ink_mask is not None and ink_mask.shape == body.shape:
        for index, values in enumerate(body):
            offset = max(0, radius - min(index, height - index - 1) - .5)
            cut = max(2, round(radius - (max(0, radius ** 2 - offset ** 2)) ** .5) + 2)
            clean = values[cut:width - cut][ink_mask[index, cut:width - cut] < 4]
            if len(clean) >= 4:
                rows[index] = np.median(clean)
    if sheen <= 3 * line or height - sheen <= 2 * line:
        return {"pass": False, "reason": "insufficient interior for depth scans"}
    base = float(np.median(rows[sheen:height - line]))
    alpha = (rows - base) / max(255 - base, 1)
    scan = np.arange(line, sheen)
    slope, intercept = np.polyfit(scan, alpha[scan], 1)
    sheen_end = intercept + slope * sheen
    top = (float(np.mean(alpha[:line])) - intercept) / max(1 - intercept, .01)
    bottom_alpha = float(np.mean(alpha[-line:]))
    border_ok = all(abs(measured - glass["border"][edge][-1]) <= .03
                    for measured, edge in ((top, "top"), (bottom_alpha, "bottom")))
    sheen_ok = (slope < 0 and abs(intercept - glass["sheen"]["top"][-1]) <= .025
                and abs(sheen_end - glass["sheen"]["bottom"][-1]) <= .02)
    shadow = np.median((reference - actual)[bottom:, x + width // 3:right - width // 3], axis=1)
    contact_px = round(2 * scale)
    ambient_px = round(24 * scale)
    near = float(shadow[:contact_px].max()) if len(shadow) >= contact_px else None
    far = float(shadow[ambient_px - 1]) if len(shadow) >= ambient_px else None
    # Project the ambient slope back to the contact strip to detect a separate knee.
    start = round(5 * scale)
    knee = None
    if far is not None:
        ambient_slope, ambient_intercept = np.polyfit(np.arange(start, ambient_px),
                                                     shadow[start:ambient_px], 1)
        knee = near - ambient_intercept
        shadow_ok = far >= 1 and ambient_slope < 0 and knee >= 1
    else:
        shadow_ok = False
    padding_ok = padding is not None and padding >= design["space"]["widget_padding"]
    return {"pass": bool(border_ok and sheen_ok and shadow_ok and padding_ok and typography is True),
            "border_top_alpha": top, "border_bottom_alpha": bottom_alpha, "border_pass": border_ok,
            "sheen_top_alpha": float(intercept), "sheen_end_alpha": float(sheen_end),
            "sheen_pass": bool(sheen_ok), "shadow_contact_luma": near, "shadow_24dip_luma": far,
            "shadow_contact_excess_luma": knee, "shadow_pass": bool(shadow_ok),
            "padding_dip": padding, "padding_pass": padding_ok, "typography_pass": typography}


def arc_radius(frame, box, scale, expected, *, background=None):
    """Fit the arc's half-contrast contour with its centre constrained to the tangents."""
    x, y, right, bottom = box
    limit = min(round((expected + 6) * scale), (right - x) // 2, (bottom - y) // 2)
    if limit < 5 or min(x, y) < 2 or right > frame.width or bottom > frame.height:
        return {"pass": False, "reason": "insufficient corner area"}
    values = luma(rgb(frame.crop((x - 2, y, x + limit + 3, y + limit))))
    if background is not None:
        # The rendered shadow is present on both sides of a slightly curved
        # row. Measure its local value instead of the untouched flat fixture.
        outside = np.median(values[:, :2], axis=1)
        inside = np.quantile(values[:, 2:], .20, axis=1)
    else:
        outside = np.median(values[:, :2], axis=1)
        inside = np.median(values[:, -3:], axis=1)
    direction = inside - outside
    coverage = (values - outside[:, None]) / np.where(abs(direction) >= 8, direction, 1)[:, None]
    first = max(1, round(expected * scale * .12))
    last = min(limit, round(expected * scale * .72) + 1)
    edges = []
    for row in range(first, last):
        if abs(direction[row]) < 8:
            continue
        hits = np.flatnonzero(coverage[row] >= .5)
        if not len(hits):
            continue
        col = int(hits[0])
        if col <= 2 or coverage[row, col - 1] >= .5:
            continue
        edge = col - 2 - .5 + (.5 - coverage[row, col - 1]) / (coverage[row, col] - coverage[row, col - 1])
        if edge >= .75:
            edges.append((edge, row + .5))
    if len(edges) < 3:
        return {"pass": False, "samples": len(edges), "expected_dip": expected, "reason": "no measurable arc"}
    px, py = np.array(edges).T
    # (x-r)^2 + (y-r)^2 = r^2. The larger root is the rounded-rectangle arc.
    radii = px + py + np.sqrt(2 * px * py)
    fitted = float(np.median(radii)) / scale
    residual = float(np.median(abs(radii / scale - fitted)))
    return {"pass": abs(fitted - expected) <= 1 and residual <= 1,
            "radius_dip": fitted, "expected_dip": expected, "residual_dip": residual, "samples": len(edges)}


def clip_radius(radii_px, scale, expected, requested):
    """Fit a circle to samples of the live rounded rectangle clip's quarter ellipse."""
    if not radii_px or min(radii_px) <= 0 or requested is None:
        return {"pass": False, "expected_dip": expected, "reason": "live clip or requested radius unavailable"}
    angles = np.linspace(0, np.pi / 2, 33)[1:-1]
    px = radii_px[0] * (1 - np.cos(angles))
    py = radii_px[1] * (1 - np.sin(angles))
    radii = (px + py + np.sqrt(2 * px * py)) / scale
    fitted = float(np.median(radii))
    residual = float(np.max(np.abs(radii - fitted)))
    return {"pass": abs(fitted - expected) <= 1 and abs(fitted - requested) <= 1 and residual <= 1,
            "radius_dip": fitted, "expected_dip": expected, "requested_dip": requested,
            "geometry_radius_dip": [value / scale for value in radii_px],
            "residual_dip": residual, "samples": len(radii), "method": "live rounded rectangle geometry"}


def private_use(value):
    return isinstance(value, str) and bool(value) and all(
        0xe000 <= ord(char) <= 0xf8ff for char in value)


def type_contrast(draws, design, appearance="dark"):
    """Check the type hierarchy in the live widget, dock, and island draws."""
    definitions = design["type"]
    palette = design.get("modes", {}).get(appearance, design["color"])
    label_target = palette["label"][3]
    type_pairs = {(definitions[name]["size"], definitions[name]["weight"])
                  for name in ("clock", "title", "body", "label", "caption")}
    matching = sum((row["size"], row["weight"]) in type_pairs for row in draws)
    labels = [row for row in draws if row["role"] == "label"]
    valid_labels = [row for row in labels if abs(row["alpha"] - label_target) <= .03]
    caption_style = definitions["caption"]
    captions = [row for row in draws if (row["size"], row["weight"]) ==
                (caption_style["size"], caption_style["weight"]) and any(c.isalpha() for c in row["value"])]
    uppercase = [row for row in captions if row["value"].isupper()]
    return {"pass": bool(matching) and len(valid_labels) == len(labels) and len(uppercase) == len(captions),
            "draws": len(draws), "token_sizes_and_weights": matching,
            "labels": len(labels), "labels_at_token_alpha": len(valid_labels),
            "captions": len(captions), "uppercase_captions": len(uppercase)}


def clock_type(draws, design):
    typography = design["type"]
    return (any(row["size"] == typography["clock"]["size"] and row["weight"] == typography["clock"]["weight"]
                and row["tabular"] and row["role"] == "text_primary" for row in draws)
            and any(row["size"] == typography["caption"]["size"] and row["weight"] == typography["caption"]["weight"]
                    and row["value"].isupper() and row["role"] == "text_secondary" for row in draws))


def easing_window(easing):
    """Time fraction between 2% and 98% progress on the configured Bézier."""
    u = np.linspace(0, 1, 1001)
    x1, y1, x2, y2 = easing
    first, second, end = 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3
    return float(np.diff(np.interp((.02, .98), first * y1 + second * y2 + end,
                                  first * x1 + second * x2 + end))[0])


def motion(samples, refresh_ms, *, easing=None):
    """Bracket a transition by its first changed and first settled display samples."""
    if len(samples) < 4:
        return {"pass": False, "frames": len(samples), "reason": "insufficient frame samples"}
    times, progress = np.array(samples).T
    changed = np.flatnonzero(progress >= .02)
    settled = np.flatnonzero(progress >= .98)
    if not len(changed) or not len(settled) or changed[0] == 0 or settled[0] <= changed[0]:
        return {"pass": False, "frames": len(samples), "reason": "no resolved animated transition"}
    first_changed, last = int(changed[0]), int(settled[0])
    first = first_changed - 1
    duration = float(times[last] - times[first])
    frame_times = times[first:last + 1]
    changes = np.flatnonzero(abs(np.diff(progress[first:last + 1])) >= .002) + first + 1
    visible = np.unique(np.r_[first, changes, last])
    visible_times = times[visible]
    gaps = np.diff(visible_times)
    gap = float(gaps.max())
    # Allow only QPC conversion noise at the two-refresh boundary.
    long_gaps = []
    for left, right, length in zip(visible[:-1], visible[1:], gaps):
        if length <= 2 * refresh_ms + .05:
            continue
        missed = bool(np.any(np.rint(np.diff(times[left:right + 1]) / refresh_ms) > 1))
        long_gaps.append({"start_ms": float(times[left]), "end_ms": float(times[right]),
                          "duration_ms": float(length), "missed_capture": missed})
    stutters = sum(not gap["missed_capture"] for gap in long_gaps)
    unverified = len(long_gaps) - stutters
    fraction = easing_window(easing) if easing else 1
    # The outside timestamps bracket the transition. Use the progress on
    # either side of each threshold to estimate the crossing within its frame.
    lower = float(np.interp(.02, progress[first:first_changed + 1], times[first:first_changed + 1]))
    upper = float(np.interp(.98, progress[last - 1:last + 1], times[last - 1:last + 1]))
    full_duration = (upper - lower) / fraction
    # L4-6 specifies D20's one-60-Hz-frame duration allowance explicitly.
    # The live refresh above remains the basis for classifying gaps.
    duration_ok = 103.3 <= full_duration <= 196.7
    return {"pass": duration_ok and not stutters, "duration_pass": duration_ok,
            "frames": last - first + 1, "changed_frames": len(changes), "duration_ms": duration,
            "threshold_crossings_ms": [lower, upper],
            "estimated_full_duration_ms": full_duration, "duration_limits_ms": [103.3, 196.7],
            "max_gap_ms": gap, "max_capture_gap_ms": float(np.diff(frame_times).max()),
            "refresh_ms": refresh_ms, "stutter_gaps": stutters, "capture_gap_count": unverified,
            "long_gaps": long_gaps}


def alignment(frames):
    """Compare body, shadow caster and content extents for each sampled scene."""
    errors = [max(abs(a - b) for box in frame[1:] for a, b in zip(frame[0], box))
              for frame in frames if len(frame) >= 4]
    distinct = len({tuple(frame[0]) for frame in frames if frame})
    worst = max(errors, default=None)
    return {"pass": len(errors) == len(frames) and distinct >= 3 and worst is not None and worst <= 1,
            "frames": len(frames), "complete_frames": len(errors), "distinct_boxes": distinct, "max_error_px": worst}
