"""Summarize a full Criterion 1 capture and retain the lowest-contrast crops."""

import argparse
from collections import defaultdict
import gzip
from itertools import product
import json
from pathlib import Path

from PIL import Image

from . import run, runtime
from .contrast_run import APPEARANCES


SURFACES = (*runtime.SURFACES, "search")
CONDITIONS = tuple(product((tag for tag, _, _ in run.MATRIX), APPEARANCES, ("light", "dark")))


def cell_key(row):
    return row["scale"], row["appearance"], row["wallpaper"], row["surface"]


def scores(rows, metric):
    samples = [(capture, draw, metric(draw)) for capture in rows for draw in capture.get("draws", [])]
    measured = [sample for sample in samples if sample[2] is not None and sample[2].get("ratio") is not None]
    worst = min(measured, key=lambda sample: sample[2]["ratio"], default=None)
    missing = sum(sample[2] is not None for sample in samples) - len(measured)
    failed = sum(not sample[2]["pass"] for sample in measured)
    return worst, failed, missing


def metric_display(score, *, complete):
    worst, failed, missing = score
    if worst is None and not missing:
        return "—" if complete else "FAIL · —"
    ratio = f"{worst[2]['ratio']:.2f}:1" if worst else "—"
    status = "PASS" if complete and not (failed or missing) else "FAIL"
    return f"{status} · {ratio}"


def cells(result):
    grouped = defaultdict(list)
    for capture in result["captures"]:
        grouped[cell_key(capture)].append(capture)

    for scale, mode, wallpaper in CONDITIONS:
        for surface in SURFACES:
            captures = grouped[scale, mode, wallpaper, surface]
            expected = set(range(-1, 6)) if surface == "settings" else {None}
            seen = {row.get("page") for row in captures if row.get("scale_verified") and row.get("draws")}
            yield {
                "key": (scale, mode, wallpaper, surface),
                "primary": scores(captures, lambda draw: draw),
                "peak": scores(captures, lambda draw: draw.get("ink_peak", {})),
                "native": scores(captures, lambda draw: draw.get("native", {}) if draw["kind"] != "chart" else None),
                "missing_captures": len(expected - seen),
            }


def crop_pair(source, output, sample):
    capture, draw, _ = sample
    left, top, right, bottom = draw.get("ink_box", draw["box"])
    stem = draw.get("capture", capture["capture"])
    with (Image.open(source / f"{stem}.png") as frame,
          Image.open(source / f"{stem}-background.png") as clean):
        box = (max(0, left - 12), max(0, top - 12), min(frame.width, right + 12),
               min(frame.height, bottom + 12))
        ink, background = frame.crop(box), clean.crop(box)
    image = Image.new("RGB", (ink.width * 2 + 2, ink.height), "white")
    image.paste(ink, (0, 0))
    image.paste(background, (ink.width + 2, 0))
    image.save(output)


def reading(sample, metric):
    result = sample[1].get(metric, {})
    if result.get("ratio") is not None:
        return f"{result['ratio']:.2f}:1"
    return "—"


def passes(row):
    return not (row["missing_captures"] or any(row["primary"][1:]))


def write_report(source, output):
    raw = (source / "contrast.json").read_bytes()
    result = json.loads(raw)
    rows = list(cells(result))
    output.mkdir(parents=True, exist_ok=True)
    crops = output / "worst"
    crops.mkdir(exist_ok=True)
    (output / "contrast.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    native = result.get("native", [])
    passed = sum(map(passes, rows))
    modes = " · ".join(f"{mode}: {sum(passes(row) for row in rows if row['key'][1] == mode)}/96"
                       for mode in APPEARANCES)
    summary = [
        "# GlassDesk v3 Criterion 1 · V16 live contrast", "",
        f"Product commit `{result['commit']}`. **{passed}/{len(rows)} cells passed**. {modes}. "
        f"The runner recorded {len(result['captures'])} capture rows. "
        f"Group errors recorded: {len(result['errors'])}.",
        "",
        "Text and Fluent glyphs use 4.5:1. The foreground RGB and alpha come from each observed draw. "
        "The effective foreground is alpha-composited over the median-luminance RGB sample in the live "
        "2–4 physical pixel ring. Pixels that changed when ink was hidden are excluded from this ring. "
        "The ring follows the visible ink bounds inside each draw's layout box.",
        "",
        "V10 excludes full-color shell artwork. V11 keeps the 3:1 stroke gate for charts. Ink-peak "
        "compares the stroke interiors from the paired images. The Windows reference uses a native "
        "Rich Edit text sample or a system glyph at the same physical font size, with the measured background "
        "and effective foreground from the app draw. Charts have no native text reference.",
        "",
        "The V16 verdict requires all expected captures at their verified scales and all app draws to "
        "meet their threshold. Settings combines Quick setup and six Advanced pages in one cell. "
        "The ink-peak and native verdicts are diagnostic. Ratios in the cell table are the lowest measured "
        "ratio in each column and can belong to different draws.",
        "",
        "[Per-draw measurements and capture errors](contrast.json.gz)", "",
        "## Native calibration", "",
        "| Native control | Expected | V16 | Ink-peak | Calibrated |",
        "|---|---:|---:|---:|---|",
    ]
    for row in native:
        frame = source / f"{row['sample']}.png"
        if frame.is_file():
            (crops / frame.name).write_bytes(frame.read_bytes())
        peak = row.get("ink_peak_ratio")
        primary = row.get("ratio")
        summary.append(f"| [{row['sample']}](worst/{frame.name}) | {row['expected_ratio']:.2f}:1 | "
                       f"{f'{primary:.2f}:1' if primary is not None else '—'} | "
                       f"{f'{peak:.2f}:1' if peak is not None else '—'} | "
                       f"{'PASS' if row['calibrated'] else 'FAIL'} |")
    summary.extend(["", "## Lowest-contrast crops", "",
                    "Each crop shows the captured ink on the left and the corresponding backdrop capture "
                    "on the right. The diagnostic values in this table refer to the same draw.", "",
                    "| Surface | Condition | Draw | V16 | Ink-peak | Native |",
                    "|---|---|---|---:|---:|---:|"])
    for surface in SURFACES:
        candidates = [row["primary"][0] for row in rows if row["key"][-1] == surface and row["primary"][0]]
        if not candidates:
            continue
        sample = min(candidates, key=lambda item: item[2]["ratio"])
        capture, draw, primary = sample
        name = f"{surface}.png"
        crop_pair(source, crops / name, sample)
        condition = " / ".join(cell_key(capture)[:3])
        summary.append(f"| [{surface}](worst/{name}) | {condition} | {draw['kind']} | {primary['ratio']:.2f}:1 | "
                       f"{reading(sample, 'ink_peak')} | {reading(sample, 'native')} |")

    summary.extend(["", "### Lowest text or glyph ink-peak per scale", "",
                    "| Scale | Surface | Draw size | V16 | Ink-peak | Native |",
                    "|---|---|---:|---:|---:|---:|"])
    for scale, _, _ in run.MATRIX:
        candidates = [(capture, draw, draw["ink_peak"]) for capture in result["captures"]
                      if capture["scale"] == scale for draw in capture.get("draws", [])
                      if draw["kind"] != "chart" and draw.get("ink_peak", {}).get("ratio") is not None]
        if not candidates:
            continue
        sample = min(candidates, key=lambda item: item[2]["ratio"])
        capture, draw, peak = sample
        name = f"ink-peak-{scale}.png"
        crop_pair(source, crops / name, sample)
        primary = f"{draw['ratio']:.2f}:1" if draw["ratio"] is not None else "—"
        summary.append(f"| [{scale}](worst/{name}) | {capture['surface']} | {draw.get('size_px', '—')} px | "
                       f"{primary} | {peak['ratio']:.2f}:1 | {reading(sample, 'native')} |")

    summary.extend(["", "## Cell results", "",
                    "| Scale | Mode | Fixture | Surface | V16 | Ink-peak | Native | Capture gaps | Unmeasured draws |",
                    "|---|---|---|---|---|---|---|---:|---:|"])
    for row in rows:
        complete = not row["missing_captures"]
        verdicts = [metric_display(row[metric], complete=complete) for metric in ("primary", "peak", "native")]
        if verdicts[0] == "—":
            verdicts[0] = "FAIL · —"
        summary.append("| " + " | ".join((*row["key"], *verdicts, str(row["missing_captures"]),
                                          str(row["primary"][2]))) + " |")

    restoration = result.get("restoration", {})
    summary.extend(["", "## Desktop restoration", ""])
    summary.extend(f"- {state.capitalize()} {'verified' if verified else 'unverified'}."
                   for state, verified in restoration.items())
    (output / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_report(args.source, args.output)


if __name__ == "__main__":
    main()
