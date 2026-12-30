"""Desktop hotkeys methods."""

import logging
import queue
from time import perf_counter

from desktop_common import edge_position
from click_away import ClickAway
import v08_native as native
import v08_settings as settings
import v09_settings
import v09_taskbar


class HotkeyMixin:
    def refresh_hotkey(self):
        register = native.bind(native.user, "RegisterHotKey", native.BOOL, native.P, native.I, native.U, native.U)
        unregister = native.bind(native.user, "UnregisterHotKey", native.BOOL, native.P, native.I)
        key = "Ctrl+Alt+G" if self.safe else self.cfg["overlay_hotkey"]
        if self.hotkey_registered:
            unregister(self.recovery.hwnd, 1)
        mods, code = settings.HOTKEYS[key]
        self.hotkey_registered = bool(register(self.recovery.hwnd, 1, 0x4000 | mods, code))
        self.recovery.on_hotkey = lambda: self.defer(self.toggle, perf_counter())
        if not self.hotkey_registered:
            self.status = f"{key} is in use. Use the tray or the screen-edge button."
        if self.search_panel:
            unregister(self.recovery.hwnd, 2)
            shortcut = v09_settings.SEARCH_HOTKEYS[self.cfg["search_hotkey"]]
            if shortcut and not self.safe and not register(self.recovery.hwnd, 2, 0x4000 | shortcut[0], shortcut[1]):
                self.status = "The search shortcut is in use. Use the dock search button or tray menu."
            if not self.emergency_registered:
                self.emergency_registered = bool(register(self.recovery.hwnd, 3, 0x4007, 0x47))
            self.recovery.hotkey_handlers = {
                2: lambda: self.defer(self.open_search),
                3: lambda: self.defer(self.restore_taskbar),
            }

    def open_search(self):
        if self.search_panel:
            self.dock_controller.dismiss_previews()
            self.search_panel.show()

    def prepare_hidden(self):
        if self.summoned or not self.running or self.island_controller.fullscreen:
            return
        placements = []

        def prepare(surface, x, y, w, h, topmost, scale=None):
            scale = self.scale if scale is None else scale
            surface.prepare(w, h, scale)
            placements.append((surface, (x, y, w, h, scale, topmost)))

        if self.cfg["dock"]:
            (w, h), _, _ = self.dock_controller.geometry(self.dock_items())
            from desktop_common import DOCK_EDGE_MARGIN
            band = getattr(self, "dock_band", None)
            x, y = edge_position(band or self.dock_area, self.scale, w, h, self.cfg["dock_position"],
                                 align=self.cfg.get("dock_align", "center"), inset=0 if band else DOCK_EDGE_MARGIN)
            prepare(self.dock, x, y, w, h, self.cfg["topmost"])
            self.hidden_dock_icons = len(self.dock_controller.icons)
        reveal = getattr(self.island_controller, "edge_reveal", None)
        if (self.cfg["notch"] and (not reveal or (reveal.visible and not getattr(reveal, "edge_active", False)))
                and not getattr(self.island_controller, "level_popup", False)):
            w, h, edge, inset = self._island_geometry(self.cfg["dock"])
            scale = self.scale * self.cfg.get("island_size", 100) / 100
            x, y = edge_position(self.area, scale, w, h, edge, self.cfg["island_align"], inset)
            prepare(self.island, x, y, w, h, self.cfg["topmost"], scale)
        if self.cfg["widget"]:
            for name, surface in self.widgets.surfaces.items():
                if self.widgets.shown(name):
                    with surface.prepare_placement(placements):
                        self.widgets.place_saved(name)
        self.prepared_layout = self.area, self.scale, placements

    def show_overlays(self):
        ready, self.prepared_layout = self.prepared_layout, None
        if (ready is None or ready[:2] != (self.area, self.scale) or self.island_controller.fullscreen
                or (self.cfg.get("recovery_button", True) and not self.recovery.visible)):
            self.layout(visibility_only=True)
            return
        for surface, placement in ready[2]:
            surface.place(*placement)
        if self.cfg["dock"] and self.cfg["dock_autohide"]:
            self.dock_controller.watch()

    def poll_hotkeys(self):
        if not self.running:
            return
        while self.running:
            try:
                action, args = self.native_actions.get_nowait()
            except queue.Empty:
                break
            try:
                if perf_counter() < self.periodic_resume and action in self.periodic_replies:
                    self.run_periodic(action, *args)
                else:
                    action(*args)
            except Exception as error:
                # Keep draining other native events and worker replies if one
                # callback fails, as Tk would for independent timer callbacks.
                self.root.report_callback_exception(type(error), error, error.__traceback__)
        if not self.running:
            return
        if perf_counter() >= self.periodic_resume:
            self.poll_windows()
        self.poll_summon_edge()
        self.poll_click_away()
        if self.taskbar:
            event = self.taskbar.event()
            if event:
                self.handle_taskbar_event(event)
        while True:
            try:
                event = self.hotkeys.events.get_nowait()
            except queue.Empty:
                break
            if event == "toggle":
                self.toggle()
            elif event == "win_unavailable":
                self.status = "Windows-key tap is unavailable. Use the configured chord or screen edge button."
            elif event == "fallback_unavailable":
                self.status = "The fallback shortcut is in use. Use the screen edge button."
        self.root.after(25, self.poll_hotkeys)

    def poll_click_away(self):
        """Clicking another window puts GlassDesk away until it is summoned again."""
        watch = getattr(self, "click_away", None)
        if (not getattr(self, "summoned", False) or not self.cfg.get("on_demand")
                or not self.cfg.get("dismiss_on_click")):
            if watch:
                watch.reset()
            return
        if watch is None:
            watch = self.click_away = ClickAway()
        if watch.poll():
            watch.reset()
            self.toggle()

    def poll_summon_edge(self):
        """Resting the pointer on the dock's screen edge opens dismissed overlays."""
        if getattr(self, "summoned", True) or not self.cfg.get("edge_summon") or not self.cfg["dock"]:
            self.edge_since = None
            return
        left, top, right, bottom = getattr(self, "dock_screen", self.area)
        x, y = native.cursor()
        horizontal = self.cfg["dock_position"] in ("top", "bottom")
        at_edge = {"top": y <= top, "bottom": y >= bottom - 1,
                   "left": x <= left, "right": x >= right - 1}[self.cfg["dock_position"]]
        # Keep to the middle half, clear of the corners that apps and Windows use.
        start, end, value = (left, right, x) if horizontal else (top, bottom, y)
        quarter = (end - start) / 4
        inside = left <= x <= right and top <= y <= bottom and start + quarter <= value <= end - quarter
        if not at_edge or not inside or native.bind(native.user, "GetAsyncKeyState", native.C.c_short, native.I)(1) < 0:
            self.edge_since = None
        elif getattr(self, "edge_since", None) is None:
            self.edge_since = perf_counter()
        elif perf_counter() - self.edge_since >= .30:
            self.edge_since = None
            if self.cfg.get("taskbar_mode") != v09_taskbar.DEFAULT and not native.fullscreen_on(self.dock_screen):
                self.toggle(perf_counter())

    def toggle(self, hotkey_time=None):
        self.cancel_open_timing()
        self.summoned = not self.summoned
        if not self.summoned and self.search_panel:
            self.search_panel.hide()
        if self.summoned:
            self.root.after(320, self.rescan_windows)
            self.select_display()
            self.island_controller.fullscreen = self.cfg["suppress_fullscreen"] and native.fullscreen_on(self.area)
        if self.cfg.get("dock_glass") in ("Liquid", "Silk", "Clear"):
            self.refresh_optics()
        batch = None
        if self.summoned and hotkey_time is not None and native.Surface._device:
            from winrt.windows.ui.composition import CompositionBatchTypes
            batch = native.Surface._device.compositor.create_scoped_batch(CompositionBatchTypes.ANIMATION)
            token = batch.add_completed(lambda *_: self.defer(self.open_stable, hotkey_time, True))
            self.open_batch = (batch, token, hotkey_time)
        try:
            if self.summoned:
                self.show_overlays()
            else:
                self.layout(visibility_only=True)
        finally:
            if batch is not None:
                batch.end()
        if self.summoned:
            # Leave time for the default fade and the following stable frames.
            self.periodic_resume = perf_counter() + .300
            if native.Surface._device:
                self.commit_open(hotkey_time)
        if self.summoned and hotkey_time is not None and batch is None:
            self.open_stable(hotkey_time)

    @staticmethod
    def commit_open(started):
        from winrt.windows.foundation import AsyncStatus

        log = logging.getLogger(native.__name__)
        try:
            commit = native.Surface._device.compositor.request_commit_async()
        except (OSError, NotImplementedError):
            # The compositor can still submit the pending visuals automatically.
            log.debug("Explicit composition commit unavailable", exc_info=True)
            return
        if started is not None and log.isEnabledFor(logging.INFO):
            def committed(_action, status):
                if status == AsyncStatus.COMPLETED:
                    log.info("WM_HOTKEY to open commit %.1f ms", (perf_counter() - started) * 1000,
                             extra={"hotkey_time": started})
            commit.completed = committed

    def cancel_open_timing(self):
        if self.open_batch:
            batch, token, _ = self.open_batch
            batch.remove_completed(token)
            self.open_batch = None

    def open_stable(self, started, from_batch=False):
        if not self.running or not self.summoned:
            return
        if from_batch and (self.open_batch is None or self.open_batch[2] != started):
            return
        self.cancel_open_timing()
        log = logging.getLogger(native.__name__)
        if log.isEnabledFor(logging.INFO) and native.flush_compositor() == 0:
            log.info("WM_HOTKEY to stable commit %.1f ms", (perf_counter() - started) * 1000)
