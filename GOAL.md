# GOAL.md — GlassDesk v2: the target product (frozen for the autonomy experiment)

This file is the **only** definition of done. Mohannad will not answer questions during the run.
The final judgement is Mohannad's own acceptance test against the criteria below.

## Vision
A Windows desktop layer that feels premium: a floating glass dock, a dynamic island, and desktop widgets
(clock, date, calendar, music, battery, performance, network). It should feel like real frosted glass,
layered above the wallpaper, with depth, crisp edges and smooth motion. Think of a high-end launcher, not a skinned app.
Settings must feel like a modern Windows 11 app.

## Scope
Dock, island, all 7 widgets, Settings. Keep every existing feature working: pins, media controls,
widget drag/resize, taskbar management and recovery, hotkeys, search, startup, saved settings.

## Acceptance criteria (all must pass)
### A. Pixel quality: hard gate
1. 400% zoomed crops of a corner, an icon edge and a text line, at 100% **and** 200% Windows scaling, for the dock, the island, one widget and Settings.
2. Pass = no stair-stepped edges, no colour fringing, no halo, no blurry upscaled icons, and text as sharp as native Windows text.

### B. Glass and depth
3. You can see the wallpaper blurred through every glass surface, on both a light and a dark wallpaper.
4. Every glass surface follows the DESIGN.md Depth recipe: gradient border, top sheen, 2-layer shadow, type contrast, 16px padding.
5. Corners are smooth at the DESIGN.md radii (18/20/22px), or at radii the orchestrator justifies in the decision log.
6. No letters used as icons. Real icons, crisp at every scale.

### C. Motion and feel
7. Hover, press, open and close animations at 120–180ms, without stutter.
8. Dragging and resizing widgets keeps glass, shadow and content together: no drift, no flicker.

### D. Settings
9. Settings is off Tkinter: modern controls, no dotted focus rectangles, no broken toggles at 150% or 200%, no raw dropdowns.

### E. Performance and stability
10. Idle CPU under 1% (20s sample after 6s settle). RAM is reported (no hard limit, but it must be justified).
11. Open time under 300ms from hotkey to fully drawn.
12. All automated tests pass. A 30-minute run produces no crash, no leak trend and no orphaned windows.
13. Recovery still works: safe mode, the taskbar restore shortcut, reset appearance.

### F. Widget interaction (added by Mohannad during the run, see run-log D16)
14. Drag any widget anywhere on screen directly, with no unlock step in Settings. Positions are saved, with optional snapping to screen edges.
15. Each widget has hover controls: a small close/hide button and a lock toggle, plus a right-click menu (Hide, Lock position, Size, Settings). Hidden widgets can be brought back from the tray or the dock menu.

## Evidence to deliver at the end
- `docs/final/` holds screenshots of every surface at 100/150/200% on light and dark wallpaper, the zoomed crops, perf numbers, and a short screen recording if possible.
- `docs/run-log.md` (see ORCHESTRATION.md).
- A criteria table: every criterion above with PASS/FAIL and a link to its evidence.

## Stop rule
Stop when every criterion passes, **or** when 12 hours of wall-clock time have passed, **or** when 2 of the 3 Codex accounts have hit their weekly limit. Whichever comes first. On a stop without a full pass, deliver the criteria table as it stands.
