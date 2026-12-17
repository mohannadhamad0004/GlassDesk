"""Panel selection, glass surface, animation and native file drops for the island."""

import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from importlib import import_module
import logging
from math import ceil
from pkgutil import iter_modules
from queue import Empty
from threading import get_ident
from time import monotonic
from uuid import UUID

import island_panels
from island_style import apply_style
import v08_native as native
from v08_dock import ease
from v08_shell import query_drop, ui_actions


MORPH_MS = 150
# A 16 ms Tk timer on Windows can miss the first 15.6 ms timer tick.
MORPH_FRAME_MS = 15


@dataclass(frozen=True)
class _Morph:
    began: float
    duration: float
    start: tuple[float, float]
    target: tuple[int, int]

    def size_at(self, now, pixel):
        if not self.duration:
            return self.target
        amount = ease((now - self.began) / self.duration)
        size = tuple(a + (b - a) * amount for a, b in zip(self.start, self.target))
        # Avoid another texture resize in the last two physical pixels of the ease.
        if amount >= .98 and all(abs(dimension - end) <= 2 * pixel for dimension, end in zip(size, self.target)):
            return self.target
        return size


class Panel:
    id: str
    priority: int
    transient: bool = False
    hide_after_ms: int = 1500

    def size(self, scale: float) -> tuple[int, int]:
        raise NotImplementedError

    def paint(self, host, canvas) -> None:
        pass

    def event(self, host, event: str, x: float, y: float) -> bool:
        return False

    def on_show(self, host) -> None:
        pass

    def on_hide(self, host) -> None:
        pass

    def accepts_drop(self) -> bool:
        return False

    def drop(self, host, paths: list[str]) -> None:
        pass

    def drag_out(self, host, x, y) -> list[str] | None:
        return None


class IslandHost:
    def __init__(self, desktop):
        self.desktop, self.root = desktop, desktop.root
        self._ui_thread = get_ident()
        self._actions = ui_actions(self.root)
        self.input_pending = None
        self._panels: dict[str, Panel] = {}
        self._shown: dict[str, None] = {}
        self._current = "media"
        self._hide_timers = {}
        self._morph_timer = None
        self._morph = None
        self._size = None
        self._closed = False
        self.fullscreen = False
        self._configured_style = desktop.cfg.get("island_style", "pill")
        self._style = self._configured_style
        self.surface = native.Surface("GlassDesk Island", self.paint, self.event, role="island")
        self.surface.ui_actions = self._actions
        self._edge_target = None
        self._edge_bounds = None
        self._indicator = self._indicator_drop = None
        self._indicator_count = 0
        self._drop_target = None
        hwnd = getattr(self.surface, "hwnd", None)
        if hwnd:
            try:
                self._drop_target = _DropTarget(self, hwnd)
            except OSError:
                logging.getLogger(__name__).exception("Could not register the island file drop target")

    def register(self, panel: Panel) -> None:
        if panel.id in self._panels:
            raise ValueError(f"Island panel {panel.id!r} is already registered")
        self._panels[panel.id] = panel
        if panel.id == self.current():
            if self._size is None:
                self._size = self._panel_size(panel)
            panel.on_show(self)

    def discover_panels(self) -> None:
        for module in iter_modules(island_panels.__path__, island_panels.__name__ + "."):
            try:
                panel = import_module(module.name).create(self)
                if panel is not None:
                    self.register(panel)
            except Exception:
                logging.getLogger(__name__).exception("Could not load island panel %s", module.name)

    def _enqueue(self, callback, *args):
        self._actions.put((callback, args))

    def show(self, panel_id: str, *, transient_reset: bool = True) -> None:
        if get_ident() != self._ui_thread:
            self._enqueue(self._show, panel_id, transient_reset)
        else:
            self._show(panel_id, transient_reset)

    def _show(self, panel_id, transient_reset):
        if self._closed or panel_id not in self._panels or not self.desktop.cfg.get("island_" + panel_id, True):
            return
        self._shown.pop(panel_id, None)
        self._shown[panel_id] = None
        if transient_reset or panel_id not in self._hide_timers:
            self.poke(panel_id)
        self._select()

    def hide(self, panel_id: str) -> None:
        if get_ident() != self._ui_thread:
            self._enqueue(self.hide, panel_id)
        elif not self._closed and panel_id in self._shown:
            self._cancel_hide(panel_id)
            del self._shown[panel_id]
            self._select()

    def poke(self, panel_id: str) -> None:
        if get_ident() != self._ui_thread:
            self._enqueue(self.poke, panel_id)
        elif not self._closed and panel_id in self._shown and self._panels[panel_id].transient:
            self._cancel_hide(panel_id)
            self._hide_timers[panel_id] = self.root.after(
                self._panels[panel_id].hide_after_ms, self._expire, panel_id)

    def _expire(self, panel_id):
        self._hide_timers.pop(panel_id, None)
        self.hide(panel_id)

    def _cancel_hide(self, panel_id):
        timer = self._hide_timers.pop(panel_id, None)
        if timer is not None:
            self.root.after_cancel(timer)

    def _select(self):
        # The most recently requested panel wins ties. Media is the fallback.
        selected = max(reversed(self._shown), key=lambda key: self._panels[key].priority,
                       default="media")
        if selected == self._current:
            if selected in self._panels:
                self.request_redraw()
            return
        previous = self._panels.get(self._current)
        self._current = selected
        self.surface.hits = []
        self.surface.pressed = self.surface.hover = None
        if previous is not None:
            previous.on_hide(self)
        panel = self._panels.get(selected)
        if panel is not None and self._current == selected:
            panel.on_show(self)
            if self._current == selected:
                self._resize()

    @property
    def level_popup(self):
        # Only the temporary system panel may bypass ordinary overlay visibility.
        return self._current == "levels" and self._panels["levels"].transient

    def current(self) -> str:
        return self._current

    def set_style(self, style: str) -> None:
        if style not in ("pill", "notch"):
            raise ValueError(f"Unknown island style {style!r}")
        if not self._closed and style != self._style:
            self._style = style
            self.desktop.place_island()

    def style(self) -> str:
        return self._style

    def sync_style(self) -> None:
        configured = self.desktop.cfg.get("island_style", "pill")
        if configured != self._configured_style:
            self._configured_style = self._style = configured

    def style_geometry(self, width, height, edge, inset):
        edge, inset = apply_style(self.surface, self._style, edge, inset)
        return width, height, edge, inset

    def _panel_size(self, panel):
        return panel.size(getattr(self.desktop, "scale", 1.0))

    def dimensions(self):
        return tuple(round(dimension) for dimension in self._size) if self._size is not None else (0, 0)

    def is_morphing(self, at=None):
        if at is None:
            return self._morph_timer is not None
        morph = self._morph
        return morph is not None and morph.began <= at < morph.began + morph.duration

    def request_redraw(self, *, immediate=False) -> None:
        if self._closed:
            return
        panel = self._panels.get(self._current)
        target = self._morph.target if self._morph is not None else self._size
        if panel is not None and self._panel_size(panel) != target:
            self._resize()
        elif self.surface.visible or getattr(self.surface, "prepared", False):
            self.surface.redraw()
            if immediate or self.is_morphing():
                self._paint_pending()

    def drain_actions(self):
        """Service the shared UI queue before island frame work."""
        if self.input_pending is None or not self.input_pending():
            return
        periodic = getattr(self.desktop, "periodic_replies", ())
        # Bound this pass to the work already queued so a busy producer cannot
        # starve a frame. The normal desktop poll continues to service this queue.
        for _ in range(self._actions.qsize()):
            if self._closed:
                return
            try:
                action, args = self._actions.get_nowait()
            except Empty:
                return
            try:
                if action in periodic:
                    self.desktop.run_periodic(action, *args)
                else:
                    action(*args)
            except Exception as error:
                self.root.report_callback_exception(type(error), error, error.__traceback__)

    def _paint_pending(self):
        if self.surface.visible and (hwnd := getattr(self.surface, "hwnd", None)):
            native.update_window(hwnd)

    def _morph_size(self, now):
        return self._morph.size_at(now, 1 / getattr(self.desktop, "scale", 1.0))

    def _resize(self):
        target = self._panel_size(self._panels[self._current])
        now = monotonic()
        start = self._size or target
        if self._morph_timer is not None:
            start = self._morph_size(now)
            self.root.after_cancel(self._morph_timer)
        # Do not briefly show a prepared media frame or animate from hidden bounds.
        if self.level_popup and not self.surface.visible:
            self.surface.prepared = False
            start = target
        speed = self.desktop.cfg["animation_speed"]
        duration = MORPH_MS / 1000 * 100 / speed if speed and start != target else 0
        self._morph = _Morph(now, duration, start, target)
        self._frame(now)

    def _advance_morph(self):
        morph = self._morph
        self.drain_actions()
        if not self._closed and self._morph is morph:
            self._frame()

    def _frame(self, now=None):
        first = now is not None
        if not first:
            now = monotonic()
        morph = self._morph
        deadline = morph.began + morph.duration
        previous = self.dimensions()
        if deadline - now > 1e-9:
            self._size = self._morph_size(now)
            # Keep the next sample on the morph clock after a late Tk callback.
            elapsed_ms = (now - morph.began) * 1000
            next_ms = (int(elapsed_ms + 1e-6) // MORPH_FRAME_MS + 1) * MORPH_FRAME_MS
            due = min(deadline, morph.began + next_ms / 1000)
            delay = max(1, ceil((due - monotonic()) * 1000 - 1e-6))
            self._morph_timer = self.root.after(delay, self._advance_morph)
        else:
            self._size = morph.target
            self._morph_timer = None
        if first or self.dimensions() != previous:
            if first and self.surface.visible:
                self.surface.redraw()
            self.desktop.place_island()
            if first:
                # The starting bounds can stay the same when the panel changes.
                # Submit its pending paint before yielding the UI tick.
                self._paint_pending()

    def paint(self, surface, canvas):
        self.desktop.background(surface, canvas)
        panel = self._panels.get(self._current)
        if panel is not None:
            panel.paint(self, canvas)

    def event(self, event, surface, x, y):
        if event in ("display", "work_area"):
            return self.desktop.surface_event(event, surface, x, y)
        panel = self._panels.get(self._current)
        return panel.event(self, event, x, y) if panel is not None else False

    def _drop_panel(self):
        shelf = self._panels.get("shelf")
        return shelf if shelf and self.desktop.cfg.get("island_shelf", True) and shelf.accepts_drop() else None

    def show_shelf_indicator(self, bounds, count):
        if not bounds:
            if self._indicator and self._indicator.visible:
                self._indicator.hide()
            return
        if self._indicator is None:
            self._indicator = native.Surface("GlassDesk Shelf", self._paint_indicator, role="island")
            self._indicator.animation_speed = 0
            self._indicator.ui_actions = self._actions
            try:
                self._indicator_drop = _DropTarget(self, self._indicator.hwnd)
            except OSError:
                logging.getLogger(__name__).exception("Could not register shelf indicator for file drops")
        indicator = self._indicator
        if (indicator.visible and indicator.position == bounds and self._indicator_count == count
                and indicator.appearance == self.surface.appearance and indicator.scale == self.desktop.scale):
            return
        if self.surface.appearance:
            indicator.style(*self.surface.appearance)
        changed = self._indicator_count != count
        self._indicator_count = count
        x, y, width, height = bounds
        scale = self.desktop.scale
        indicator.place(x, y, width / scale, height / scale, scale, True)
        if changed:
            indicator.redraw()

    def _paint_indicator(self, surface, canvas):
        import theme
        ink = self.desktop.colors["text"] if self.desktop.contrast else "#" + bytes(theme.color("text_primary")[:3]).hex()
        canvas.text(6, 0, 18, canvas.height, "\ue8b7", 12, ink, center=True, icon=True)
        canvas.text(25, 0, canvas.width - 29, canvas.height, str(self._indicator_count), 12, ink, 600, center=True)

        canvas.hit(0, 0, canvas.width, canvas.height, self._open_shelf, key="shelf-indicator")

    def _open_shelf(self):
        panel = self._drop_panel()
        if panel:
            self._show_drop(panel)

    def shelf_drag_active(self):
        return any(target and target.file_drag for target in
                   (self._edge_target, self._indicator_drop, self._drop_target))

    def set_drop_edge(self, bounds):
        if bounds == self._edge_bounds:
            return
        if bounds is None:
            if self._edge_target:
                native.show_window(self._edge_target.hwnd, 0)
        else:
            if self._edge_target is None:
                # A nearly transparent, non-activating HWND gives Explorer an
                # actual drop target even before the hover timer opens the island.
                hwnd = native.create(0x08080080, "STATIC", "GlassDesk shelf edge", 0x80000000,
                                     *bounds, None, None, native.get_module(None), None)
                if not hwnd:
                    return
                try:
                    native.bind(native.user, "SetLayeredWindowAttributes", W.BOOL, W.HWND,
                                W.DWORD, W.BYTE, W.DWORD)(hwnd, 0, 1, 2)
                    self._edge_target = _DropTarget(self, hwnd)
                except OSError:
                    native.destroy(hwnd)
                    logging.getLogger(__name__).exception("Could not register shelf edge")
                    self._edge_bounds = bounds
                    return
            native.set_pos(self._edge_target.hwnd, -1, *bounds, 0x50)
        self._edge_bounds = bounds

    def _show_drop(self, panel):
        if self._closed:
            return
        reveal = getattr(self, "edge_reveal", None)
        if reveal:
            reveal.notify()
        # An explicit file drag takes precedence over a transient level popup.
        for other in tuple(self._shown):
            if self._panels[other].priority > panel.priority:
                self._cancel_hide(other)
                del self._shown[other]
        self._show(panel.id, True)

    def _drag_enter(self):
        panel = self._drop_panel()
        if panel is None or self._closed:
            return False
        self._enqueue(self._show_drop, panel)
        return True

    def _receive_drop(self, panel_id, paths):
        if self._closed:
            return
        panel = self._panels.get(panel_id)
        if panel is not None and panel.accepts_drop():
            self._show_drop(panel)
            panel.drop(self, paths)

    def close(self):
        if self._closed:
            return
        self._closed = True
        for panel_id in tuple(self._hide_timers):
            self._cancel_hide(panel_id)
        if self._morph_timer is not None:
            self.root.after_cancel(self._morph_timer)
            self._morph_timer = None
        if self._indicator_drop:
            self._indicator_drop.close()
        if self._indicator:
            self._indicator.close()
        if self._edge_target is not None:
            self._edge_target.close()
            native.destroy(self._edge_target.hwnd)
            self._edge_target = None
        if self._drop_target is not None:
            self._drop_target.close()
            self._drop_target = None
        panel = self._panels.get(self._current)
        if panel is not None:
            try:
                panel.on_hide(self)
            except Exception:
                logging.getLogger(__name__).exception("Could not hide island panel %s", panel.id)
        for panel in self._panels.values():
            try:
                close = getattr(panel, "close", None)
                if close is not None:
                    close()
            except Exception:
                logging.getLogger(__name__).exception("Could not close island panel %s", panel.id)


class _FormatEtc(C.Structure):
    _fields_ = [("format", W.WORD), ("device", C.c_void_p), ("aspect", W.DWORD),
                ("index", W.LONG), ("medium", W.DWORD)]


class _StorageMedium(C.Structure):
    _fields_ = [("kind", W.DWORD), ("handle", C.c_void_p), ("release", C.c_void_p)]


class _DropTarget:
    """Keep the IDropTarget vtable and callbacks alive until RevokeDragDrop."""

    _interfaces = {UUID(value).bytes_le for value in (
        "00000000-0000-0000-c000-000000000046",  # IUnknown
        "00000122-0000-0000-c000-000000000046",  # IDropTarget
    )}
    _file_format = _FormatEtc(15, None, 1, -1, 1)  # CF_HDROP, CONTENT, HGLOBAL

    def __init__(self, host, hwnd):
        self.host, self.hwnd = host, hwnd
        self.ole = C.windll.ole32
        self.refs = 1
        self.file_drag = False
        ptr, dword, result = C.c_void_p, W.DWORD, W.LONG
        effect = C.POINTER(dword)
        self.callbacks = (
            C.WINFUNCTYPE(result, ptr, ptr, C.POINTER(ptr))(self.query_interface),
            C.WINFUNCTYPE(dword, ptr)(self.add_ref),
            C.WINFUNCTYPE(dword, ptr)(self.release),
            C.WINFUNCTYPE(result, ptr, ptr, dword, W.POINT, effect)(self.drag_enter),
            C.WINFUNCTYPE(result, ptr, dword, W.POINT, effect)(self.drag_over),
            C.WINFUNCTYPE(result, ptr)(self.drag_leave),
            C.WINFUNCTYPE(result, ptr, ptr, dword, W.POINT, effect)(self.drop),
        )
        self.vtable = (ptr * len(self.callbacks))(*(C.cast(cb, ptr) for cb in self.callbacks))
        self.interface = C.pointer(C.cast(self.vtable, ptr))
        init = native.bind(self.ole, "OleInitialize", result, ptr)
        hr = init(None)
        if hr < 0:
            raise OSError(f"OleInitialize failed (0x{hr & 0xFFFFFFFF:08X})")
        self.uninitialize = native.bind(self.ole, "OleUninitialize", None)
        register = native.bind(self.ole, "RegisterDragDrop", result, ptr, ptr)
        hr = register(hwnd, self.interface)
        if hr < 0:
            self.uninitialize()
            raise OSError(f"RegisterDragDrop failed (0x{hr & 0xFFFFFFFF:08X})")

    def query_interface(self, this, guid, out):
        if not out:
            return -2147467261  # E_POINTER
        out[0] = None
        if C.string_at(guid, 16) not in self._interfaces:
            return -2147467262  # E_NOINTERFACE
        out[0] = this
        self.add_ref(this)
        return 0

    def add_ref(self, _this):
        self.refs += 1
        return self.refs

    def release(self, _this):
        self.refs -= 1
        return self.refs

    @staticmethod
    def _effect(allowed):
        # The shelf stores references. Never offer MOVE, which can delete source data.
        return allowed & 4 or allowed & 1  # LINK, otherwise COPY

    def drag_enter(self, _this, data, _keys, point, effect):
        query = native.com_call(data, 5, W.LONG, C.POINTER(_FormatEtc))
        self.file_drag = query(data, C.byref(self._file_format)) == 0
        allowed = self._effect(effect[0])
        effect[0] = allowed if allowed and self.file_drag and self.host._drag_enter() else 0
        return 0

    def drag_over(self, _this, _keys, point, effect):
        effect[0] = self._effect(effect[0]) if self.file_drag and self.host._drop_panel() else 0
        return 0

    def drag_leave(self, _this):
        self.file_drag = False
        return 0

    def drop(self, _this, data, _keys, point, effect):
        allowed, effect[0] = self._effect(effect[0]), 0
        self.file_drag = False
        panel = self.host._drop_panel()
        if not allowed or panel is None:
            return 0
        get = native.com_call(data, 3, W.LONG, C.POINTER(_FormatEtc), C.POINTER(_StorageMedium))
        medium = _StorageMedium()
        if get(data, C.byref(self._file_format), C.byref(medium)) < 0:
            return 0
        try:
            paths = []
            for index in range(query_drop(medium.handle, 0xFFFFFFFF, None, 0)):
                length = query_drop(medium.handle, index, None, 0)
                path = C.create_unicode_buffer(length + 1)
                if query_drop(medium.handle, index, path, len(path)):
                    paths.append(path.value)
        finally:
            native.bind(self.ole, "ReleaseStgMedium", None, C.POINTER(_StorageMedium))(C.byref(medium))
        if paths:
            self.host._enqueue(self.host._receive_drop, panel.id, paths)
            effect[0] = allowed
        return 0

    def close(self):
        native.bind(self.ole, "RevokeDragDrop", W.LONG, C.c_void_p)(self.hwnd)
        self.uninitialize()
