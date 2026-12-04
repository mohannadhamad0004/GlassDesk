# MENU-1: Glass context menus (tray, dock, widgets)

**Lane:** L1 (after L1-3). **Model:** gpt-6.2-sol, Medium (switch to Astra only if Sol fails once, per policy). **Time box:** 2h. **Branch:** `agent/menu-glass`. Lower priority than every criterion task. Do it only once the criteria work is queued or done.

## Goal
The tray menu (`src/desktop_tray.py`), the dock context menus (`src/v08_dock.py` ~529/544, including the volume submenu) and the L3-9 widget menu are `tk.Menu`, which look old-style. Replace them with one glass popup menu component on the shared Surface: role `menu`, radius `control`, the depth recipe, token type, Fluent icons, check marks and submenus, hover highlight, and keyboard navigation (arrows, Enter, Esc). It closes on an outside click or focus loss.

## Owns
`src/v08_native.py` (a new `PopupMenu` built on `Surface`), `src/desktop_tray.py` (tray menu builder only), `src/v08_dock.py` (menu construction only), `src/v08_widgets.py` (menu construction only, after L3-9), `tests/test_popup_menu.py` (new)

## Done when
- [ ] Every menu above uses `PopupMenu`, and a grep shows no `tk.Menu` in the active v1.1 modules
- [ ] Unit tests: item model, checks, submenu open/close, keyboard nav, outside-click close
- [ ] Off-screen PNGs at 1.0/1.5/2.0 (tray menu, dock menu with a submenu) in `docs/evidence/MENU-1/`
- [ ] `python -m unittest discover -s tests` passes


