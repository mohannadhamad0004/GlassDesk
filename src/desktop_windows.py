"""Desktop windows methods."""

from collections import defaultdict
import queue
import threading
import tkinter as tk

import app_catalog
import dock_items
import platform_api
import v08_native as native
import window_tracker


class WindowsMixin:
    def app_windows(self, target):
        if not target:
            return ()
        if app_catalog.is_app_id(target):
            return self.windows_by_app.get(target[len(app_catalog.APP_PREFIX):].casefold(), ())
        resolved = self.resolved.get(target, target)
        return self.windows_by_path.get(window_tracker.key(resolved), ())

    def scan_windows(self, repeat=True):
        if not self.running:
            return
        if not self.window_pending:
            paths = tuple(item["path"] for item in self.cfg["shortcuts"])
            resolve_paths = paths != self.window_paths
            previous = dict(self.resolved)
            calls = self.call_controls()
            self.window_paths = paths
            self.window_pending = True

            def work():
                try:
                    resolved = window_tracker.resolve_shortcuts(paths) if resolve_paths else previous
                    windows = window_tracker.enumerate_windows(app_ids=True)
                    names = {window.path: window_tracker.program_name(window.path) for window in windows}
                    names.update({window.app_id: window_tracker.store_app_name(window.app_id)
                                  for window in windows if "!" in window.app_id})
                    result = resolved, windows, names, calls.read(), None
                except Exception as error:
                    result = None, None, None, None, error
                self.window_results.put(result)

            threading.Thread(target=work, daemon=True).start()
        if repeat:
            self.root.after(1200 if self.dock.visible else 4500, self.scan_windows)

    def rescan_windows(self):
        """Look again right away, for example after closing a window."""
        self.scan_windows(repeat=False)

    def call_controls(self):
        if getattr(self, "calls", None) is None:
            import call_controls
            self.calls = call_controls.Calls(self.defer, self.calls_changed)
        return self.calls

    def calls_changed(self):
        if self.running:
            self.dock.redraw()
            self.dock_controller.refresh_calls()

    def poll_windows(self):
        if not self.running:
            return
        try:
            resolved, windows, names, microphone, error = self.window_results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.window_pending = False
            if error is not None:
                self.status = f"Window tracking unavailable: {error}"
                self.window_paths = None
            else:
                # Keep fresh menu titles and z-order without repainting static
                # icons and running dots on every tab change or clock tick.
                changed = resolved != self.resolved or windows != self.window_list
                def identities(items):
                    return {(w.hwnd, w.pid, w.path, w.app_id) for w in items}
                redraw = changed and (resolved != self.resolved or
                                      identities(windows) != identities(self.window_list))
                self.resolved, self.window_list = resolved, windows
                self.program_names = names
                calls_moved = self.call_controls().update(microphone, windows)
                if changed:
                    paths, apps = defaultdict(list), defaultdict(list)
                    for window in windows:
                        for alias in window_tracker.aliases(window.path):
                            paths[alias].append(window)
                        if window.app_id:
                            apps[window.app_id.casefold()].append(window)
                    self.windows_by_path, self.windows_by_app = paths, apps
                    if redraw and dock_items.open_apps_changed(self):
                        self.dock_controller.refresh_items()
                    elif redraw and (self.dock.visible or self.dock.prepared):
                        self.dock.redraw()
                    self.dock_controller.refresh_previews()
                if calls_moved:
                    self.calls_changed()
        if self.dock.prepared and self.hidden_dock_icons != len(self.dock_controller.icons):
            self.hidden_dock_icons = len(self.dock_controller.icons)
            self.dock.redraw()

    def show_windows(self, action, target):
        windows = self.app_windows(target) if action == "custom" else []
        if not windows:
            return
        menu = tk.Menu(self.root, tearoff=False)
        for window in windows:
            menu.add_command(label=window.title, command=lambda window=window: self.focus_window(window))
        try:
            menu.tk_popup(*native.cursor())
        except tk.TclError:
            if self.running:
                raise
        finally:
            if self.running:
                menu.grab_release()

    def focus_window(self, window):
        if self.cfg["on_demand"] and self.cfg["dismiss_on_launch"] and self.summoned:
            self.toggle()
        if not window_tracker.activate(window):
            self.status = "Windows could not focus this window; use the native taskbar."

    def launch(self, action, target=None, new=False):
        if action == "search":
            self.open_search()
            return
        if action == "dock_page":
            self.dock_page = target
            self.place_dock()
            return
        if action == "setup":
            self.open_settings()
            return
        if action == "custom" and not new:
            windows = self.app_windows(target)
            if len(windows) == 1:
                self.focus_window(windows[0])
                return
            if len(windows) > 1:
                self.show_windows(action, target)
                return
        try:
            platform_api.launch(action, target)
            if self.cfg["on_demand"] and self.cfg["dismiss_on_launch"] and self.summoned:
                self.toggle()
        except (OSError, ValueError) as exc:
            self.status = str(exc)
            self.open_settings()
