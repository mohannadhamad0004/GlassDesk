"""Populate dock badges from Windows and dots from tracked top-level windows."""

import atexit
from collections import Counter
import ctypes as C
from ctypes import wintypes as W
import json
import logging
import ntpath
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
from time import monotonic

import app_catalog
import dock_items
import window_tracker


LOG = logging.getLogger(__name__)
POLL_MS = 15_000
INTERACTION_INTERVAL = 0.75


def _open_listener():
    import winrt.windows.applicationmodel  # Registers the AppInfo projection.
    from winrt.runtime import ApartmentType, init_apartment, uninit_apartment
    from winrt.windows.ui.notifications import NotificationKinds
    from winrt.windows.ui.notifications.management import (
        UserNotificationListener, UserNotificationListenerAccessStatus,
    )

    init_apartment(ApartmentType.SINGLE_THREADED)
    atexit.register(uninit_apartment)
    return (UserNotificationListener.current, UserNotificationListenerAccessStatus.ALLOWED,
            NotificationKinds.TOAST)


def _watch_dock_open(desktop, refresh):
    """Observe show events even when the dock reuses a prepared frame."""
    hwnd = getattr(getattr(desktop, "dock", None), "hwnd", None)
    if not hwnd:
        return
    from window_tracker import bind

    event_show = 0x8002
    callback_type = C.WINFUNCTYPE(None, W.HANDLE, W.DWORD, W.HWND, W.LONG, W.LONG, W.DWORD, W.DWORD)
    user = C.windll.user32
    install = bind(user, "SetWinEventHook", [W.DWORD, W.DWORD, W.HMODULE, callback_type,
                                            W.DWORD, W.DWORD, W.DWORD], W.HANDLE)
    uninstall = bind(user, "UnhookWinEvent", [W.HANDLE], W.BOOL)

    @callback_type
    def shown(_hook, _event, window, object_id, child_id, _thread, _time):
        if window == hwnd and object_id == child_id == 0:
            desktop.defer(refresh, True)

    hook = install(event_show, event_show, None, shown, os.getpid(), 0, 0)
    if hook:
        # Keep the native callback alive for as long as the hook is installed.
        atexit.register(lambda callback=shown: uninstall(hook))


class _NotificationCounts:
    """Request access once and serialize asynchronous snapshots on the UI queue."""

    def __init__(self, desktop, publish, open_listener):
        self.desktop = desktop
        self.publish = publish
        self.open_listener = open_listener
        self.operation = None
        self.active = False
        self.last_started = float("-inf")
        self.toast_ids = None

    def start(self):
        if not self.desktop.running:
            return
        try:
            self.listener, self.allowed, self.toast = self.open_listener()
            self._await(self.listener.request_access_async(), self._requested)
        except (ImportError, OSError, RuntimeError) as error:
            LOG.warning("Windows notification badges unavailable: %s", error)

    def _await(self, operation, callback):
        self.operation = operation
        operation.completed = lambda result, _status: self.desktop.defer(callback, result)

    def _requested(self, operation):
        self.operation = None
        if not self.desktop.running:
            return
        try:
            status = operation.get_results()
        except (OSError, RuntimeError) as error:
            LOG.warning("Windows notification access unavailable: %s", error)
            return
        if status != self.allowed:
            LOG.warning("Windows notification badges disabled: access status %s", status.name)
            return
        self.active = True
        _watch_dock_open(self.desktop, self.refresh)
        self._poll()

    def _poll(self):
        self.refresh()
        if self.active and self.desktop.running:
            self.desktop.root.after(POLL_MS, self._poll)

    def refresh(self, interaction=False):
        if not self.active or not self.desktop.running or self.operation is not None:
            return
        now = monotonic()
        if interaction and now - self.last_started < INTERACTION_INTERVAL:
            return
        try:
            if self.listener.get_access_status() != self.allowed:
                self.active = False
                self.publish({})
                LOG.warning("Windows notification badges disabled: access revoked")
                return
            self.last_started = now
            self._await(self.listener.get_notifications_async(self.toast), self._received)
        except (OSError, RuntimeError) as error:
            self.operation = None
            LOG.warning("Windows notification snapshot unavailable: %s", error)

    def _received(self, operation):
        self.operation = None
        if not self.desktop.running:
            return
        counts = Counter()
        toast_ids = set()
        try:
            for notification in operation.get_results():
                try:
                    app_id = notification.app_info.app_user_model_id
                except (OSError, RuntimeError, AttributeError):
                    # An app can disappear before its toast is dismissed.
                    continue
                if app_id:
                    counts[app_id.casefold()] += 1
                    toast_ids.add((app_id, getattr(notification, "id", None)))
        except (OSError, RuntimeError) as error:
            LOG.warning("Windows notification snapshot unavailable: %s", error)
            return
        if self.toast_ids is not None and toast_ids - self.toast_ids:
            reveal = getattr(getattr(self.desktop, "island_controller", None), "edge_reveal", None)
            if reveal:
                reveal.notify()
        self.toast_ids = toast_ids
        self.publish(counts)


def _shell_strings(paths, format_id, property_id):
    """Read a string property from Shell parsing names on a COM worker thread."""
    import v08_native as native

    class PropertyKey(C.Structure):
        _fields_ = [("format", C.c_ubyte * 16), ("property_id", W.DWORD)]

    class Variant(C.Structure):
        _fields_ = [("kind", W.USHORT), ("reserved", W.USHORT * 3), ("value", C.c_void_p * 2)]

    # Each worker defines its own Variant type. Avoid changing the shared
    # PropVariantClear signature under another worker or the audio panel.
    ole = C.WinDLL('ole32')
    init = native.bind(ole, "CoInitializeEx", C.c_long, C.c_void_p, W.DWORD)
    uninit = native.bind(ole, "CoUninitialize", None)
    clear = native.bind(ole, "PropVariantClear", C.c_long, C.POINTER(Variant))
    get_store = native.bind(native.shell, "SHGetPropertyStoreFromParsingName", C.c_long,
                            W.LPCWSTR, C.c_void_p, W.DWORD, C.c_void_p, C.POINTER(C.c_void_p))
    iid = native._iid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99")  # IPropertyStore
    key = PropertyKey(native._iid(format_id), property_id)
    strings = {}
    if init(None, 2) < 0:  # COINIT_APARTMENTTHREADED
        return strings
    try:
        for path in paths:
            store = C.c_void_p()
            if get_store(path, None, 0, C.byref(iid), C.byref(store)) < 0 or not store:
                continue
            value = Variant()
            try:
                get_value = native.com_call(store, 5, C.c_long, C.POINTER(PropertyKey), C.POINTER(Variant))
                if get_value(store, C.byref(key), C.byref(value)) >= 0 and value.kind == 31 and value.value[0]:
                    strings[path] = C.wstring_at(value.value[0])  # VT_LPWSTR
            finally:
                clear(C.byref(value))
                native.com_call(store, 2, W.ULONG)(store)
    finally:
        uninit()
    return strings


def _shortcut_app_ids(paths):
    # PKEY_AppUserModel_ID
    ids = _shell_strings(paths, "9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3", 5)
    return {path: app_id.casefold() for path, app_id in ids.items()}


def _is_image_path(path):
    return (isinstance(path, str) and path.lower().endswith(".exe")
            and ntpath.isabs(path) and bool(ntpath.splitdrive(path)[0]))


def _package_executables(app_ids):
    """Find each requested application entry in its installed package manifest."""
    families = sorted({app_id.split("!", 1)[0] for app_id in app_ids})
    script = r"""
[Console]::InputEncoding = [Text.Encoding]::UTF8
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$families = ConvertFrom-Json ([Console]::In.ReadToEnd())
$targets = @{}
foreach ($package in Get-AppxPackage) {
    $family = $package.PackageFamilyName
    if ($family -notin $families -or !$package.InstallLocation) { continue }
    $manifest = Get-AppxPackageManifest -Package $package.PackageFullName -ErrorAction SilentlyContinue
    foreach ($app in $manifest.Package.Applications.Application) {
        if ($app.Id -and $app.Executable -like '*.exe') {
            $targets["$family!$($app.Id)"] = Join-Path $package.InstallLocation $app.Executable
        }
    }
}
ConvertTo-Json -InputObject $targets -Compress
"""
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            input=json.dumps(families).encode("utf-8"), capture_output=True, check=True,
            timeout=12, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        targets = json.loads(result.stdout.decode("utf-8-sig"))
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    if not isinstance(targets, dict):
        return {}
    return {app_id.casefold(): path for app_id, path in targets.items() if _is_image_path(path)}


def _app_executables(sources):
    if sys.platform != "win32":
        return {}
    # PKEY_Link_TargetParsingPath on the AppsFolder item.
    targets = _shell_strings(sources, "b9b4b3fc-2b51-4a42-b5d8-324146afcf25", 2)
    images = {source: path for source, path in targets.items() if _is_image_path(path)}
    missing = {source: source[len(app_catalog.APP_PREFIX):].casefold()
               for source in sources if source not in images}
    packaged = {app_id for app_id in missing.values() if "!" in app_id}
    from_packages = _package_executables(packaged) if packaged else {}
    images.update({source: from_packages[app_id] for source, app_id in missing.items()
                   if app_id in from_packages})

    # Some Win32 AppsFolder items leave the target blank but have an identified Start link.
    from_shortcuts = {}
    remaining = {app_id for source, app_id in missing.items() if source not in images}
    if remaining:
        roots = [Path(os.environ[name]) / "Microsoft/Windows/Start Menu/Programs"
                 for name in ("APPDATA", "PROGRAMDATA") if os.environ.get(name)]
        links = [entry["path"] for entry in app_catalog.discover(roots)
                 if entry["path"].lower().endswith(".lnk")]
        ids = {link: app_id for link, app_id in _shortcut_app_ids(links).items()
               if app_id in remaining}
        for link, target in window_tracker.resolve_shortcuts(ids).items():
            if _is_image_path(target):
                from_shortcuts.setdefault(ids[link], target)
    images.update({source: from_shortcuts[app_id] for source, app_id in missing.items()
                   if source not in images and app_id in from_shortcuts})
    return images


class _BadgeDecorator:
    def __init__(self, open_listener=_open_listener, shortcut_app_ids=_shortcut_app_ids,
                 app_executables=_app_executables):
        self.open_listener = open_listener
        self.shortcut_app_ids = shortcut_app_ids
        self.app_executables = app_executables
        self.notifications = None
        self.counts = {}
        self.family_counts = {}
        self.shortcuts = {}
        self.executables = {}
        self.hover = None

    def _publish(self, counts):
        if self.counts != counts:
            families = Counter()
            for app_id, count in counts.items():
                family, separator, _ = app_id.partition("!")
                if separator:
                    families[family] += count
            self.counts, self.family_counts = counts, families
            dock_items.items_changed()

    def _resolve(self, desktop, paths, cache, lookup):
        # Cache pending and missing entries so repaints do not repeat Shell lookups.
        cache.update(dict.fromkeys(paths, ""))

        def work():
            entries = lookup(paths)
            if entries:
                desktop.defer(self._resolved, cache, entries)

        Thread(target=work, name="GlassDesk dock pin identities", daemon=True).start()

    def _resolved(self, cache, entries):
        cache.update(entries)
        dock_items.items_changed()

    def __call__(self, items, desktop):
        controller = getattr(desktop, "dock_controller", None)
        builtins = getattr(controller, "builtins", {})
        sources = [(entry, dock_items._source(entry, builtins))
                   for item in items for entry in (item, *item.children)
                   if entry.kind in ("pin", "builtin", "open")]
        if not sources or not getattr(desktop, "running", False):
            return
        if self.notifications is None:
            self.notifications = _NotificationCounts(desktop, self._publish, self.open_listener)
            desktop.defer(self.notifications.start)
        hover = getattr(getattr(controller, "surface", None), "hover", None)
        if hover != self.hover:
            self.hover = hover
            if hover is not None and self.notifications.active:
                desktop.defer(self.notifications.refresh, True)

        links = tuple(dict.fromkeys(path for _, path in sources
                                    if path and path.lower().endswith(".lnk")
                                    and path not in self.shortcuts))
        if links:
            self._resolve(desktop, links, self.shortcuts, self.shortcut_app_ids)
        app_sources = tuple(dict.fromkeys(source for _, source in sources
                                          if source and app_catalog.is_app_id(source)
                                          and source not in self.executables))
        for item, source in sources:
            if not source:
                continue
            windows = desktop.app_windows(source)
            if app_catalog.is_app_id(source):
                app_id = source[len(app_catalog.APP_PREFIX):].casefold()
                if not windows and "!" not in app_id:
                    prefix = app_id + "!"
                    windows = any(entries for identity, entries in getattr(desktop, "windows_by_app", {}).items()
                                  if identity.startswith(prefix))
                if not windows and (image := self.executables.get(source)):
                    windows = desktop.app_windows(image)
            else:
                app_id = self.shortcuts.get(source, "")
                if app_id:
                    windows = desktop.app_windows(app_catalog.APP_PREFIX + app_id) or windows
                else:
                    app_ids = {window_id.casefold() for window in windows
                               if (window_id := getattr(window, "app_id", ""))}
                    if len(app_ids) == 1:
                        app_id = next(iter(app_ids))
            item.running = item.kind == "open" or bool(windows)
            item.badge = self.counts.get(app_id, self.family_counts.get(app_id))
        if app_sources:
            self._resolve(desktop, app_sources, self.executables, self.app_executables)


_decorate = _BadgeDecorator()


def windows_for(desktop, source):
    """Windows of a pin whose shortcut only names the app, once its identity is known."""
    if app_catalog.is_app_id(source):
        app_id = source[len(app_catalog.APP_PREFIX):].casefold()
        if "!" not in app_id:
            for identity, windows in getattr(desktop, "windows_by_app", {}).items():
                if windows and identity.startswith(app_id + "!"):
                    return windows
        image = _decorate.executables.get(source)
        return desktop.app_windows(image) if image else ()
    app_id = _decorate.shortcuts.get(source)
    return desktop.app_windows(app_catalog.APP_PREFIX + app_id) if app_id else ()


def register():
    """Register once from the desktop startup path, before the dock is painted."""
    if sys.platform == "win32":
        dock_items.register_decorator(_decorate)
