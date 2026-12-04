"""Observe live QML draw items and drive the Settings recovery controls."""

import argparse
import json
import os
from pathlib import Path
import sys


SETTINGS_PAGES = ("appearancePage", "dockPage", "widgetPage", "clockPage", "startupPage", "searchPage")


def visit(item):
    yield item
    for child in item.childItems():
        yield from visit(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path)
    parser.add_argument("state", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--recover", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.worktree / "src"))

    from PySide6.QtCore import QObject, QPointF, Qt, QTimer
    from settings_qt import __main__ as entry

    create = entry.create_window

    def observe(*values, **kwargs):
        engine, window = create(*values, **kwargs)
        phase = 0
        last_state = None

        def sample():
            nonlocal phase, last_state
            items = list(visit(window.contentItem()))
            by_name = {item.objectName(): item for item in items if item.objectName()}
            request = args.state.with_suffix(".page")
            if request.is_file():
                page = int(request.read_text(encoding="ascii"))
                request.unlink()
                if tab := by_name.get(f"page_{page}"):
                    if tab.isVisible() and tab.isEnabled():
                        tab.clicked.emit()
                return
            focus_request = args.state.with_suffix(".focus")
            if focus_request.is_file():
                name = focus_request.read_text(encoding="ascii")
                focus_request.unlink()
                if name in ("clock_seconds", "clock_format") and (control := by_name.get(name)):
                    control.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                return
            if args.recover:
                names = ("page_4", "resetAppearance", "resetAppearanceDialogConfirm")
                if phase < len(names) and (item := by_name.get(names[phase])) is not None and item.isVisible():
                    item.clicked.emit()
                    phase += 1

            scale = window.devicePixelRatio()

            def bounds(item, width, height):
                point = item.mapToScene(QPointF())
                return [round(value * scale) for value in (point.x(), point.y(), width, height)]

            def unclipped(item):
                x, y, w, h = bounds(item, item.width(), item.height())
                if x < 0 or y < 0 or x + w > round(window.width() * scale) or y + h > round(window.height() * scale):
                    return False
                ancestor = item.parentItem()
                while ancestor is not None:
                    if ancestor.clip():
                        left, top, width, height = bounds(ancestor, ancestor.width(), ancestor.height())
                        if x < left or y < top or x + w > left + width or y + h > top + height:
                            return False
                    ancestor = ancestor.parentItem()
                return True

            icons, controls, lines = [], [], []
            for item in items:
                if (not item.isVisible() or not item.opacity() or min(item.width(), item.height()) < 4
                        or not unclipped(item)):
                    continue
                kind = item.metaObject().className()
                if kind.startswith("FluentIcon"):
                    font = item.property("font")
                    size = font.pixelSize() * scale
                    box = bounds(item, item.width(), item.height())
                    # A glyph placed in a centered caption button uses the
                    # item's alignment, while normal row icons use implicit size.
                    x, y, w, h = box
                    icons.append(("glyph", x + max(0, round((w - size) / 2)),
                                  y + max(0, round((h - size) / 2)), round(size), round(size),
                                  item.property("text"), round(size)))
                elif kind.startswith("ControlFrame"):
                    color = item.property("color")
                    if color.alpha() > 0:
                        controls.append([*bounds(item, item.width(), item.height()), item.property("radius")])
                elif kind.startswith(("QQuickText", "Label")):
                    value = item.property("text")
                    font = item.property("font")
                    if value and font and font.pixelSize() > 0 and "\n" not in value:
                        ink_width = min(item.width(), item.property("contentWidth") or item.width())
                        lines.append([*bounds(item, ink_width, item.height()), value,
                                      round(font.pixelSize() * scale), int(font.weight())])
            page = int(window.property("pageIndex"))
            ready = SETTINGS_PAGES[page] in by_name
            visible_pages = [i for i in range(len(SETTINGS_PAGES))
                             if (tab := by_name.get(f"page_{i}")) is not None and tab.isVisible() and tab.isEnabled()]
            clock_controls = {}
            for name in ("clock_seconds", "clock_format"):
                if (control := by_name.get(name)) is not None:
                    clock_controls[name] = {
                        "visible": bool(control.property("visible")),
                        "bounds": bounds(control, control.width(), control.height()),
                        "visual_focus": bool(control.property("visualFocus")),
                    }
            if (combo := by_name.get("clock_format")) is not None:
                popup = combo.findChild(QObject, "clock_formatPopup")
                if popup is not None:
                    clock_controls["clock_formatPopup"] = {"visible": bool(popup.property("visible"))}
            state = {str(int(window.winId())): {"scale": scale, "icons": icons, "lines": lines,
                                               "page": page, "page_ready": ready,
                                               "visible_pages": visible_pages, "controls": [row[:4] for row in controls],
                                               "control_geometry": controls,
                                               "clock_controls": clock_controls,
                                               "recovery_actions": phase}}
            if state == last_state:
                return
            temporary = args.state.with_suffix(".tmp")
            temporary.write_text(json.dumps(state), encoding="utf-8")
            try:
                os.replace(temporary, args.state)
            except PermissionError:
                return
            last_state = state

        timer = QTimer(engine, interval=75)
        timer.timeout.connect(sample)
        timer.start()
        return engine, window

    entry.create_window = observe
    sys.argv = [str(entry.__file__), "--settings", str(args.profile)]
    return entry.main()


if __name__ == "__main__":
    sys.exit(main())
