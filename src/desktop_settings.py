"""Desktop settings methods."""

import logging
from pathlib import Path
import subprocess
import sys

from settings_qt import windows as settings_windows
import v08_native as native
import v08_settings as settings
import v09_taskbar


class SettingsMixin:
    def change(self, key, value, *, apply=True):
        values = self.edition.load(self.path)
        values[key] = value
        if key == "opacity":
            values["role_tint"] = False
        self.apply_settings(values, save=True, apply_taskbar=apply)

    def apply_settings(self, values, *, save=False, apply_taskbar=True):
        changed = {key for key, value in values.items() if self.cfg.get(key) != value}
        self.cfg = values
        if ("taskbar_mode" in changed and apply_taskbar and self.taskbar
                and not self.safe and not self.apply_taskbar()):
            self.cfg["taskbar_mode"] = v09_taskbar.DEFAULT
            save = True
        if save:
            try:
                self.edition.save(self.cfg, self.path)
            except (OSError, ValueError) as exc:
                self.status = f"Settings could not be saved. {exc}"
        if "on_demand" in changed:
            self.summoned = not self.cfg["on_demand"]
        if changed.intersection(("overlay_hotkey", "search_hotkey")):
            self.refresh_settings_hotkeys()
        if self.search_panel and changed.intersection(("search_recent", "search_web")):
            if "search_recent" in changed:
                self.search_panel.catalog_until = 0
            self.search_panel.rebuild()
        if "win_tap" in changed:
            enabled = self.cfg["win_tap"] and not self.safe
            if enabled and not self.hotkeys.thread:
                self.hotkeys.start(True, fallback=False)
            else:
                self.hotkeys.enabled = enabled
        if "monitor" in changed:
            self.select_display()
        if changed.intersection(("monitor", "suppress_fullscreen")):
            self.island_controller.fullscreen = self.cfg["suppress_fullscreen"] and native.fullscreen_on(self.area)
        self.layout()
        self.write_settings_runtime()

    def style_surfaces(self, startup):
        style = self.palette()
        speed = self.cfg["animation_speed"]
        for surface in self.surfaces:
            surface.prepared = False
            radius, opacity = settings.surface_style(surface.role, self.cfg)
            surface.ink = self.colors["text"]
            surface.style(style[1], opacity, radius, self.colors["solid"], self.fallback_reason,
                          self.colors["rim"] if self.contrast else None)
            surface.animation_speed = min(200, speed + 40) if startup and speed else speed
            if startup and not self.cfg["startup_animation"]:
                surface.animation_speed = 0

    def settings_receiver(self):
        register = native.bind(native.user, "RegisterWindowMessageW", native.U, native.W.LPCWSTR)
        changed = register(settings_windows.SETTINGS_CHANGED)
        action = register(settings_windows.SETTINGS_ACTION)

        def receive(message, wp, lp):
            if changed and message == changed:
                self.defer(self.reload_settings)
                return 0
            if action and message == action and lp == 0:
                if wp == settings_windows.TOGGLE_OVERLAYS:
                    self.defer(self.toggle)
                    return 0
                if wp == settings_windows.EXIT_GLASSDESK:
                    self.defer(self.close)
                    return 0
            return None

        return receive

    def reload_settings(self):
        self.apply_settings(self.edition.load(self.path))

    def refresh_settings_hotkeys(self):
        # The existing registration path reports failures through the overlay status.
        previous, self.status = self.status, ""
        self.refresh_hotkey()
        self.search_hotkey_collision = self.status.startswith("The search shortcut is in use.")
        self.status = self.status or previous

    def write_settings_runtime(self):
        try:
            settings.save_normalized({
                "search_hotkey": self.cfg.get("search_hotkey", "Disabled"),
                "search_hotkey_collision": self.search_hotkey_collision,
            }, self.path.with_suffix(".runtime.json"))
        except OSError:
            logging.getLogger(native.__name__).exception("Could not write Settings runtime status")

    def open_settings(self, *, page=None, section=None, review=False):
        pins = page == "dock" and section == "pins"
        if self.settings_process is not None and self.settings_process.poll() is None:
            if pins:
                settings_windows.request_pin_navigation(self.recovery.hwnd, review)
            elif page is not None:
                request_navigation = getattr(settings_windows, "request_settings_navigation", None)
                if request_navigation is not None:
                    request_navigation(self.recovery.hwnd, page, section=section, review=review)
            settings_windows.focus_settings_window(self.settings_process.pid)
            return
        # Discard any request left behind by a child that closed before reading it.
        settings_windows.take_pin_navigation(self.recovery.hwnd)
        take_navigation = getattr(settings_windows, "take_settings_navigation", None)
        if take_navigation is not None:
            take_navigation(self.recovery.hwnd)
        command = [sys.executable, "-m", "settings_qt", "--settings", str(self.path.resolve()),
                   "--overlay-window", str(self.recovery.hwnd)]
        if page is not None:
            command.extend(("--page", page))
            if section is not None:
                command.extend(("--section", section))
        if pins and review:
            command.append("--review")
        if self.safe:
            command.append("--safe")
        try:
            self.settings_process = subprocess.Popen(command, cwd=Path(__file__).resolve().parent,
                                                     creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError as exc:
            self.status = f"Settings could not be opened. {exc}"
            logging.getLogger(native.__name__).exception(self.status)

    def sync_widget_controls(self):
        # The widget controller still calls this after writing its shared profile.
        # Qt reloads that profile when Settings is activated.
        pass
