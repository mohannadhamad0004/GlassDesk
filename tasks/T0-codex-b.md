# T0 — Codex B: UI structure & styling audit (read-only)

**Goal:** map the UI so it can be moved onto DESIGN.md tokens. **Change no code.**

## Steps
1. List every UI surface (dock, island, each widget, settings pages), with file paths and the class or function that draws it.
2. Extract every hardcoded visual value: colors, radii, paddings, font sizes and families, animation durations. Put them in a table: `value | where used (file:line) | proposed DESIGN.md token`.
3. Find duplicated drawing code, e.g. rounded-rect logic copied in several places, and propose one shared component for each.
4. List the icon assets: format (PNG/ICO/SVG/font glyphs) and resolution. Flag any raster icon below 2× its display size; these look blurry on high-DPI screens.
5. Note how settings are stored and applied (file, schema, live reload?), and whether changes apply without a restart.
6. Take baseline screenshots of the dock, island, all widgets and every settings page at 100% and 150% scaling. Save them to `docs/screens/T0/`.

## Output
Write `docs/reports/T0-codex-b.md` in the AGENTS.md report format, with the surface map, the hardcoded-value table, the component proposals and the icon audit.

## Acceptance criteria
- [ ] Every surface mapped to code
- [ ] Hardcoded-value table complete, with file:line for each value
- [ ] Icon audit with blurry assets flagged
- [ ] Baseline screenshots saved
- [ ] No source files modified
