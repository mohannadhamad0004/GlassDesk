"""Desktop settings methods."""

import logging
from pathlib import Path
import subprocess
import sys

from settings_qt import quick_setup, windows as settings_windows
import theme
import v08_native as native
import v08_settings as settings
import v09_taskbar
from wallpaper_theme import WallpaperMatch, manual_overrides


class SettingsMixin:
    def change(self, key, value, *, apply=True):
        values = self.edition.load(self.path)
        values[key] = value
        if key == "opacity":
            values["role_tint"] = False
        self.apply_settings(values, save=True, apply_taskbar=apply)

    def apply_settings(self, values, *, save=False, apply_taskbar=True):
        overrides = manual_overrides(self.cfg, values)
        if overrides != values.get("match_wallpaper_overrides", {}):
            values = {**values, "match_wallpaper_overrides": overrides}
            save = True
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
        for key in changed:
            if key.startswith("island_") and values[key] is False:
                self.island_controller.hide(key.removeprefix("island_"))
        if "monitor" in changed:
            self.select_display()
        elif "taskbar_mode" in changed:
            self.refresh_display()
        if changed.intersection(("monitor", "suppress_fullscreen")):
            self.island_controller.fullscreen = self.cfg["suppress_fullscreen"] and native.fullscreen_on(self.area)
        if "island_look" in changed:
            self.island_controller.request_redraw()
        self.layout()
        self.write_settings_runtime()

    def style_surfaces(self, startup, *, preset=False):
        matcher = getattr(self, "_wallpaper_match", None)
        wallpaper = None
        if self.cfg.get("match_wallpaper"):
            if matcher is None:
                matcher = self._wallpaper_match = WallpaperMatch(self)
            theme._set_appearance(self.cfg["appearance"])
            wallpaper = matcher.apply(self.cfg)
        elif matcher is not None:
            matcher.close()
            self._wallpaper_match = None
        style = self.palette()
        if wallpaper and not self.contrast:
            overrides = self.cfg["match_wallpaper_overrides"]
            if not overrides["tint"]:
                style = (style[0], wallpaper.tint, *style[2:])
                self.colors["solid"] = wallpaper.tint
            if not overrides["accent"]:
                self.colors["accent"] = wallpaper.accent
        speed = self.cfg["animation_speed"]
        for surface in self.surfaces:
            previous = surface.appearance
            surface.prepared = False
            radius, opacity = settings.surface_style(surface.role, self.cfg)
            surface.ink = self.colors["text"]
            tint = style[1]
            if surface is getattr(self, "dock", None):
                surface.studio = self.cfg.get("dock_look") == "Studio"
                if surface.studio:
                    opacity = min(65, 100 - self.cfg.get("dock_transparency", 46))
                    if not self.cfg.get("tint"):
                        # Keep a hint of the wallpaper without a heavy blue cast.
                        neutral = (230, 236, 245) if self.light else (21, 32, 46)
                        rgb = bytes.fromhex(tint[1:])
                        tint = "#" + bytes(round((3 * a + b) / 4) for a, b in zip(neutral, rgb)).hex()
            surface.style(tint, opacity, getattr(surface, "fixed_radius", radius),
                          self.colors["solid"], self.fallback_reason,
                          self.colors["rim"] if self.contrast else None)
            if preset and surface.visible and surface.appearance == previous:
                # Surface.style invalidates native content when the material
                # changes. The caption and icons can also change on their own.
                surface.redraw()
            surface.animation_speed = min(200, speed + 40) if startup and speed else speed
            if startup and not self.cfg["startup_animation"]:
                surface.animation_speed = 0

        self.refresh_optics(force=True)

    def refresh_optics(self, force=False):
        if not hasattr(self, "island_controller"):
            return
        import liquid_layer
        widgets = list(getattr(getattr(self, "widgets", None), "surfaces", {}).values())
        enabled = any(self.cfg.get(role + "_glass", "Original") != "Original" for role in liquid_layer.ROLES)
        if not enabled and not getattr(self, "_optical_quality", None):
            return
        fullscreen = self.island_controller.fullscreen
        policy = self.cfg.get("graphics_policy", "Adaptive")
        level = liquid_layer.quality(policy, False, *liquid_layer.power()) if enabled else 0
        # A manually visible dock should keep its glass even over a full-screen
        # window. Pause pointer animation and leave automatic suppression intact.
        visible = (self.summoned and self.cfg.get("dock") and not self.cfg.get("dock_autohide")
                   and self.cfg.get("dock_glass") in ("Liquid", "Silk", "Clear"))
        dock = level
        if fullscreen:
            dock = min(level, 1) if visible else 0
        island = level if not fullscreen and self.cfg.get("island_style") != "notch" else 0
        widget = level if not fullscreen else 0
        quality = (dock, island, widget, len(widgets)) if enabled else None
        if force or quality != getattr(self, "_optical_quality", None):
            self._optical_quality = quality
            liquid_layer.configure(self.dock, self.cfg, dock)
            liquid_layer.configure(self.island, self.cfg, island)
            for surface in widgets:
                liquid_layer.configure(surface, self.cfg, widget)
        if enabled and getattr(self, "summoned", False):
            liquid_layer.follow_windows((self.dock, self.island, *widgets))

    def settings_receiver(self):
        register = native.bind(native.user, "RegisterWindowMessageW", native.U, native.W.LPCWSTR)
        changed = register(settings_windows.SETTINGS_CHANGED)
        action = register(settings_windows.SETTINGS_ACTION)
        preset = register(quick_setup.PRESET_MESSAGE)

        def receive(message, wp, lp):
            if preset and message == preset:
                if 1 <= wp <= len(quick_setup.PRESETS):
                    self.defer(self.preview_quick_preset, wp - 1, lp)
                elif wp == 0:
                    self.defer(self.finish_quick_preset, lp)
                return 0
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
        values = self.edition.load(self.path)
        if getattr(self, "_quick_preset", None) is not None:
            # A queued save for an older click can broadcast before the latest
            # click is written. Keep the preview while reconciling other keys.
            values.update({key: self.cfg[key] for key in quick_setup.PRESET_FIELDS if key in self.cfg})
        if values != self.cfg:
            self.apply_settings(values)

    def preview_quick_preset(self, index, request):
        fields = quick_setup.PRESETS[index]["values"]
        if self.edition is settings and fields["match_wallpaper"]:
            return
        self._quick_preset = request
        self.apply_quick_preset_values({**self.cfg, **{key: value for key, value in fields.items()
                                                      if key in self.cfg}})
        # If Settings exits before saving, reconcile with the durable profile.
        self.root.after(1000, self.finish_quick_preset, request)

    def finish_quick_preset(self, request):
        if getattr(self, "_quick_preset", None) != request:
            return
        self._quick_preset = None
        values = self.edition.load(self.path)
        if values.keys() == self.cfg.keys() and all(
                value == self.cfg[key] for key, value in values.items() if key not in quick_setup.PRESET_FIELDS):
            self.apply_quick_preset_values(values)
        elif values != self.cfg:
            self.apply_settings(values)

    def apply_quick_preset_values(self, values):
        if values == self.cfg:
            return
        self.cfg = values
        self.prepared_layout = None
        self.style_surfaces(False, preset=True)
        if self.search_panel and self.search_panel.surface.visible:
            native.invalidate(self.search_panel.edit, None, True)
        if not self.summoned:
            self.root.after_idle(self.prepare_hidden)

    def refresh_settings_hotkeys(self):
        # The existing registration path reports failures through the overlay status.
        previous, self.status = self.status, ""
        self.refresh_hotkey()
        self.search_hotkey_collision = self.status.startswith("The search shortcut is in use.")
        self.status = self.status or previous

    def write_settings_runtime(self):
        recovery = getattr(self, "recovery", None)
        if recovery and not getattr(self, "_quick_preset_registered", False):
            self._quick_preset_registered = quick_setup.register_receiver(recovery.hwnd, self.path)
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
