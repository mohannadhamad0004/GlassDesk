"""Run a visible v3 workload from the QA observer's UI thread."""

import json


def service(desktop, state):
    request = state.with_suffix(".workload")
    reply, pending = (state.with_suffix(ext) for ext in (".reply", ".pending"))
    if pending.exists():
        try:
            pending.replace(reply)
        except PermissionError:
            pass  # The reader may briefly hold the previous reply open.
        return
    try:
        action, argument = json.loads(request.read_text(encoding="utf-8"))
        request.unlink()
    except (FileNotFoundError, PermissionError):
        return
    try:
        result = exercise(desktop, action, argument)
    except (OSError, RuntimeError, KeyError, StopIteration) as error:
        result = {"error": str(error) or type(error).__name__}
    pending.write_text(json.dumps(result), encoding="utf-8")
    try:
        pending.replace(reply)
    except PermissionError:
        pass


def exercise(desktop, action, argument):
    host = desktop.island_controller
    if action in ("toggles", "levels", "shelf"):
        host.show(action)
        panel = host._panels[action]
        if host.current() != action:
            raise RuntimeError(f"Island selected {host.current()} instead of {action}")
        if action == "shelf":
            panel.drop(host, [argument])
            if argument not in panel.paths:
                raise RuntimeError("Shelf did not retain the fixture reference")
    elif action == "dismiss":
        if argument == "shelf":
            panel = host._panels[argument]
            panel.clear(host)
            if panel.paths or panel.store.load():
                raise RuntimeError("Shelf clear left references")
        host.hide(argument)
    elif action == "stack":
        dock = desktop.dock_controller
        hit = next(hit for hit in dock.surface.hits
                   if getattr(dock.painted_items.get(hit[6]), "kind", None) == "stack")
        hit[4]()
    elif action == "stack-bounds":
        fan = getattr(desktop.dock_controller, "stack_fan", None)
        boxes = [tile.position for tile, _ in fan.tiles if tile.visible] if fan else []
        if not boxes:
            raise RuntimeError("The stack fan had no visible tiles")
        return {"bounds": [min(x for x, y, w, h in boxes), min(y for x, y, w, h in boxes),
                           max(x + w for x, y, w, h in boxes), max(y + h for x, y, w, h in boxes)]}
    elif action == "close-stack":
        if fan := getattr(desktop.dock_controller, "stack_fan", None):
            fan.close()
    elif action == "badge":
        item = next(item for item in desktop.dock_controller.painted_items.values()
                    if item.label == "WhatsApp")
        return {"badge": item.badge, "running": item.running}
    elif action == "settings":
        desktop.open_settings()
    else:
        raise ValueError(f"Unknown workload action {action}")
    return {"action": action}
