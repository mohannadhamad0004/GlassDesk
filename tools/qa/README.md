# GlassDesk Windows QA

Run from the repository root in the interactive Windows session that owns the display. Use a fresh output directory.

```powershell
python -m pip install -r tools/qa/requirements.txt
python -m unittest discover -s tests
python tools/qa/run.py --worktree C:/path/to/target --out C:/path/to/evidence --soak 30
```

`--quick` captures both wallpapers and the flat grey fixture at Windows 100% and runs the target unit suite. `--surfaces` accepts `dock`, `island-compact`, `island-expanded`, `clock`, `date`, `calendar`, `battery`, `performance`, `network`, `music`, and `settings`. The process exits 1 if any acceptance criterion fails or lacks evidence. See `summary.md` for the criteria, `summary.json` for the measurements and screen coordinates, and `key/` for up to ten curated images. Raw compositor frames, 400% nearest-neighbour crops and logs are available separately in the same run.

For an acceptance run, check out the target commit in a separate detached worktree and pass that path as `--worktree`. The target should stay on the same commit for the entire run. Omit `--soak` when the stability run is deferred. Row 12 requires a full soak. `--soak-result` merges an existing completed soak into the report when its commit matches the capture target or has identical `src/` and `contracts/` trees. The report shows both commits when they differ.

For a visible interaction soak followed by the full matrix, run both against the same pinned worktree:

```powershell
python -m tools.qa.soak --worktree C:/path/to/target --out C:/path/to/soak
python tools/qa/run.py --worktree C:/path/to/target --out C:/path/to/matrix --soak-result C:/path/to/soak/soak.json
```

The visible soak samples resources every ten seconds and verifies dock, calendar and music hover, music seek, Search typing and native menu dismissal, overlay hide/show, and Clock drag between samples. It also cycles through the Quick toggles, levels and shelf panels, opens and closes a stack fan, observes the painted WhatsApp badge, and opens and closes the real Qt Settings child. The shelf stores and clears a temporary file reference. The v3 workload runs on the QA app's UI thread. Run the separate live acceptance probes for radio writes, native drag and drop, and independent notification counts.

Search and overlay shortcuts use targeted `WM_HOTKEY` messages. Search typing goes to its own EDIT control. The seek fixture records the request sent to the media worker. The action log lists every attempt, including interaction misses. A passing soak completes at least 30 minutes, performs each v3 workload action successfully, exits cleanly with zero orphan windows, and stays below the leak gates. It runs at Windows 100% on the assigned Spotlight image and verifies the scale and image on exit.

The default Settings capture starts the target's Qt Settings entry point with an observer for draw bounds. The safe-mode recovery probe separately verifies that the overlay launches Settings. For a separate process, put `--settings-cmd` last and follow it with the executable and any arguments. The harness substitutes `{settings}` with the isolated profile path. Use `--settings-title` if the HWND has a different title.

```powershell
python tools/qa/run.py --worktree . --out C:/qa/settings-check --quick --surfaces settings --settings-cmd C:/qa/qt-venv/Scripts/python.exe src/qt_settings.py --settings '{settings}'
```

The physical matrix uses Windows 100%, 150%, and the display's maximum 175%. D4 adds a 2× app-rendering pass at Windows 100%. The default switch is `GLASSDESK_FORCE_SCALE=2`. `--scale-env` selects a different switch for a branch that provides one. Standalone Qt Settings also receives `QT_SCALE_FACTOR=2` for that pass. Matching 96 DPI, approximately doubled painted body height, and a reported render scale of 2 when available are required before the harness credits the supplemental captures. A 2× attempt from a branch that ignores the switch cannot satisfy D4.

Oversized Settings windows are moved and resized only for capture. The report retains the original dimensions for the D4 scale check and flags frames fitted to the display. At a captured scale, the window still uses the target toolkit's own layout and rendering.

The harness uses a temporary app profile and a nonactivating wallpaper reference window. It launches each widget in isolation for capture. Overlay geometry is read from the target process so shadow gutters are included in the screenshot margin and excluded from the content bounds. Performance uses the regular launcher without that observation hook. Wallpaper and scale restore in a cleanup block and are verified by reading both back. The default original path is the assigned Spotlight JPG. `--restore-wallpaper` can point to the previous wallpaper on another machine. Keep only one display run active at a time.

## How the gates are measured

- **Corner coverage, hard steps, fringe and halo.** Each scan projects the observed colour between the mapped wallpaper and a nearby body sample. At least 40% of measurable rows must contain intermediate coverage. The longest consecutive run of hard rows may be at most four pixels, or a quarter of the sampled radius in pixels if larger. The 80th percentile of chromatic residual and luma residual may be at most 34 RGB levels and 23 luma levels, respectively. The method samples the rendered compositor output, including the backdrop and border, so a residual can warrant visual review on scenes with strong background contrast.
- **Icon and text detail.** Under D25, compare the observed string and font size with a native Windows Rich Edit control, a system glyph at the same font size, or the source Windows Shell icon at the snapped draw size. The detector reports the 75th percentile normalized edge gradient and the 25th percentile 10–90% rise width on both sides. The sample and reference each need at least five usable scans. The detector allows 0.03 normalized gradient and 0.15 px rise width for rounding and interpolation.
- **Dock and Search icon edges.** Search opens through the actual panel and pages through the default result list. Shell draws record their snapped bounds and original premultiplied BGRA artwork. The harness independently area-filters that original, estimates local glass colour from opposite crop borders, and scores the signed source-over residual at aligned pixels with alpha between 0 and 250, exclusive. A separate check scores fully clear exterior pixels inside the snapped draw rectangle, outside the opaque artwork. Errors exceeding eight Rec. 709 luma levels fail either check and report crop coordinates. Glyphs use the flood-filled contour scan. The harness saves 400% icon crops and the compressed source references used for the assessment.
- **Overlay glass (C3).** The fixture has narrow stripes on a broad palette sweep. The harness measures the stripe band on the wallpaper and inside an inset body crop. It reports stripe gain and contrast ratio from patches with little foreground ink. Absolute gain must be at most 0.55 on both wallpapers. Median light-to-dark transmission must be 7–80% of the fixture's own change. This rejects both unblurred transparency and opaque fill. The overlay set includes Search. Compact Island uses an inset of one scaled radius horizontally and keeps at least 24 physical pixels vertically when the body permits. The QA media helper supplies a fixed artwork thumbnail so both fixtures exercise the same playback layout.
- **Settings Mica (C3b).** Both fixture captures must verify that Settings owns the foreground HWND and reports DWM system backdrop type 2, along with a shift of at least two raw RGB levels in one mean channel in a clear title-bar patch. The harness moves focus to an owned QA window and repeats the same reading for comparison. The strip avoids the caption and navigation controls. This follows D17.
- **Depth (C4).** A flat mid-grey fixture isolates the border, sheen and shadow. Scan-line quantiles measure border and sheen alpha relative to the flat body. The bottom profile must show a near-edge contact knee and ambient falloff at 24 DIP. The first content pixel with at least 16/255 alpha establishes padding. The flat fixture locks each widget so the resize grip stays out of the primary content measurement. The summary links the first-ink crop when the foreground mask is available. The draw observer records font sizes, weights, label alpha and caption case. The gate runs in Dark appearance and checks the Dark label token, with the v2 palette as a fallback for older targets. The Clock probe also checks the 300-weight tabular digits and 11 DIP, 500-weight uppercase caption from L3.
- **Radii (C5).** Under D24, fit a circle to the live rounded composition clip geometry at Windows 100% and the verified 2× render scale. The fit must agree with the contract and the renderer’s requested radius within 1 DIP. Settings uses live rounded QML control geometry across its six main pages.
- **Icon inventory (C6).** Draw hooks enumerate shell icons and glyph values in the sampled overlay, Search and Qt Settings states. Fluent glyph calls must use private-use codepoints. Inventory rows include the actual crop bounds, the fringe check and the native sharpness comparison. Shell sharpness uses the original Windows artwork composited at the observed size. For artwork that fills its draw rectangle, the clear-exterior subcheck has zero eligible pixels and the fractional edge check still applies.
- **Motion (C7).** Capture the Clock around hover, press and hotkey open/close. A region-only screen DIB samples the flat fixture after each DWM flush and timestamps samples with the DWM vertical-blank performance counter. The observer interpolates the 2% and 98% crossings between their bracketing samples. D23 uses the contract easing to infer the full duration from those crossings and applies L4-6's 103.3–196.7 ms limits. A gap exceeding twice the observed display refresh counts as confirmed stutter when the intermediate frames were captured. Missed captures are recorded separately.
- **Alignment (C8).** Move and resize the Clock with pointer input. Isolate the tinted card outline on the neutral fixture, then compare it with the projected scene records. Check the card, both shadow casters, face and content texture bounds after applying both the interaction and root compositor transforms. Require three distinct boxes and a maximum deviation of 1 physical pixel.
- **Recovery (C13).** Launch `--safe` with a temporary profile, check solid rendering and the Settings window, and compare the profile before and after. Stage and restore a reversible Explorer taskbar lease with both Ctrl+Alt+Shift+G and the restore launcher. Activate Settings' Startup & Recovery navigation, Reset appearance, and confirmation in QML, then check the saved defaults and preservation of an unrelated preference.
- **Performance.** After a 6-second settle, CPU time across the app tree is divided by elapsed wall time and the host's logical CPU count. A Windows job accounts for children that exit between samples. If the host disallows a nested job, the report identifies sampled process-tree accounting, which can miss children that start and finish between 0.5-second samples. The total working set and per-process breakdown come from the same sample of the benchmark process tree. Cold startup measures launch to the first stable frame with all nine overlays visible. The warm test leaves the same process running, closes and settles the overlays, then posts `WM_HOTKEY` directly to its Recovery window for each of ten opens. The median uses the first compositor-flushed frame in each stable sequence lasting at least 80 ms. The logs also retain the app?s handler-to-commit timings.
- **Stability.** `--soak 30` observes working set, GDI and USER objects, threads and top-level windows every 10 seconds. A leak requires a whole-run slope above 0.5 MiB/min for RAM, 0.5 objects/min for GDI or USER, or 0.25/min for threads or windows. Each half of the run must also exceed half the corresponding threshold. A full-length run, a graceful exit, zero orphaned top-level windows and passing unit tests are required for criterion 12.
- **Widget interaction.** A fresh profile shows each widget in isolation. The probe moves it by 117×66 physical pixels, restarts GlassDesk with the same profile, and compares positions. With snapping enabled, it drops the widget eight pixels from the primary screen edge and checks the final position. The observer records actionable hover targets and invokes the widget, tray and dock menu entries, verifying the window state at each step. Frames and menu traces are under `widgets/`.

Criterion 9 accepts a manual observation via `--review-file` tied to the exact tested commit. The other criteria use the measured results.

```json
{
  "commit": "<full tested commit>",
  "criteria": {
    "9": {"pass": true, "evidence": "Checked the Settings controls and focus at each required scaling."}
  }
}
```

## Light and Dark contrast matrix

Run this separately from the v2 gate and soak. Point it at the same pinned worktree and use a fresh output directory.

```powershell
python -m tools.qa.contrast_run --worktree C:/path/to/target --out C:/path/to/contrast
python -m tools.qa.contrast_report C:/path/to/contrast C:/path/to/report
```

The runner validates V16 with eight live Windows Rich Edit text and system glyph controls. Use `--native-only` to rerun just the controls. The app tests use explicit Light and Dark appearances in temporary profiles for each wallpaper and scale. `--quick` limits the run to Windows 100%. The runner verifies restoration of the original wallpaper, Windows scale, pointer and foreground window.

Draw observers record the screen bounds and foreground color of text and glyphs, including color and item opacity. A second capture hides text, icons and chart strokes while preserving glass, controls and layout. V16 finds the visible ink bounds inside each observed draw. It selects the median-luminance RGB pixel from the live 2–4 physical pixel ring, skipping pixels that changed when the ink was hidden. The theme foreground is alpha-composited over that RGB sample. Text and Fluent glyphs need 4.5:1 at the unrounded contrast ratio. [WCAG contrast ratio](https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio) · [WCAG relative luminance](https://www.w3.org/TR/WCAG22/#dfn-relative-luminance)

V10 excludes full-color app and file Shell icons. V11 retains the 3:1 stroke threshold for chart lines. The secondary ink-peak reading takes the 10th percentile of the local ratios at stroke interiors. A native Windows system glyph or Rich Edit text sample supplies a diagnostic ink-peak reading at the app draw's size in physical pixels and with its effective foreground and measured background.

`contrast.json` records HWND DPI, the observer's render scale, each draw's bounds and sample count, ratios and capture errors. Missing, clipped or indistinguishable ink is recorded as unmeasured and cannot pass the gate. The initial Search results and the visible parts of all six Settings pages are sampled. Hidden UI states and off-screen draws need separate captures.

Run `--search-only` to repeat the 16 Search cells without the other surfaces. The native EDIT placeholder uses an empty frame and a whitespace-only frame, followed by a capture after clearing the space. The score excludes one leading em to keep the moving caret out of the ink sample.

On v3, the Settings matrix also captures the default Quick setup page before opening Advanced settings.

## Live v3 batch

The sole display owner can run the remaining checks against the same worktree as the contrast matrix. Run one display probe at a time. Each command starts isolated QA profiles and saves observations and compositor frames under its output directory.

```powershell
python -m tools.qa.live_batch caption --worktree . --out "$env:TEMP/glassdesk-caption"
python -m tools.qa.live_batch levels --worktree . --out "$env:TEMP/glassdesk-levels"
python -m tools.qa.live_batch quick --worktree . --out "$env:TEMP/glassdesk-quick"
```

Inspect the caption hover captures for the actual Windows Snap Layouts flyout. The levels check restores and reads back the starting endpoint level, mute and brightness. The Quick setup check measures sustained changes in sampled compositor regions and records any region that yielded no timing. All three probes restore Windows 100% and the assigned Spotlight image on exit.

Run `python -m tools.qa.wallpaper_probe --worktree . --out <new-output-directory>` to measure actual wallpaper changes and a manual tint override. The result includes the observed palette update times, paired compositor frames and V16 draw readings.

## Calibration and S1 comparison

The glyph contour gate's synthetic antialiased RGBA control uses premultiplied source-over composition and passes on both tones. Injecting one oppositely shaded edge pixel fails on each tone. A separate synthetic control keeps an interior dark line from counting as an outside edge. On integration `365c2eb` at Windows 100% on the light fixture, the [folder icon](../../docs/qa/run-365c2eb/crops/100-light-dock-app-icon-02-400.png) fails by 21.56 luma levels at crop pixel (34, 39). The [first dock app](../../docs/qa/run-365c2eb/crops/100-light-dock-app-icon-01-400.png) passes with a 10.56-level maximum at the same 18-level threshold. The earlier folder flag identified opaque artwork, which the source-alpha detector excludes from fringe scoring.

The 100% anchors were recaptured on the same fixture. The [native Windows control](../../docs/qa/s1-compare/calibration-native-window.png) and [S1-A clock](../../docs/qa/s1-compare/100-light.png) passed the corner gate. The native frame measured 60% intermediate rows and a one-pixel hard run. On light wallpaper the S1-A clock measured 100% intermediate rows and a zero-pixel hard run. The [legacy main dock](../../docs/qa/s1-compare/calibration-main-dock.png), launched with its solid backend to exercise its binary round-rect region, had a six-pixel hard run at a 20-pixel radius and failed. Both S1 implementations retained 37.0–37.2% of the fixture's light-to-dark change, with absolute stripe gain below 0.002 across all four scale pairs. The in-repo synthetic checks cover a binary region, antialiased coverage, excessive halo/fringe, soft glyphs, opaque fill and clear transparency. The [S1 summaries](../../docs/qa/s1-compare/) retain individual dark-wallpaper and higher-scale readings.

The comparison driver takes the pinned S1-A source, the extracted S1-B branch, the S1-B interpreter with the branch's `spike/qml/requirements.txt` installed in a venv outside the repo, and an exported pre-S1 main source for calibration. A controlled scale adapter exists solely for reproducing the S1-A prototype's established 2× pass.

```powershell
python tools/qa/compare_s1.py --win32 C:/qa/s1a --qml C:/qa/s1b --qml-python C:/qa/qt-venv/Scripts/python.exe --qml-commit <full-s1b-commit> --old C:/qa/legacy-source --out C:/qa/s1-evidence
```
