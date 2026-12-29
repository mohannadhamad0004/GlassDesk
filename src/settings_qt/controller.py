"""Settings and page actions exposed to Qt Quick."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns
from urllib.parse import urlsplit

from PySide6.QtCore import QObject, Property, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

import app_catalog
import dock_stacks
import updates
import v08_settings
import v08_startup
import v09_settings
import v09_taskbar

if sys.platform == "win32":
    import theme

from . import location, pages, quick_setup, windows


# The overlay palette presets, without importing its Tk entry point.
PALETTES = {
    "Midnight": ("#222c42", "#d9e6f9"),
    "Ocean": ("#153746", "#c5efec"),
    "Violet": ("#382b4a", "#e5dcfa"),
}
WORKERS = ThreadPoolExecutor(max_workers=3, thread_name_prefix="settings")
PRESET_WRITES = ThreadPoolExecutor(max_workers=1, thread_name_prefix="settings-preset")


class SettingsController(QObject):
    changed = Signal()
    errorChanged = Signal()
    monitorsChanged = Signal()
    tasksChanged = Signal()
    hotkeyChanged = Signal()

    def __init__(self, store, *, safe=False, overlay_window=0):
        super().__init__()
        self.store = store
        self.safe = safe
        self.overlay_window = overlay_window
        self.taskbar_recovery = (sys.platform == "win32"
                                 and store.path.resolve() == v09_settings.path().resolve())
        self.system_profile = not safe and self.taskbar_recovery
        self.startup_profile = self.system_profile or (
            sys.platform == "win32" and not safe and store.legacy_profile)
        self.error = ""
        self.startup = False
        self.startup_ready = False
        self.catalog = []
        self.similar = []
        self.review_snapshot = None
        self.hotkey_message = ""
        self.update_message = ""
        self.jobs = {}
        self._preset_values = None
        self._preset_save = None
        self.applying_quick_preset = False

        self.poller = QTimer(self, interval=50)
        self.poller.timeout.connect(self._poll_jobs)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.changed.emit)
        app = QGuiApplication.instance()
        app.screenAdded.connect(self.monitorsChanged.emit)
        app.screenRemoved.connect(self.monitorsChanged.emit)
        self.changed.connect(self.monitorsChanged.emit)

    @Property("QVariantMap", notify=changed)
    def values(self):
        return self.store.values if self._preset_values is None else self._preset_values

    @Property(bool, notify=changed)
    def dark(self):
        mode = self.values["appearance"]
        return mode == "Dark" or (
            mode == "System" and self.systemDark
        )

    @Property(bool, notify=changed)
    def systemDark(self):
        if sys.platform == "win32":
            return theme.mode() == "dark"
        return QGuiApplication.styleHints().colorScheme() != Qt.ColorScheme.Light

    @Property("QVariantMap", constant=True)
    def descriptions(self):
        return pages.DESCRIPTIONS

    @Property("QVariantList", constant=True)
    def quickPresets(self):
        return [{**preset, "tints": list(PALETTES[preset["values"]["theme"]]),
                 "available": not self.store.legacy_profile or not preset["values"]["match_wallpaper"]}
                for preset in quick_setup.PRESETS]

    @Property("QVariantList", constant=True)
    def quickSliders(self):
        return list(quick_setup.SLIDERS)

    @Slot(str)
    def applyQuickPreset(self, key):
        for code, preset in enumerate(quick_setup.PRESETS, start=1):
            if preset["key"] == key:
                if self.store.legacy_profile and preset["values"]["match_wallpaper"]:
                    return
                fields = preset["values"]
                self._preset_values = {**self.values, **fields}
                request = monotonic_ns() & 0x7FFFFFFF
                targets = quick_setup.preset_receivers(self.store.path, self.overlay_window)
                receivers = [hwnd for hwnd in targets if quick_setup.post_preset(hwnd, code, request)]
                self._set_error("")
                self.applying_quick_preset = True
                try:
                    self.changed.emit()
                finally:
                    self.applying_quick_preset = False

                def persist():
                    try:
                        return self.store.persist(lambda current: {**current, **fields})
                    finally:
                        for hwnd in receivers:
                            quick_setup.post_preset(hwnd, 0, request)

                self._preset_save = PRESET_WRITES.submit(persist)
                self.poller.start()
                return

    @Slot(str, int)
    def changeQuickSlider(self, key, amount):
        for slider in quick_setup.SLIDERS:
            if slider["key"] == key:
                amount = max(slider["minimum"], min(slider["maximum"], amount))
                self.change(slider["setting"], 100 - amount if key == "transparency" else amount)
                return

    @Property("QStringList", constant=True)
    def palettes(self):
        return list(PALETTES)

    @Property(str, notify=changed)
    def tint(self):
        values = self.values
        return values["tint"] or PALETTES[values["theme"]][not self.dark]

    @Property(str, notify=errorChanged)
    def saveError(self):
        return self.error

    @Property("QVariantMap", constant=True)
    def groups(self):
        groups = {key: list(rows) for key, rows in pages.GROUPS.items()}
        if self.store.legacy_profile:
            groups["island"] = [row for row in groups["island"] if row["key"] != "island_style"]
        return groups

    @Property("QStringList", notify=monitorsChanged)
    def monitors(self):
        screens = [screen.name() for screen in QGuiApplication.screens()]
        return list(dict.fromkeys(["Cursor", "Primary", *filter(None, screens), self.store.values["monitor"]]))

    @Property("QVariantMap", notify=changed)
    def widgets(self):
        return {name: pages.widget_entry(self.store.values, name) for name in v08_settings.WIDGETS}

    @Property("QStringList", constant=True)
    def widgetNames(self):
        return list(v08_settings.WIDGETS)

    @Property("QVariantMap", constant=True)
    def widgetLimits(self):
        return {axis: list(limits) for axis, limits in pages.WIDGET_LIMITS.items()}

    @Property(bool, constant=True)
    def systemProfile(self):
        return self.system_profile

    @Property(bool, constant=True)
    def startupProfile(self):
        return self.startup_profile

    @Property(bool, constant=True)
    def searchAvailable(self):
        return not self.store.legacy_profile

    @Property(bool, constant=True)
    def taskbarRecovery(self):
        return self.taskbar_recovery

    @Property(bool, constant=True)
    def overlayConnected(self):
        return bool(self.overlay_window)

    @Property(bool, notify=tasksChanged)
    def startupAvailable(self):
        return self.startup_ready and "startup" not in self.jobs

    @Property(bool, notify=tasksChanged)
    def startupEnabled(self):
        return self.startup

    @Property(bool, notify=tasksChanged)
    def locating(self):
        return "city" in self.jobs

    @Slot()
    def useLocation(self):
        if self.safe or self.store.legacy_profile or "city" in self.jobs:
            return
        initial = self.values["weather_city"], self.values["weather_city_id"]
        self._set_error("")

        def ready(result):
            code, name = result
            def set_city(current):
                if (current["weather_city"], current["weather_city_id"]) != initial:
                    return current
                return {**current, "weather_city": name, "weather_city_id": code}
            self._save(lambda: self.store.update(set_city))

        self._submit("city", location.locate, ready)

    @Property(bool, constant=True)
    def canLocate(self):
        return sys.platform == "win32" and not self.safe and not self.store.legacy_profile

    @Property(bool, notify=tasksChanged)
    def catalogBusy(self):
        return "catalog" in self.jobs

    @Property(bool, notify=tasksChanged)
    def reviewBusy(self):
        return "review" in self.jobs

    @Property(bool, notify=tasksChanged)
    def recoveryBusy(self):
        return "restore" in self.jobs or "startup" in self.jobs

    @Property("QVariantList", notify=tasksChanged)
    def similarPins(self):
        return self.similar

    @Property(int, notify=tasksChanged)
    def catalogCount(self):
        return len(self.catalog)

    @Property(str, notify=hotkeyChanged)
    def searchHotkeyMessage(self):
        return self.hotkey_message

    @Property(str, constant=True)
    def version(self):
        return updates.current()

    @Property(str, notify=tasksChanged)
    def updateMessage(self):
        return self.update_message

    @Property(bool, notify=tasksChanged)
    def updateBusy(self):
        return "update" in self.jobs

    @Slot()
    def checkUpdates(self):
        def work():
            try:
                return updates.check()
            except (OSError, ValueError):
                return "GitHub could not be reached. Try again later."

        self._submit("update", work, lambda message: setattr(self, "update_message", message))

    @Slot()
    def openProjectPage(self):
        QDesktopServices.openUrl(QUrl(updates.PROJECT + "/releases"))

    @Slot(str, str, result=str)
    def optionLabel(self, key, value):
        return pages.option_label(key, value)

    def _set_error(self, message):
        self.error = message
        self.errorChanged.emit()

    def _save(self, operation):
        # An ordinary edit must see all presets selected before it.
        self._finish_presets(wait=True)
        old_hotkey = self.store.values["search_hotkey"]
        try:
            operation()
        except (OSError, ValueError) as exc:
            self._set_error(str(exc))
            self.changed.emit()
            return False
        self._set_error("")
        self.changed.emit()
        if self.store.values["search_hotkey"] != old_hotkey:
            self.checkSearchHotkey()
        return True

    @Slot(str, "QVariant")
    def change(self, key, value):
        self._save(lambda: self.store.change(key, value))

    @Slot(str)
    def setGlass(self, mode):
        """Give the dock, island and widgets the same material in one save."""
        keys = ("dock_glass", "island_glass", "widget_glass")
        self._save(lambda: self.store.update(lambda values: {**values, **dict.fromkeys(keys, mode)}))

    @Slot()
    def reload(self):
        if self._preset_save is not None:
            return
        values = self.store.read()
        if values != self.store.values:
            hotkey_changed = values["search_hotkey"] != self.store.values["search_hotkey"]
            self.store.values = values
            self.changed.emit()
            if hotkey_changed:
                self.checkSearchHotkey()

    @Slot(str, bool)
    def showWidget(self, name, shown):
        self._edit_widget(name, {"show": shown})

    @Slot(str, int, int, result=bool)
    def sizeWidget(self, name, width, height):
        for axis, amount in (("width", width), ("height", height)):
            low, high = pages.WIDGET_LIMITS[axis]
            if not low <= amount <= high:
                self._set_error(f"Choose a {axis} from {low} to {high} DIPs.")
                return False
        return self._edit_widget(name, {"w": width, "h": height})

    def _edit_widget(self, name, fields):
        def edit(current):
            if name not in v08_settings.WIDGETS:
                raise ValueError("Unknown widget.")
            current["widget_layout"].setdefault(name, {}).update(fields)
            return current

        return self._save(lambda: self.store.update(edit))

    @Slot()
    def resetWidgetPositions(self):
        def edit(current):
            current["widget_layout"] = {
                name: {"show": pages.widget_entry(current, name)["show"]}
                for name in v08_settings.WIDGETS
            }
            return current

        self._save(lambda: self.store.update(edit))

    @Slot()
    def resetAppearance(self):
        defaults = v09_settings.normalize({})
        self._save(lambda: self.store.update(
            lambda current: {**current, **{key: defaults[key] for key in pages.APPEARANCE_KEYS}}))

    @Slot()
    def resetAll(self):
        if self._save(lambda: self.store.update(lambda _: {})) and self.startup_profile:
            self.setStartup(False)

    def _submit(self, name, work, ready):
        if name not in self.jobs:
            self.jobs[name] = (WORKERS.submit(work), ready)
            self.poller.start()
            self.tasksChanged.emit()

    def _poll_jobs(self):
        self._finish_presets()
        for name, (job, ready) in list(self.jobs.items()):
            if job.done():
                del self.jobs[name]
                try:
                    result = job.result()
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    self._set_error(str(exc))
                else:
                    ready(result)
                self.tasksChanged.emit()
        if not self.jobs and self._preset_save is None:
            self.poller.stop()

    def _finish_presets(self, *, wait=False):
        job = self._preset_save
        if job is None or (not wait and not job.done()):
            return
        preview = self._preset_values
        old_hotkey = self.store.values["search_hotkey"]
        error = ""
        try:
            values = job.result()
        except (OSError, ValueError) as exc:
            # A previous queued card may have saved successfully.
            values = self.store.read()
            error = str(exc)
        self.store.values = values
        self._preset_save = None
        self._preset_values = None
        self._set_error(error)
        if values != preview:
            self.changed.emit()
        if values["search_hotkey"] != old_hotkey:
            self.checkSearchHotkey()

    @Slot(QUrl, bool)
    def transferSettings(self, url, exporting):
        if url.isLocalFile():
            self._save(lambda: self.store.transfer(Path(url.toLocalFile()), exporting))

    @Slot()
    def loadStartup(self):
        if self.startup_profile and not self.startup_ready:
            self._startup("read")

    @Slot(bool)
    def setStartup(self, enabled):
        if self.startup_profile:
            self._startup("enable" if enabled else "disable")

    def _startup(self, mode):
        def ready(result):
            if mode != "read":
                windows.broadcast_settings_changed()
            self.startup = result
            self.startup_ready = True
            self._set_error("")

        edition = "08" if self.store.legacy_profile else "09"
        self._submit("startup", lambda: v08_startup.shortcut(mode, edition=edition), ready)

    @Slot()
    def restoreTaskbar(self):
        if self.taskbar_recovery and self._save(
                lambda: self.store.change("taskbar_mode", v09_taskbar.DEFAULT)):
            self._submit("restore", v09_taskbar.restore_now, lambda _: self._set_error(""))

    @Slot()
    def toggleOverlays(self):
        self._run_overlay_action(windows.TOGGLE_OVERLAYS)

    @Slot()
    def exitOverlays(self):
        self._run_overlay_action(windows.EXIT_GLASSDESK)

    def _run_overlay_action(self, action):
        if not windows.overlay_action(self.overlay_window, action):
            self._set_error("The GlassDesk overlay process could not be reached.")

    @Slot()
    def checkSearchHotkey(self):
        key = self.store.values["search_hotkey"]
        collision = (not self.safe and v09_settings.SEARCH_HOTKEYS[key] is not None
                     and self.store.search_hotkey_collision())
        message = (
            f"{key} is in use. Use the dock search button or tray menu, or choose a different shortcut."
            if collision else ""
        )
        if message != self.hotkey_message:
            self.hotkey_message = message
            self.hotkeyChanged.emit()

    def _edit_pins(self, operation):
        def edit(current):
            operation(current)
            return current

        return self._save(lambda: self.store.update(edit))

    def _add_pins(self, items):
        def edit(current):
            for item in items:
                app_catalog.add_pin(current["shortcuts"], item)

        return self._edit_pins(edit)

    @Slot(str, result=bool)
    def addFile(self, path):
        try:
            item = pages.file_pin(path.strip())
        except ValueError as exc:
            self._set_error(str(exc))
            return False
        return self._add_pins([item])

    @Slot(str, result=bool)
    def isWebLink(self, path):
        return app_catalog.is_web_link(path)

    @Slot(str, result=bool)
    def addWebsite(self, address):
        address = address.strip()
        if not app_catalog.is_web_link(address):
            self._set_error("Enter a valid website address beginning with http:// or https://.")
            return False
        name = "Microsoft Store" if urlsplit(address).scheme == "ms-windows-store" else urlsplit(address).hostname
        return self._add_pins([{"name": name, "path": address}])

    @Slot()
    def loadCatalog(self):
        self._submit("catalog", app_catalog.discover, lambda result: setattr(self, "catalog", result))

    @Slot(str, result="QVariantList")
    def searchCatalog(self, query):
        return app_catalog.search(self.catalog, query)

    @Slot("QStringList", result=bool)
    def addCatalogPins(self, paths):
        selected = set(paths)
        return self._add_pins([item for item in self.catalog if item["path"] in selected])

    @Slot(str, int)
    def movePin(self, path, delta):
        if delta in (-1, 1):
            self.moveDockItem(dock_stacks.pin_id(path), delta)

    @Slot(str)
    def removePin(self, path):
        self._edit_pins(lambda current: dock_stacks.forget_pins(current, [path]))

    @Property(bool, constant=True)
    def stacksSupported(self):
        return not self.store.legacy_profile

    @Property("QVariantList", notify=changed)
    def dockLayout(self):
        def describe(item):
            return dict(id=item.id, kind=item.kind, name=item.label, path=item.icon_path or "",
                        stackId=item.action[1] if item.kind == "stack" else "",
                        members=[describe(member) for member in item.children])

        return [describe(item) for item in dock_stacks.layout(self.store.values)]

    @Slot(str, "QStringList", result=str)
    def createStack(self, name, paths):
        if not self.stacksSupported:
            return ""
        stack_id = ""

        def create(current):
            nonlocal stack_id
            stack_id = dock_stacks.create(current, name, paths)

        return stack_id if self._edit_pins(create) else ""

    @Slot(str, str, result=bool)
    def renameStack(self, stack_id, name):
        return self._edit_pins(lambda current: dock_stacks.rename(current, stack_id, name))

    @Slot(str, result=bool)
    def deleteStack(self, stack_id):
        return self._edit_pins(lambda current: dock_stacks.delete(current, stack_id))

    @Slot(str, int)
    def moveDockItem(self, item_id, delta):
        if delta in (-1, 1):
            self._edit_pins(lambda current: dock_stacks.move_item(current, item_id, delta))

    @Slot(str, str, int)
    def moveStackMember(self, stack_id, path, delta):
        if delta in (-1, 1):
            self._edit_pins(lambda current: dock_stacks.move_member(current, stack_id, path, delta))

    @Slot(str, str, bool)
    def setStackMember(self, stack_id, path, included):
        edit = dock_stacks.add_member if included else dock_stacks.remove_member
        self._edit_pins(lambda current: edit(current, stack_id, path))

    @Slot()
    def reviewPins(self):
        if "review" in self.jobs:
            return
        self.reload()
        self.similar = []
        values = self.store.values
        snapshot = (values["shortcuts"], values["builtins"])

        def ready(result):
            self.review_snapshot = snapshot
            self.similar = result

        self._submit("review", lambda: pages.similar_pins(*snapshot), ready)

    @Slot("QStringList", result=bool)
    def removeSimilarPins(self, paths):
        selected = set(paths) - {""}

        def remove(current):
            if (current["shortcuts"], current["builtins"]) != self.review_snapshot:
                raise ValueError("The dock pins changed. Reopen the review before removing pins.")
            allowed = {pin["path"] for group in self.similar for pin in group}
            if not selected <= allowed:
                raise ValueError("Select pins from the review list.")
            if any(all(pin["path"] in selected for pin in group) for group in self.similar):
                raise ValueError("Keep at least one entry for each application.")
            dock_stacks.forget_pins(current, selected)

        return self._edit_pins(remove)
