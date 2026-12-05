# DOCK-V2: crisp 2x2 stack icon at full dock-icon size

**Source:** Mohannad's acceptance note 2 (23:42). **Time box:** 1h. **Branch:** `agent/v3-dock-v2`. **Start after:** QA-F2b is merged. Runs in parallel with DOCK-V1 (different files).
Read `tasks/v3/README.md` first. There are no mockup files or videos (**don't search for them**). Go by this note and the **Depth recipe** + **Pixel gate** in `DESIGN.md` (no blurry upscaled icons, no fringing at 400%).

## Problem
`src/dock_stacks.py::paint_stack` draws a grey `control_fill_hover` plate and four tiny cells (`cell = size * .35`), and the cell icons look blurred. Mohannad wants: "a crisp 2x2 grid of its app icons at full dock-icon size (like a macOS folder icon), not a tiny blurred thumbnail on a grey tile."

## Owns
`src/dock_stacks.py`, `tests/test_dock_stacks_icon.py` (new). Do **not** edit `src/v08_dock.py` (DOCK-V1 owns it). If you need the dock's icon fetch to return a larger source size, use the existing `dock.request_icon(target, pixels)` with the exact device-pixel size; report any v08_dock change you would need instead of making it. Evidence: `docs/evidence/DOCK-V2/**`.

## Do
1. No grey tile and no plate behind the stack or behind its member icons (also remove the plate in the `_paint_icon` fallback; draw the glyph alone). Per the amended `contracts/theme.md` (V18/V19), dock items sit on the glass, with no per-item plates. Optional: a very subtle rounded-square outline from the theme `border`/`sheen` tokens to group the four icons (folder look). No fill.
2. The 2x2 grid fills the **full dock icon box** (`ICON * scale`): gap = about 8% of the size, `cell = (size - gap) / 2` (about 46% of the size, up from 35%). Members fill the cells in order; empty cells stay empty; an empty stack shows a folder glyph at full size.
3. **Crisp:** request each member icon at exactly `canvas.px(cell)` device pixels (integer), draw at integer-aligned device pixels, and make sure the source is a large shell icon downscaled with high quality (not a 16/32 px icon upscaled). Verify at 100% and 150% scaling.
4. The hover/press lift and the fan-out (C9, 150 ms) stay unchanged. Don't touch the fan tiles.

## Done when
- [ ] `tests/test_dock_stacks_icon.py`: for 4 members a recording canvas gets 4 icon calls, each cell >= 0.44 x the icon box, integer device-pixel positions, and **no plate call**. For 1 member: 1 icon call. For an empty stack: one full-size glyph and no plate
- [ ] Evidence in `docs/evidence/DOCK-V2/`: 400% pixel-gate crops of the stack at 100%, 150% and 200%, light + dark, next to a normal pinned icon (edge sharpness visibly the same)
- [ ] Merge `agent/integration`, the full suite passes, `tasks/v3/README.md` §6 scope check. Local commits only
