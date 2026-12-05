# Contract: dock item model (v3 A3). Orchestrator-owned, builders implement and may not change it

Today dock items are tuples `(name, (action, target), glyph)` built in `src/desktop_dock.py::dock_items()` and painted in `src/v08_dock.py`. A3 replaces them with a typed model that D1 (stacks) and D2 (badges) extend from **their own files**, without editing the dock painter again.

## `src/dock_items.py` (A3 creates it)
```python
@dataclass
class DockItem:
    id: str                    # stable: "builtin:browser", "pin:<path-key>", "stack:<uuid>", "control:search", "control:settings", "page:next"
    kind: str                  # "builtin" | "pin" | "stack" | "control" | "page"
    label: str
    action: tuple              # the existing (action, target) tuple, so activate() keeps working
    glyph: str | None = None   # Fluent glyph for controls/builtins
    icon_path: str | None = None   # for shell icons (pins)
    badge: int | None = None   # D2: unread count (None = no badge; 0 = hide)
    running: bool = False      # D2: the accent dot
    children: list["DockItem"] = field(default_factory=list)   # D1: stack members

def build_items(desktop) -> list[DockItem]        # replaces DockMixin.dock_items(); same order/paging/controls as today
def register_decorator(fn) -> None                # fn(items: list[DockItem], desktop) -> None; mutates badge/running. D2 registers here
def register_kind(kind: str, *, paint=None, activate=None, context=None) -> None
    # D1 registers "stack": paint(canvas, item, bounds, state), activate(dock, item, anchor_rect) opens the fan-out,
    # context(dock, item) -> extra menu entries (rename, delete)
def items_changed() -> None                       # ask the dock to rebuild + repaint (any thread → UI queue)
def register_drop_hook(fn) -> None
    # fn(dock, source: DockItem, target: DockItem | None, zone: "before"|"after"|"onto") -> bool
    # Called when a dragged dock item is released. zone="onto" = released over the middle 50% of another item
    # (D1 uses this to create a stack from pin-on-pin). Return True = handled (skip the default reorder).
```
- `v08_dock.py` paints `DockItem`s: icon/glyph, the running dot from `item.running` (replacing today's ad-hoc detection), and a red badge from `item.badge` (size and position from tokens; A3 draws it so D2 only supplies numbers). A kind with a registered `paint` is drawn by that function.
- Persistence for stacks: the settings key `dock_stacks: list[{id, name, members: [path], position}]` in the v09 schema (A3 adds the key, default `[]`). The model reads it, and D1 writes it through the settings store.
- **No visual change** for existing items (the v2 regression gate must still pass).

## Extension loading (added by the orchestrator, implemented once by D2)
- `dock_items.load_extensions()`: imports each module in `EXTENSIONS = ("dock_stacks", "dock_badges")` and calls its `register()`. It's called once from the dock startup path (`desktop_dock`). `register()` must be **idempotent** (D1's existing call from `settings_qt/__init__.py` stays harmless). A missing or failing module is logged and skipped.
- New dock features add their module name to `EXTENSIONS` (an orchestrator-approved one-line change). They never edit the painter.

## Files
A3 owns `src/dock_items.py`, `src/desktop_dock.py`, `src/v08_dock.py`, `src/v09_settings.py` (only the `dock_stacks` key), `tests/test_dock_items.py`.
