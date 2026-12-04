# GOAL.md: GlassDesk v3 (frozen for this session)

The **only** definition of done for this session. Mohannad will not answer questions during the run.
Final judgement: Mohannad's own acceptance test against the criteria below.
Visual references: the mockups in `docs/reference/v3/` (if present) and the feature descriptions below. Match their look.
Previous goal: `docs/archive/GOAL-v2.md`. Its passing criteria must **stay passing** (regression gate).
Lessons from the last run: `docs/lessons.md`. Read it before planning.

GlassDesk is free, local and private: no accounts, no telemetry, no paid services.
Competitor apps are ideas only: no copied code, icons, artwork or names.

## Mandatory scope (non-negotiable)
| ID | Feature |
|---|---|
| FIX-1 | **Light/Dark text:** text, icons and charts on every surface follow the colour mode (dark on light glass, light on dark glass) |
| FIX-2 | **Settings title bar:** minimize/maximize/close fully visible, correct glyphs, correct spacing at every scale, snap layouts on maximize |
| Q1 | **Quick setup page** (first Settings page): 5 large clickable preview cards (Clear glass, Frosted, Minimal, Vibrant, Match wallpaper), 3 simple sliders (Transparency, Roundness, Size), and a small "Advanced settings" link at the bottom that opens all the existing pages |
| W1 | **Match wallpaper (auto-blend):** reads the current Windows wallpaper, derives the tint, accent and colour mode, and updates when the wallpaper changes (including slideshows). Manual settings override it |
| I1 | **Volume and brightness popups:** the island morphs into a wide pill with a speaker icon and a smooth level bar when a volume key is pressed, and a sun icon + bar for brightness keys |
| I2 | **Island styles:** a floating glass pill detached from the edge (the current one), or a notch attached to the top edge with rounded bottom corners. One setting |
| I3 | **Quick toggles panel:** the island expands into a control panel with round glass toggles (Wi-Fi, Bluetooth, Do Not Disturb, Dark mode, Night light) plus volume and brightness sliders |
| I4 | **File shelf:** drop files onto the island and drag them out to any app later. Shows small glass tiles with file names |
| D1 | **Dock stacks:** a dock folder that fans upward in an arc when clicked (like macOS Dock "Stacks"). Create one by dragging a pin onto another or from the pin manager |
| D2 | **Notification badges:** small red count badges on dock icons where Windows exposes them, plus the soft accent dot under running apps |

Out of scope for this session (backlog only): clipboard history, calendar events, themes, extra widgets, spring physics, multi-monitor, crispness rework (old criteria 2 and 6).

## Acceptance criteria (all must pass)
1. **FIX-1:** text/icon contrast ≥ 4.5:1 on every surface, in Light and Dark mode, on light and dark wallpapers, at 100/150/175/2×.
2. **FIX-2:** caption buttons fully visible with correct glyphs at every scale. Maximize/restore/close work, and snap layouts appear on maximize hover.
3. **Q1:** clicking each card applies its look to every surface within 300 ms. The 3 sliders work live. "Advanced settings" reaches every existing page. Every setting has a one-line description.
4. **W1:** with Match wallpaper on, changing the wallpaper updates tint/accent/mode within 2 s, contrast criterion 1 still holds, and any manual change turns Match wallpaper off for that setting.
5. **I1:** volume keys and brightness keys (where the hardware has them) show the popup within 150 ms. The bar tracks the real system level. It hides after 1.5 s of inactivity, and the Windows flyout behaviour is documented.
6. **I2:** switching pill ↔ notch works live. The notch is attached to the top edge with anti-aliased rounded bottom corners, at every scale.
7. **I3:** each toggle reflects and changes the real system state (or opens the matching Windows setting when Windows doesn't allow a direct toggle, labelled as such). The sliders change the real volume and brightness.
8. **I4:** drag-in and drag-out work with Explorer, a browser upload field and an Office app. Files are referenced, not copied. The shelf survives a restart and can be cleared.
9. **D1:** create, rename, reorder and delete stacks. The fan-out arc opens and closes in 120–180 ms, and launching from a stack works.
10. **D2:** badges show real counts where Windows exposes them (document which apps work). The running-app dot is correct.
11. **Regression:** every criterion that passed in GOAL-v2 still passes (QA reruns the v2 gate). All tests pass, and the 30-minute soak passes on the final head.
12. **Performance:** idle CPU < 1%, RAM within +30 MiB of v2 (151 MiB), hotkey open < 300 ms.

## Stop rule and budget
Stop when all criteria pass, **or** when the Codex accounts assigned to this session reach 90% of their weekly limit, **or** when Claude reaches 60% of its weekly limit, **or** at the deadline in `docs/run-log.md`.
Never use the Codex accounts reserved for other work (see ORCHESTRATION.md "Session v3"). At a stop, deliver the criteria table.
