## Report — S1-codex-a

**Coexistence verdict — Yes, in one Win32 HWND.** The opt-in clock uses a Windows Composition host backdrop brush below a premultiplied GDI+ clock face. A compositor geometry clip gives the material and face the same 20 DIP silhouette. Two masked compositor shadows sit behind that card, inside the same enlarged, transparent HWND. The ordinary GlassDesk windows continue to use their existing renderer.

**Changed files:** `src/v08_native.py`, the clock branch in `src/v08_widgets.py`, and `Desktop.background` in `src/v08.py`. Local branch `agent/s1-a`, commit `a073d41ae141a9e64845e6dc60374db0421c5f38`. Worktree clean.

**What I did**

- Enabled the scene only for the window titled `GlassDesk Clock` when `GLASSDESK_SPIKE_CLOCK=1`. Its no-redirection-bitmap popup enables `DWMWA_USE_HOSTBACKDROPBRUSH`. Windows supplies the live background sample. Safe/Solid settings suppress that sample.
- Drew device-sized Segoe UI Variable Text into a premultiplied GDI+ bitmap, uploaded to a D3D11 composition drawing surface on repaint. Interaction transforms run in the compositor. Each digit occupies the maximum digit advance for its selected size. The existing clock model supplies the time and date.
- Used one rounded geometry for the card and the shadow mask. The visual tree animates the complete card around its center. The transparent gutter preserves the widget's saved content bounds.
- Compared an owned blue/amber striped window inside and outside the glass. Mean adjacent-pixel RGB difference fell from 55.63 to 0.09. Mean interior RGB was (68,78,100) over blue and (103,96,87) over amber. This early material probe preceded the final border, sheen, typography and shadow updates.
- Checked creation, texture resizing and cleanup twice with a hidden clock and a legacy dock. All 11 v0.8 runtime / v1.1 regression tests passed. All 27 off-screen text combinations fit their padded bounds at 100/150/200% raster scale.

**Screenshots**

| Configuration | Light fixture | Dark fixture |
|---|---|---|
| Windows 100%, 96 DPI | [Light](S1-A-composition-100-light.png) | [Dark](S1-A-composition-100-dark.png) |
| Windows 150%, 144 DPI | [Light](S1-A-composition-150-light.png) | [Dark](S1-A-composition-150-dark.png) |
| Windows 175%, 168 DPI | [Light](S1-A-composition-175-light.png) | [Dark](S1-A-composition-175-dark.png) |
| Windows 100%, 2× app raster | [Light](S1-A-composition-app2x-win100-light.png) | [Dark](S1-A-composition-app2x-win100-dark.png) |

| 400% nearest-neighbor detail | Outer corner | Icon edge | Text line |
|---|---|---|---|
| Windows 100%, 96 DPI | [Corner](S1-A-composition-100-light-corner-400.png) | [Calendar icon](S1-A-composition-100-light-icon-edge-400.png) | [Clock digits](S1-A-composition-100-light-text-line-400.png) |
| Windows 175%, 168 DPI | [Corner](S1-A-composition-175-light-corner-400.png) | [Calendar icon](S1-A-composition-175-light-icon-edge-400.png) | [Clock digits](S1-A-composition-175-light-text-line-400.png) |
| Windows 100%, 2× app raster | [Corner](S1-A-composition-app2x-win100-light-corner-400.png) | [Calendar icon](S1-A-composition-app2x-win100-light-icon-edge-400.png) | [Clock digits](S1-A-composition-app2x-win100-light-text-line-400.png) |

[Shared fixture procedure](fixtures/README.md) · [Light fixture](fixtures/wallpaper-light.png) · [Dark fixture](fixtures/wallpaper-dark.png)

Windows supported 100%, 125%, 150% and 175% on this display. I captured both wallpapers at physical 100%, 150% and 175%. For the approved 200% substitute, I rendered the clock and all of its layers at 2 device pixels per DIP with Windows at 100%. The clock HWND reported 96 DPI during that pass. Physical 192 DPI startup and monitor transitions remain untested.

Each fixture was selected in Windows, and an owned, nonactivating window reproduced its pixels at 1:1 behind the clock to keep other apps out of the crop. Four exterior samples in each capture matched the fixture exactly. A text-free interior patch changed by 45.02, 45.16, 45.26 and 45.62 mean absolute RGB levels between light and dark at physical 100%, 150%, 175%, and 2× app raster, respectively. All owned processes exited. I restored and verified Windows 100% and the original Spotlight wallpaper path before releasing the display.

**Perf before → after.** Idle CPU **0.0774% → 0.0581%**, working set **62.64 → 97.60 MiB**, first paint **697 → 1,002 ms**.

| Clock-only run | Idle CPU (% of 16 logical processors) | Mean app working set (MiB) | First visible paint (ms) |
|---|---:|---:|---:|
| Current GDI/GDI+ clock | 0.0774 | 62.64 | 697 |
| Composition/GDI+ spike | 0.0581 | 97.60 | 1,002 |

The harness launched the v1.1 Python desktop with an in-memory profile. Dock, island, Settings, recovery handle, other widgets, global Win-key hook and media integration were disabled. The clock retained its normal update loop. It ran for six seconds before 21 readings roughly a second apart. CPU is process kernel plus user time divided by wall time and logical CPU count. RAM is average working set, including shared pages. The baseline had a single app process and no competing GlassDesk window. Startup is process creation through a visible clock HWND's first completed paint and DWM flush. Both runs used 100% Windows scaling, no second GlassDesk process and no wallpaper carrier. Sampling windows were 20.18 s and 20.17 s. For the spike, a separate asynchronous composition-commit check completed and flushed at 1,050 ms. These are individual launches. The 34.96 MiB increase and 305 ms additional first-paint time are more informative here than the small idle CPU difference.

**Acceptance criteria**

| Depth recipe | Result | Evidence |
|---|---|---|
| Effective tint 55–65% | Pass | The compositor receives (158,20,26,36) in ARGB order, 61.96% tint, directly over its host backdrop. |
| 1 DIP gradient border | Pass | The white stroke spans alpha 46/255 (18%) at the top to 10/255 (4%) at the bottom. |
| Faint top sheen | Pass | White at 6% fades to zero over the top 40% of the card. |
| Contact and ambient shadow | Pass | Masked black shadows use 1 DIP down, 2 DIP blur at 20%, and 8 DIP down, 32 DIP blur at 35%. |
| Type contrast | Pass | 40 DIP digits, weight 300, primary alpha 95%. Date caption is uppercase, 11 DIP, weight 500, secondary alpha 62%. The calendar glyph uses the 60% label tone. No separate body label. |
| Padding | Pass | Left inset is 16 DIP. The vertically centered text group observes the top/bottom inset. Long dates ellipsize and long time strings shrink to fit. |
| Fluent icons | Pass | Calendar U+E787 in Segoe Fluent Icons with MDL2 fallback. Both font families were present on this host. |
| Hover and press | Pass (endpoint and animation setup checked) | The whole scene lifts 2 DIP and scales to 0.98 about the card center. Both use 120 ms ease-out (0.2,0,0,1) at normal speed. Zero-speed motion sets the endpoint directly. |

- [x] Live blur, clipped 20 DIP corners and both shadow layers coexist in one HWND.
- [x] Six physical-DPI captures, two approved 2× app-raster captures, and nine 400% detail crops.
- [ ] Physical Windows 200% evidence. The approved substitute above covers the app raster. The primary display tops out at 175%.
- [x] Comparable clock-only before/after measurements, scope gate, local commit, cleanup and restoration.

**Reproduce on this host.** From this worktree in PowerShell, run:

```powershell
$env:PYTHONPATH = Join-Path $env:TEMP 'glassdesk-s1a-6/libs'
$env:GLASSDESK_SPIKE_CLOCK = '1'
python -B src/v11.py
```

Unset the flag for the original renderer. The regular on-demand profile still controls clock visibility. This spike was tested with CPython 3.14.7, Tk 9.0.4, and Windows build 26300. The local dependency directory is temporary. To recreate it using the tested packages, use pip's `--target` option. Installed versions follow.

| Packages | Version |
|---|---|
| winrt-runtime | 4.2.1 |
| winrt-Windows.System.Interop, winrt-Windows.UI.Composition.Interop | 4.0.0 |
| winrt-Windows.Foundation, .Foundation.Collections, .Storage.Streams, .System, .UI.Composition, .UI.Composition.Desktop (each with the winrt-Windows prefix) | 4!10.0.28000.2957 |
| winrt-Windows.Foundation.Numerics, .Graphics.DirectX, .UI (same prefix) | 4!10.0.28000.2957.1 |
| typing_extensions | 4.16.0 |

**Requests for other agents:** Compare the matching wallpaper and DPI captures with S1-B, including working set and open time.

**Risks / things I'm unsure about:** This uses native live host-backdrop sampling and an explicit tint. It does not request the stock Desktop Acrylic material/noise preset. Windows transparency and accessibility policy can suppress sampling. Graphics-device loss/recreation and deployment of the optional bindings need production work. GPU allocations and compositor-wide memory are outside the process working-set measurement.

