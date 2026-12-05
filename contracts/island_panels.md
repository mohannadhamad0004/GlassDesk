# Contract: island panel host (v3 A2). Orchestrator-owned, builders implement and may not change it

The island today has two hard-coded states (compact/expanded, `src/v08_island.py`). A2 turns it into a **host** that shows one **panel** at a time and morphs between panel sizes. I1 (levels), I3 (toggles), I4 (shelf) are panels in their own files. I2 (pill/notch) is a host **style**.

## `src/island_host.py` (A2 creates it)
```python
class Panel:                      # base class; feature panels subclass it in src/island_panels/*.py
    id: str                       # "media" (current compact+expanded content), "levels", "toggles", "shelf"
    priority: int                 # transient panels (levels) > user panels (toggles/shelf) > media
    transient: bool = False       # auto-hides after hide_after_ms of inactivity
    hide_after_ms: int = 1500
    def size(self, scale: float) -> tuple[int, int]      # desired size in DIP (w, h)
    def paint(self, host, canvas) -> None                 # draw content only (glass comes from the host)
    def event(self, host, event: str, x: float, y: float) -> bool   # True if handled
    def on_show(self, host) -> None ; def on_hide(self, host) -> None
    def accepts_drop(self) -> bool = False               # I4 shelf only
    def drop(self, host, paths: list[str]) -> None       # called on the Tk thread
    def drag_out(self, host, x, y) -> list[str] | None   # paths to start an OLE drag with

class IslandHost:
    def register(self, panel: Panel) -> None
    def show(self, panel_id: str, *, transient_reset: bool = True) -> None   # morph to it (120–180 ms, token easing)
    def hide(self, panel_id: str) -> None             # return to the highest-priority remaining, else "media"
    def poke(self, panel_id: str) -> None             # reset a transient panel's hide timer (I1 on repeated keys)
    def current(self) -> str
    def set_style(self, style: str) -> None           # "pill" | "notch" (I2 implements the notch geometry)
    def style(self) -> str
    def request_redraw(self) -> None
```
- The host owns the surface, the glass, placement (via `desktop_island.place_island`), the morph animation, the transient timers and the OLE drop target (`RegisterDragDrop` on the island HWND, forwarded to the current panel if `accepts_drop()`, else auto-`show("shelf")` when a shelf panel is registered and the drag enters).
- `media` = today's compact/expanded island, moved behind `Panel` with **no visual change** (the v2 regression gate must still pass).
- The setting `island_style` ("pill" default | "notch") lives in the v09 settings schema (A2 adds the key with default "pill"). The notch geometry and painting belong to I2.
- Threading: `show`, `hide` and `poke` may be called from any thread. They marshal onto the Tk thread via the BUG-1 UI queue.
- Panels must not import each other. Panels talk to the system only through their own modules (`src/system_controls.py`, `src/shelf_store.py`).

## Panel discovery (added 14:12, implemented once by I1b)
- At startup the host imports every module in the `src/island_panels/` package (`pkgutil.iter_modules`) and calls its module-level `create(host) -> Panel | None` (None = not available on this machine). It then registers the returned panel. A failing module is logged and skipped. It never crashes the island.
- On `Island.close()` the host calls each panel's optional `close()` (unsubscribe from system events, stop timers).
- **Feature panels never edit `src/v08_island.py` or `src/island_host.py` to register themselves.** They only add a module with `create(host)`.

## Files
A2 owns `src/island_host.py`, `src/v08_island.py` (refactor to host + media panel), `src/desktop_island.py`, `src/v09_settings.py` (only the `island_style` key), `tests/test_island_host.py`.

