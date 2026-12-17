"""GlassDesk's Windows desktop shell."""

from datetime import datetime
import logging
from math import ceil as _ceil
from pathlib import Path
import queue
import subprocess
from time import perf_counter

from desktop_common import BUILTINS, PALETTES, TINTS, edge_position, high_contrast, personalize
from desktop_dock import DockMixin as _DockMixin
from desktop_hotkeys import HotkeyMixin as _HotkeyMixin
from desktop_island import IslandMixin as _IslandMixin
from desktop_settings import SettingsMixin as _SettingsMixin
from desktop_taskbar import TaskbarMixin as _TaskbarMixin
from desktop_tray import TrayMixin as _TrayMixin
from desktop_windows import WindowsMixin as _WindowsMixin
import hotkeys
import theme as _theme
import v08_dock
import v08_island
import v08_native as native
import v08_settings as settings
import v08_shell
import v08_widgets
import v09_search
import v09_settings
import v09_taskbar


class _ScheduledIsland(v08_island.Island):
    """Route the island's recurring timers through the desktop's open delay."""

    def refresh(self):
        self.desktop.run_periodic(super().refresh)

    def refresh_audio(self):
        self.desktop.run_periodic(super().refresh_audio)


class Desktop(_DockMixin, _IslandMixin, _WindowsMixin, _HotkeyMixin,
              _TrayMixin, _TaskbarMixin, _SettingsMixin):
    periodic_resume = 0.0

    def __init__(self, root, path, safe=False, backend=None, show_settings=False, edition=settings):
        self.root, self.path, self.safe, self.backend = root, Path(path), safe, backend
        self.edition = edition
        self.cfg = edition.load(path)
        if not self.path.exists():
            edition.save(self.cfg, self.path)
        self.summoned = safe or not self.cfg["on_demand"]
        self.dock_page = 0
        self.settings_process = None
        self.search_hotkey_collision = False
        self.status = ""
        self.hotkey_registered = False
        self.display_timer = None
        self.open_batch = None
        self.prepared_layout = None
        self.hidden_dock_icons = 0
        self.running = True
        self.window_list = []
        self.windows_by_path = {}
        self.windows_by_app = {}
        self.resolved = {}
        self.window_pending = False
        self.window_paths = None
        self.window_results = queue.SimpleQueue()
        self.native_actions = v08_shell.ui_actions(root)
        _theme._use_ui_queue(self.native_actions)
        _theme._set_appearance(self.cfg["appearance"])
        self.applied_mode = None
        _theme.on_change(self.theme_changed)
        self.clock_minute = datetime.now().replace(second=0, microsecond=0)
        if not native.gdiplus_ready():
            self.status = "GDI+ is unavailable; using the GDI text fallback."
        self.select_display(primary=True)
        self.dock_controller = v08_dock.Dock(self)
        self.dock = self.dock_controller.surface
        self.search_panel = v09_search.SearchPanel(self) if edition is v09_settings else None
        # This invisible HWND shares physical work-area coordinates with the watchdog.
        self.reservation = (native.Surface("GlassDesk Work Area", None)
                            if self.search_panel else None)
        self.taskbar = v09_taskbar.Manager(self.reservation.hwnd) if self.reservation else None
        self.taskbar_allowed = bool(self.taskbar and self.path.resolve() == edition.path().resolve() and not safe)
        self.emergency_registered = False
        self.recovery = native.Surface("GlassDesk Recovery", self.paint_recovery, self.surface_event, self.tray_action,
                                       role="recovery", message_hook=self.theme_settings_receiver())
        self.tray_available = self.recovery.add_tray()
        self.recovery.on_close = lambda: self.defer(self.close)
        self.refresh_settings_hotkeys()
        if self.taskbar and self.path.resolve() == edition.path().resolve():
            if v09_taskbar.journal_path().exists():
                try:
                    v09_taskbar.restore_now(signal=safe)
                except (OSError, ValueError) as error:
                    self.status = f"Taskbar recovery: {error}"
            if self.taskbar_allowed:
                self.apply_taskbar()
        self.island_controller = _ScheduledIsland(self)
        media = self.island_controller.media
        self.periodic_replies = (self.island_controller.worker.deliver, media.worker.deliver, media.invalidate)
        self.island = self.island_controller.surface
        self.widgets = v08_widgets.Widgets(self)
        dock_surfaces = [self.dock, self.dock_controller.reveal, self.dock_controller.preview]
        for surface in dock_surfaces:
            surface.role = "dock"
        self.island.role = "island"
        self.surfaces = [*dock_surfaces, self.island, *self.widgets.surfaces.values(), self.recovery]
        if self.search_panel:
            self.search_panel.surface.role = "search"
            self.surfaces.append(self.search_panel.surface)
        for surface in self.surfaces:
            surface.ui_actions = self.native_actions
            surface.adapt_tint = True
            surface.chart_contrast = surface is self.widgets.surfaces["Performance"]
        self.hotkeys = hotkeys.Hotkeys()
        self.hotkeys.start(self.cfg["win_tap"] and not safe, fallback=False)
        if self.taskbar and self.taskbar.process and self.cfg["taskbar_mode"] == v09_taskbar.ONLY:
            self.taskbar.await_initial_state()
        self.layout(startup=True)
        self.write_settings_runtime()
        self.root.after(1000, self.tick)
        self.root.after(25, self.poll_hotkeys)
        self.root.after(500, self.scan_windows)
        if safe or show_settings:
            self.open_settings()

    def surface_event(self, event, surface, x, y):
        if event in ("display", "work_area") and self.running:
            if self.display_timer is None:
                self.work_area_only = event == "work_area"
                # A second broadcast can arrive after the first UI queue drain.
                # Bound the delay even if Explorer keeps broadcasting.
                self.display_timer = self.root.after(400, self.flush_display_events)
            elif event == "display":
                self.work_area_only = False

    def flush_display_events(self):
        self.display_timer = None
        if not self.work_area_only:
            self.display_changed()
            return
        previous = self.area, self.dock_area, self.dock_screen, self.scale
        self.refresh_display()
        if (previous != (self.area, self.dock_area, self.dock_screen, self.scale)
                or self.widgets.displays != v08_widgets._displays()):
            self.layout()

    def theme_settings_receiver(self):
        receive = self.settings_receiver()

        def message(msg, wp, lp):
            if msg == 0x1A:  # WM_SETTINGCHANGE
                if wp == 0x14:  # SPI_SETDESKWALLPAPER
                    self.defer(self.wallpaper_changed)
                    return 0
                setting = native.C.wstring_at(lp) if lp else ""
                if setting == "ImmersiveColorSet":
                    self.defer(_theme._refresh_system_mode)
                elif setting in ("Wallpaper", "Desktop"):
                    self.defer(self.wallpaper_changed)
                    return 0
            return receive(msg, wp, lp)

        return message

    def theme_changed(self):
        if self.running and self.applied_mode != _theme.mode():
            self.layout()

    def wallpaper_changed(self):
        if self.running:
            native.invalidate_wallpaper()
            for pane in (getattr(self,"dock",None),getattr(self,"island",None)):
                if getattr(pane,"optical_layer",None):
                    pane.optics_generation = getattr(pane, "optics_generation", 0) + 1
            self.layout()

    def defer(self, action, *args):
        self.native_actions.put((action, args))

    def display_changed(self):
        if self.display_timer is not None:
            self.root.after_cancel(self.display_timer)
            self.display_timer = None
        self.refresh_display()
        self.layout()

    def refresh_display(self):
        left, top, right, bottom = self.area
        self.select_display(point=((left + right) // 2, (top + bottom) // 2))

    def select_display(self, primary=False, point=None):
        monitor = self.cfg["monitor"]
        pinned = monitor if monitor not in ("Cursor", "Primary") else None
        self.area, screen, self.scale = native.desktop_bounds(
            primary or monitor == "Primary", device=pinned, point=point if monitor == "Cursor" else None)
        self.dock_screen = screen
        self.dock_area = (screen if self.area == screen or v09_taskbar.unreserved_edge(screen)
                          else self.area)

    def palette(self):
        _theme._set_appearance(self.cfg["appearance"])
        self.applied_mode = _theme.mode()
        self.light = self.applied_mode == "light"
        self.colors = PALETTES[self.light].copy()
        contrast = high_contrast()
        self.contrast = contrast
        if contrast:
            system = native.bind(native.user, "GetSysColor", native.D, native.I)
            for key, index in (("solid", 5), ("tile", 15), ("text", 8), ("muted", 8), ("rim", 8)):
                value = system(index)
                self.colors[key] = "#" + bytes((value & 255, value >> 8 & 255, value >> 16 & 255)).hex()
            self.colors.update(accent=self.colors["text"], highlight=self.colors["text"],
                               line=self.colors["rim"], field=self.colors["solid"])
        preset = TINTS[self.cfg["theme"]][self.light]
        tint = self.cfg["tint"] or preset
        self.fallback_reason = native.fallback_reason(self.safe, contrast, self.cfg["material"],
                                                     personalize("EnableTransparency", True), self.backend)
        radius, opacity = settings.surface_style("widget", self.cfg)
        return not self.fallback_reason, tint, opacity, radius, self.light

    def layout(self, startup=False, visibility_only=False):
        self.prepared_layout = None
        if not visibility_only:
            self.style_surfaces(startup)
        self.place_dock()
        self.place_island()
        self.widgets.layout()
        if self.search_panel and self.search_panel.surface.visible:
            if self.island_controller.fullscreen:
                self.search_panel.hide()
            else:
                self.search_panel.position()
        if not self.summoned:
            if visibility_only:
                self.root.after_idle(self.prepare_hidden)
            else:
                self.prepare_hidden()
        self.place_recovery()
        if startup:
            for surface in self.surfaces:
                surface.animation_speed = self.cfg["animation_speed"]

    def place(self, surface, visible, w, h, edge, align="center", inset=12, topmost=None, *, area=None):
        if not visible or not self.summoned:
            surface.hide()
            return
        scale = self.scale
        if surface is getattr(self, "island", None):
            scale *= self.cfg.get("island_size", 100) / 100
        x, y = edge_position(area or self.area, scale, w, h, edge, align, inset)
        surface.place(x, y, w, h, scale, self.cfg["topmost"] if topmost is None else topmost)

    def tick(self):
        self.run_periodic(self.update_clock)

    def run_periodic(self, callback, *args):
        if not self.running:
            return
        delay = _ceil((self.periodic_resume - perf_counter()) * 1000)
        if delay > 0:
            self.root.after(delay, self.run_periodic, callback, *args)
        else:
            callback(*args)

    def update_clock(self):
        try:
            self.refresh_optics()
            if not getattr(self,'safe',False):
                from studio_bridge import tick
                tick(self)
        except (OSError, ValueError, TypeError, OverflowError, AttributeError):
            logging.getLogger(__name__).warning("Studio update unavailable", exc_info=True)
        minute = datetime.now().replace(second=0, microsecond=0)
        if not self.summoned:
            for name in ("Clock", "Calendar", "Date"):
                surface = self.widgets.surfaces[name]
                if surface.prepared and (minute != self.clock_minute or name == "Clock" and self.cfg["clock_seconds"]):
                    surface.redraw()
        self.widgets.tick(minute != self.clock_minute)
        if minute != self.clock_minute:
            self.clock_minute = minute
            if self.dock.visible or self.dock.prepared:
                self.dock.redraw()
            if self.island.visible or self.island.prepared:
                self.island.redraw()
        self.root.after(1000, self.tick)

    def close(self):
        if not self.running:
            return
        self.running = False
        _theme._remove_callback(self.theme_changed)
        self.cancel_open_timing()
        try:
            self.path.with_suffix(".runtime.json").unlink(missing_ok=True)
        except OSError:
            logging.getLogger(native.__name__).exception("Could not remove Settings runtime status")
        if self.taskbar:
            try:
                self.taskbar.stop()
            except (OSError, subprocess.SubprocessError):
                pass  # EOF was sent. The separate recovery launcher can retry a retained journal.
        if self.reservation:
            self.reservation.close()
        if self.search_panel:
            self.search_panel.close()
        self.hotkeys.close()
        self.dock_controller.close()
        self.island_controller.close()
        for surface in reversed(self.surfaces):
            surface.close()
        self.root.destroy()
