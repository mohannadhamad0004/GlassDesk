# L3-9a: Widget hover controls, context menu and tray restore (criterion 15, lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 1h. **Branch:** `agent/l3-widget-controls`. (Split per the 1-hour rule: the dock menu item is **L3-9b**, after BUG-6 frees `v08_dock.py`.)

## Owns
`src/v08_widgets.py` (hover controls and the context menu), `src/desktop_tray.py` (tray menu: add "Hidden widgets ›" items), `src/desktop_settings.py` (`open_settings` page forwarding only; added 01:00), `tests/test_widget_controls.py` (new)

## Do
1. On hover (120ms fade, token easing): a small close/hide button (Fluent "ChromeClose", 16 DIP) and a lock toggle (Fluent lock/unlock), at the top-right inside the 16 DIP padding, each with hover lift and press scale. Hidden again when the pointer leaves. On a locked widget, hover still shows the lock toggle, so it can be unlocked.
2. Right-click menu (styled like the existing menus): Hide, Lock position (a check), Size › (the existing sizes), Settings (opens the Qt Settings on the Widget gallery page through the SET-3 launch path).
3. Hide sets `widget_layout[name]["show"] = False` and saves it. The tray menu lists the hidden widgets under "Hidden widgets". Expose `hidden_widget_items()` for L3-9b to reuse in the dock menu. Choosing one shows it at its saved position.
4. Keyboard: Esc closes the menu, and the controls are reachable with the existing focus handling where it exists.

## Done when
- [ ] Unit tests: the hover state machine, menu items and actions, hide/restore round-trip through the tray menu builder, and `hidden_widget_items()`, no letter glyphs
- [ ] Off-screen PNGs of a widget with hover controls (unlocked and locked) at scale 1.0/1.5/2.0 in `docs/evidence/L3-9/`
- [ ] `python -m unittest discover -s tests` passes. QA must check live hover, menu, hide and restore (criterion 15 row in L4-2)



