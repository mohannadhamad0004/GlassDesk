# L3-9b: "Show widget ›" in the dock context menu (criterion 15)

**Model:** gpt-6.2-sol, Medium. **Time box:** 30m. **Branch:** `agent/l3-dock-show-widget`. **Start after:** BUG-6 and L3-9a merged.

## Owns
`src/v08_dock.py` (dock context menu construction only), `tests/test_dock_show_widget.py` (new)

## Do
Add a "Show widget ›" submenu to the dock context menu, listing `hidden_widget_items()` from L3-9a. Choosing one shows the widget at its saved position. Hide the submenu when no widget is hidden.

## Done when
- [ ] A test: hide a widget, build the dock menu, invoke the item, and the widget is shown with its layout preserved
- [ ] Before done: merge the latest `agent/integration`, run the full suite, commit
