# T1 backlog (input for writing T1 tasks after S1)

These requirements are fixed. Every T1 task file is written from this list.

## Applies to every T1 UI task
- **Acceptance criteria include the full "Depth recipe" checklist from DESIGN.md**, copied into the task. It is proven with screenshots at 100/150/200% on light and dark wallpaper.
- Perf before → after (idle CPU %, RAM MiB, open ms), measured the S1 way.
- No commits, pushes or PRs. Libraries may be installed (list them with versions).

## Work items
1. **Corners/blur path:** whichever S1 approach won (or fallback (a): system corners and update the DESIGN.md radius tokens).
2. **Settings off Tkinter:** fixes the broken toggles at 150%, the dotted focus rectangles and the raw dropdowns. **Target stack decided after S1** (PySide6/QML if S1-B wins, otherwise native Win32/GDI+ in the same stack as the overlays). Keep the settings schema and live apply (`Desktop.change`).
3. **Tokens:** one token module from DESIGN.md. Replace the hardcoded values in dock, island and widgets (Codex B audit: 425 rows).
4. **Icons:** stop upscaling the 48px `SHIL_EXTRALARGE` image. Request `SHIL_JUMBO` (256px) or the size ≥ the destination pixels, and cache by size/DPI (`src/v08_shell.py:53`, `src/v08_dock.py:259`, `src/v09_search.py:246`). Replace text glyphs (⌃ ⌄ × and the calendar arrows) with Segoe Fluent Icons.
5. **Switch/slider bitmaps:** only if Settings stays on Tk for any interim. Otherwise this is replaced by item 2.

## Request: tint default (shared files, owned by Claude, applied only with Mohannad's OK)
Today, fresh profiles get `opacity` 100 from `config.DEFAULT`, and `src/v08.py:217` computes `intensity × opacity / 170` (45% effective, 24% on the dock). Change:
- `src/v08.py:217`: effective tint = `opacity / 100` directly. Drop the `/170` transfer. Keep `intensity` only as a tint-color strength, or remove it.
- Defaults: `opacity` 62 for widgets, 55 for dock and island (per-surface). Replace the dock's extra `dock_transparency` math with the per-surface default.
- `src/config.py:6` `DEFAULT['opacity']` 100 → 62. `src/config.py:24` clamp 80–100 → 55–65 for new profiles.
- Migration: a profile that still has the old default (opacity 100 and intensity 76) moves to the new defaults once. Any other explicit value is kept, clamped to 10–100.
