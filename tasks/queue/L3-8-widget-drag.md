# L3-8: Drag any widget anywhere directly (criterion 14, lane L3)

**Model:** gpt-6.2-sol, Medium. **Time box:** 2h. **Branch:** `agent/l3-widget-drag`. **Start after:** L3-7 merged and L1-3 merged (L1-3 owns glass+content moving together).

## Owns
`src/v08_widgets.py` (event/drag/resize/layout persistence only), `src/v08_settings.py` (the `widgets_locked` default and the per-widget `locked` key in `widget_layout`), `tests/test_widget_drag.py` (new)

## Do
1. Dragging works by default: press on a widget's body (not on a control) and move → the widget follows the pointer on any monitor. There's no global "unlock widgets" step: a fresh profile has `widgets_locked: False`, and a profile with the old `True` default migrates to `False` once.
2. Per-widget lock: `widget_layout[name]["locked"]`. A locked widget doesn't move or resize. That's the only lock.
3. Positions save on drop (atomic, the existing save path), and are restored on start, clamped to a visible monitor if a monitor disappeared.
4. Optional snapping to screen/work-area edges and to other widgets within 12 DIP. On by default, with a Settings key `widget_snap` (bool) and Alt held to bypass. Show a subtle accent guide line while snapping.
5. A click without movement (< 4 DIP) still activates the widget's controls, so a drag never steals clicks.

## Done when
- [ ] Unit tests: drag threshold, the save and restore round-trip, the multi-monitor clamp, snapping maths (edges, other widgets, Alt bypass), lock prevents moving, the old-default migration
- [ ] An off-screen evidence PNG of the snap guide in `docs/evidence/L3-8/`
- [ ] `python -m unittest discover -s tests` passes. QA must check live drag on the display (criterion 14 row in L4-2)
