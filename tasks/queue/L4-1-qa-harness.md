# L4-1: Automated QA harness (lane L4, QA: the sole display owner)

**Model:** gpt-6.2-sol, Medium. **Time box:** 3h. **Branch:** `agent/l4-qa-harness`.

## Goal
One command checks a branch against GOAL.md and prints **PASS/FAIL per criterion**, so the orchestrator reads a summary and a few key images instead of every screenshot. You are the **only** worker that changes scaling or the wallpaper, or takes screenshots. Restore 100% scaling and the original Spotlight wallpaper after every run:
`C:\Users\mohan\AppData\Local\Packages\MicrosoftWindows.Client.CBS_cw5n1h2txyewy\LocalCache\Microsoft\IrisService\15843667515808165354\134407124651180311.jpg`

**The display is yours from the start** (S1 is closed). Build and unit-test the harness first, then run it.

## Owns
`tools/qa/**` (new), `tests/test_qa_tools.py` (new)

## Build `python tools/qa/run.py --worktree <path> --out <dir> [--surfaces ...] [--quick]`
1. **Fixtures:** reuse `C:/Users/mohan/.ao/data/artifacts/glassdesk-v0.7-6/fixtures/` (wallpapers + README). Copy them into `tools/qa/fixtures/`.
2. **Scales:** Windows 100%, 150%, 175% (the display max; see run-log D4) plus app-2x at 100% (an env var or flag that forces surface scale 2.0, to be added by L1 if missing; ask for it). Light and dark wallpaper.
3. **Captures:** dock, island (compact and expanded), each of the 7 widgets, Settings (Tk now; Qt later via `--settings-cmd`). Capture the real composited screen region so the blur is visible.
4. **Pixel gate (criteria 1–2), automated:** for each surface take 400% nearest-neighbour crops of a corner, an icon edge and a text line at 100% and app-2x. Detect:
   - stair-steps: corner/edge boundary pixels without intermediate coverage, run-length of hard steps along the arc
   - colour fringing / halo: chroma spikes or a light/dark ring at the edge versus the neighbouring interior and exterior
   - blurry icons: edge sharpness (max gradient / 10–90% rise width) versus a reference glyph rendered natively at the same pixel size
   - text sharpness versus a native Windows text reference at the same size

   Calibrate thresholds on known-good (S1-A clock, a native Windows window) and known-bad (current main dock/island, 1-bit region) samples. Record the calibration in `tools/qa/README.md`.
5. **Glass check (criterion 3):** stripe/contrast drop inside the surface versus outside, on both wallpapers.
6. **Perf (10–11):** idle CPU (6s settle, 20s sample, all app processes, normalized by logical CPUs), RAM (summed working set), and open time from the `Ctrl+Alt+G` hotkey to fully drawn (`DwmFlush`/frame-stable).
7. **Tests (12):** run `python -m unittest discover -s tests`.
8. **Soak (12):** `--soak 30` samples RAM, GDI/USER handles, thread count and top-level window count every 10s, then fits a trend (leak = sustained positive slope above the threshold) and checks for orphaned windows after exit.
9. **Output:** `<out>/summary.md` (criteria table PASS/FAIL with numbers), `<out>/summary.json`, and `<out>/key/` holding at most 12 images: the worst crop per check plus one contact sheet per scale.

## Done when
- [ ] The harness unit tests pass, including the detectors on synthetic good/bad images
- [ ] Calibration shows S1-A clock = PASS and main's dock corner = FAIL (stair-step)
- [ ] **S1 side-by-side:** run the S1-B QML clock (branch `agent/s1-b`, `spike/qml/`; create its venv from `requirements.txt` outside the repo) and the S1-A clock (`agent/integration`, `GLASSDESK_SPIKE_CLOCK=1`) through the harness at the same position. Commit `docs/qa/s1-compare/` with one side-by-side PNG per scale/wallpaper plus both summaries.
- [ ] A full baseline run on `agent/integration`, with output committed in `docs/qa/baseline/` and `summary.md` included in your done report
- [ ] Display restored (100% + the Spotlight wallpaper above), verified in the report
