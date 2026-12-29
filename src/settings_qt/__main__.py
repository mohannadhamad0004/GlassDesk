"""Launch with python -m settings_qt from src or with src on PYTHONPATH."""

import argparse
import json
from pathlib import Path
import sys

from .windows import (SETTINGS_PAGES, apply_mica, enable_per_monitor_v2, overlay_window_exists,
                      register_settings_window, take_settings_navigation)


HERE = Path(__file__).resolve().parent


def create_window(app, location=None, *, safe=False, overlay_window=0):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtQuickControls2 import QQuickStyle

    from .controller import SettingsController
    from .icons import ShellIconProvider
    from .preview import GlassPreview
    from .store import SettingsStore

    with (HERE.parents[1] / "contracts" / "tokens.json").open(encoding="utf-8") as source:
        tokens = json.load(source)
    families = QFontDatabase.families()
    preferred = tokens["type"]["family"]
    fallback = tokens["type"]["fallback"]
    typeface = next((name for name in (preferred, f"{preferred} Text", fallback)
                     if name in families), app.font().family())
    icons = tokens["type"]["icon_family"]
    icon_face = icons if icons in families else tokens["type"]["icon_fallback"]

    QQuickStyle.setStyle("Basic")
    QQuickWindow.setDefaultAlphaBuffer(True)
    qmlRegisterType(GlassPreview, "GlassDesk.Settings", 1, 0, "GlassPreview")
    controller = SettingsController(SettingsStore(location), safe=safe, overlay_window=overlay_window)
    engine = QQmlApplicationEngine(app)
    engine.addImageProvider("shellicon", ShellIconProvider())
    context = engine.rootContext()
    context.setContextProperty("design", tokens)
    context.setContextProperty("typeface", typeface)
    context.setContextProperty("iconFace", icon_face)
    context.setContextProperty("preferences", controller)
    controller.setParent(engine)
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "SettingsWindow.qml")))
    if not engine.rootObjects():
        raise RuntimeError("The GlassDesk settings window could not be loaded.")
    window = engine.rootObjects()[0]
    # Request an alpha-capable surface before winId() creates the HWND.
    surface_format = window.format()
    surface_format.setAlphaBufferSize(8)
    window.setFormat(surface_format)
    window.activeChanged.connect(lambda: window.isActive() and controller.reload())

    if app.platformName() == "windows":
        from .titlebar import install_caption, toggle_native_maximized

        window.nativeMaximizeRequested.connect(lambda: toggle_native_maximized(int(window.winId())))

        mica_tone = None

        def sync_backdrop(*_, force=False):
            nonlocal mica_tone
            hwnd = int(window.winId())
            dark = controller.dark
            if not force and mica_tone == (hwnd, dark):
                return
            if controller.applying_quick_preset and mica_tone and mica_tone[0] == hwnd:
                mica = apply_mica(hwnd, tokens["glass"]["settings_backdrop"], dark, refresh_tone=True)
            else:
                window.setProperty("nativeCaption", install_caption(window, hwnd))
                mica = apply_mica(hwnd, tokens["glass"]["settings_backdrop"], dark)
            window.setProperty("mica", mica)
            mica_tone = (hwnd, dark) if mica else None

        sync_backdrop()
        window.visibleChanged.connect(lambda *_: sync_backdrop(force=True))
        controller.changed.connect(sync_backdrop)
    return engine, window


def parse_args():
    parser = argparse.ArgumentParser(description="Open GlassDesk Settings.")
    parser.add_argument("--settings", type=Path, help="Path to a v0.9 settings JSON file.")
    parser.add_argument("--safe", action="store_true", help="Disable system-profile integration.")
    parser.add_argument("--overlay-window", type=int, default=0, help="GlassDesk recovery window handle.")
    parser.add_argument("--page", choices=SETTINGS_PAGES)
    parser.add_argument("--section", choices=("pins",))
    parser.add_argument("--review", action="store_true", help="Review similar pins.")
    options = parser.parse_args()
    if (options.section and options.page != "dock") or (options.review and not options.section):
        parser.error("Pin navigation requires --page dock --section pins.")
    return options


def navigate(window, page, section=None, review=False):
    if section == "pins":
        window.openPins(review)
    elif page:
        window.openPage(page)


def main():
    options = parse_args()

    enable_per_monitor_v2()
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("GlassDesk Settings")
    icon = HERE.parent / "assets" / "glassdesk.ico"
    if icon.is_file():
        from PySide6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(icon)))
    engine, window = create_window(app, options.settings, safe=options.safe,
                                   overlay_window=options.overlay_window)
    navigate(window, options.page, options.section, options.review)
    if options.overlay_window and sys.platform == "win32":
        if app.platformName() == "windows":
            register_settings_window(options.overlay_window, int(window.winId()))

        def poll_owner():
            if not overlay_window_exists(options.overlay_window):
                app.quit()
                return
            request = take_settings_navigation(options.overlay_window)
            if request is not None:
                navigate(window, **request)

        owner_timer = QTimer(app, interval=150)
        owner_timer.timeout.connect(poll_owner)
        owner_timer.start()
        poll_owner()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
