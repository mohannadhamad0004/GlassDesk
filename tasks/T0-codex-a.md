# T0 — Codex A: Rendering & platform audit (read-only)

**Goal:** find out exactly why GlassDesk looks blurry, has jagged corners, and renders glass as opaque. **Change no code.**

## Steps
1. Confirm the rendering split: dock, island and widgets are native Win32 windows painted with GDI+ (`v08_native.py`), and Settings is Tk/ttk (`v08.py`). List any surface that does not follow this split.
2. **DPI:** is the process DPI aware? Check the manifest, `SetProcessDpiAwareness` / `SetProcessDpiAwarenessContext`, and toolkit scaling settings. Report which mode: unaware, system or Per-Monitor-V2.
3. **Transparency:** how are windows made see-through? Per-pixel alpha (`WS_EX_LAYERED` + `UpdateLayeredWindow`, or DWM composition) or color-key (`-transparentcolor`, `TransparencyKey`, `LWA_COLORKEY`)? Color-key causes the jagged edges.
4. **Blur:** where does acrylic/blur come from (`SetWindowCompositionAttribute`, `DwmSetWindowAttribute` with `DWMWA_SYSTEMBACKDROP_TYPE`, or none)? Why is it opaque at runtime? Check the default of the "tint opacity" setting.
5. **Corners:** `clip()` in `v08_native.py` uses `CreateRoundRectRgn` + `SetWindowRgn`. Window regions are 1-bit, so they cannot be anti-aliased, which makes the edges jagged. Propose a per-pixel alpha path (`UpdateLayeredWindow` with a premultiplied 32-bit DIB, or DWM corners) and its cost to the acrylic backdrop. Also check `config.py` line 24, which clamps opacity to 80–100.
6. **Perf baseline:** idle CPU %, RAM, and update intervals of the stats and clock loops.
7. **Verdict:** can the current toolkit meet the DESIGN.md quality bar (crisp at 200%, AA corners, real blur)? Answer yes or no with reasons. If no, compare the 2 best migration targets (e.g. PySide6 to keep Python, Tauri 2 + WebView2, WinUI 3) on effort, visual ceiling and RAM.

## Output
Write `docs/reports/T0-codex-a.md` in the AGENTS.md report format, plus an evidence table: `issue | file:line | cause | fix option`.

## Acceptance criteria
- [ ] Toolkit and DPI mode identified, with file:line evidence
- [ ] Transparency method identified, with file:line evidence
- [ ] Root cause of each symptom (blurry, jagged, opaque) explained
- [ ] Verdict and migration comparison included
- [ ] No source files modified
