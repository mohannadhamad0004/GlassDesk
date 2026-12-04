"""Observe an overlay process's painted body bounds without changing its rendering."""

import argparse
from hashlib import blake2b
import json
import os
from pathlib import Path
import runpy
import sys
from struct import pack
from zlib import compress


def project_box(offset, size, visuals):
    x, y = offset[0], offset[1]
    width, height = size[0], size[1]
    for visual in visuals:
        cx, cy, _ = visual.center_point
        sx, sy, _ = visual.scale
        ox, oy, _ = visual.offset
        x, y = cx + (x - cx) * sx + ox, cy + (y - cy) * sy + oy
        width, height = width * sx, height * sy
    return [x, y, width, height]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path)
    parser.add_argument("geometry", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--show-settings", action="store_true")
    parser.add_argument("--menu-log", type=Path)
    parser.add_argument("--safe", action="store_true")
    parser.add_argument("--review", action="store_true")
    parser.add_argument("--scene", type=Path)
    parser.add_argument("--media-art", type=Path)
    parser.add_argument("--positions-only", action="store_true")
    parser.add_argument("--soak-events", type=Path)
    args = parser.parse_args()
    source = args.worktree / "src"
    sys.path.insert(0, str(source))
    import v08
    import v08_native as native
    import v08_dock as dock
    import v08_island as island
    import v08_media as media
    import v09_search as search
    import v08_widgets as widgets

    widget_text = widgets._widget_text

    def observe_widget_text(canvas, bounds, value, size, weight, role, **kwargs):
        if hasattr(canvas, "qa_type") and value and min(bounds[2:]) > 0:
            if kwargs.get("icon"):
                canvas.qa_glyph(bounds, value, size, kwargs.get("center", False))
            else:
                canvas.qa_line(bounds, value, size, weight)
                if args.review:
                    _, alpha = kwargs.get("ink") or widgets._ink(role)
                    canvas.qa_type.append(dict(value=value, size=size, weight=weight, role=role,
                                               alpha=alpha / 255, tabular=kwargs.get("tabular", False)))
        return widget_text(canvas, bounds, value, size, weight, role, **kwargs)

    widgets._widget_text = island._widget_text = search._widget_text = observe_widget_text

    dock_text = dock.paint_text

    def observe_dock_text(canvas, bounds, value, role, color, center=False, icon=False, size=None):
        if hasattr(canvas, "qa_type") and value and min(bounds[2:]) > 0:
            style = dock.TYPE[role]
            actual_size = style["size"] if size is None else size
            if icon:
                canvas.qa_glyph(bounds, value, actual_size, center)
            else:
                canvas.qa_line(bounds, value, actual_size, style["weight"])
                if args.review:
                    _, alpha = dock.token_color(color)
                    canvas.qa_type.append(dict(value=value, size=actual_size, weight=style["weight"], role=role,
                                               alpha=alpha / 255, tabular=False))
        return dock_text(canvas, bounds, value, role, color, center, icon, size)

    dock.paint_text = observe_dock_text

    if args.media_art:
        artwork = args.media_art.read_bytes()

        def media_fixture(session):
            if session.closed or session.playback.session:
                return
            session.playback = media.Playback(available=True, session=True, title="Blue Hour",
                                              artist="Juniper Vale", position=30, duration=120,
                                              previous=True, toggle=True, next=True,
                                              seek=bool(args.soak_events))
            session.art.close()
            session.art = native.Artwork(artwork)
            session.changed()

        media.Media.refresh = media_fixture
        if args.soak_events:
            def fixture_request(session, verb):
                with args.soak_events.open("a", encoding="utf-8") as destination:
                    destination.write(verb + "\n")

            media.Media.request = fixture_request

    if args.scene:
        from time import perf_counter

        place = native.Surface.place

        transform = native.Surface.transform

        def publish_scene(surface):
            if surface.title != "GlassDesk Clock" or not surface.position:
                return
            boxes = []
            if surface.target:
                rect = native.W.RECT()
                if native.bind(native.user, "GetWindowRect", native.BOOL, native.P,
                               native.RECT)(surface.hwnd, native.C.byref(rect)):
                    def box(offset, size):
                        bounds = project_box(offset, size, (surface.interaction, surface.root_visual))
                        bounds[0] += rect.left
                        bounds[1] += rect.top
                        return bounds

                    card = surface.card
                    def offset(parent, child):
                        return [a + b for a, b in zip(parent, child)]

                    face_offset = offset(card.offset, surface.face.offset)
                    x, y, width, height = surface.position
                    boxes = [box((x - rect.left, y - rect.top), (width, height)), box(card.offset, card.size),
                             box(face_offset, surface.face.size),
                             box(face_offset, surface.texture.size or (0, 0)),
                             *(box(caster.offset, caster.size) for caster, _, _ in surface.casters)]
            with args.scene.open("a", encoding="utf-8") as file:
                file.write(json.dumps([perf_counter(), boxes]) + "\n")

        def observe_place(surface, *values, **kwargs):
            place(surface, *values, **kwargs)
            publish_scene(surface)

        def observe_transform(surface, *values, **kwargs):
            transform(surface, *values, **kwargs)
            publish_scene(surface)

        native.Surface.place = observe_place
        native.Surface.transform = observe_transform

    if args.menu_log:
        import tkinter as tk

        opened_menu = None

        def menu_items(menu):
            items = []
            for index in range((menu.index("end") if menu.index("end") is not None else -1) + 1):
                kind = menu.type(index)
                if kind not in ("command", "checkbutton", "radiobutton", "cascade"):
                    continue
                item = {"index": index, "label": menu.entrycget(index, "label"),
                        "enabled": menu.entrycget(index, "state") != "disabled"}
                if kind == "cascade":
                    item["children"] = menu_items(menu.nametowidget(menu.entrycget(index, "menu")))
                items.append(item)
            return items

        popup = tk.Menu.tk_popup

        def observe_popup(menu, *values, **kwargs):
            nonlocal opened_menu
            opened_menu = menu
            frame = sys._getframe(1)
            source = ("tray" if frame.f_globals.get("__name__") in {"desktop_tray", "v08"} else
                      "widget" if frame.f_back.f_globals.get("__name__") == "v08_widgets" else "dock")
            with args.menu_log.open("a", encoding="utf-8") as destination:
                destination.write(json.dumps({"source": source, "items": menu_items(menu)}) + "\n")
            return popup(menu, *values, **kwargs)

        tk.Menu.tk_popup = observe_popup

    source_root = args.geometry.with_suffix(".icon-sources")

    def icon_source(handle):
        source = getattr(getattr(handle, "bitmap", None), "source", None)
        if source is None:
            return None
        pixels, width, height = source
        header = pack("<II", width, height)
        digest = blake2b(header, digest_size=12)
        digest.update(pixels)
        key = digest.hexdigest()
        path = source_root / f"{key}.bgra.z"
        if not path.is_file():
            source_root.mkdir(exist_ok=True)
            path.write_bytes(compress(header + pixels))
        return key

    # Record the actual glyph values and draw bounds without changing the canvas.
    make_surface = native.Surface.__init__

    def observe_surface(surface, title, render, *values, **kwargs):
        def observe(current, canvas):
            icons, lines = [], []
            draw_text, shell_icon = canvas.text, canvas._shell_icon

            def glyph(bounds, value, size, center):
                x, y, w, h = map(canvas.px, bounds)
                em = canvas.px(size)
                icons.append(("glyph", x + (w - em) // 2 if center else x,
                              y + (h - em) // 2, em, em, value, em))

            def line(bounds, value, size, weight):
                if value and min(bounds[2:]) > 0:
                    lines.append((*map(canvas.px, bounds), str(value), canvas.px(size), weight))

            def text(x, y, w, h, value, size, color, weight=400, center=False, icon=False):
                if icon:
                    glyph((x, y, w, h), value, size, center)
                else:
                    line((x, y, w, h), value, size, weight)
                return draw_text(x, y, w, h, value, size, color, weight, center, icon)

            def shell(x, y, size, handle):
                icons.append(("shell", *map(canvas.px, (x, y, size, size)), None,
                              canvas.px(size), icon_source(handle)))
                return shell_icon(x, y, size, handle)

            canvas.text, canvas._shell_icon = text, shell
            canvas.qa_type, canvas.qa_glyph, canvas.qa_line = [], glyph, line
            try:
                render(current, canvas)
                current.qa_icons = list(dict.fromkeys(icons))
                current.qa_lines = list(dict.fromkeys(lines))
                if args.review:
                    current.qa_type = canvas.qa_type
                    native.bind(native.gdiplus, "GdipFlush", native.I, native.P, native.I)(canvas.graphics, 1)
                    from PIL import Image
                    w, h = current.card_pixels[0]
                    alpha = Image.frombytes("RGBA", (w, h), bytes(canvas.pixels), "raw", "BGRA").getchannel("A")
                    current.qa_ink = alpha.point(lambda value: 255 if value >= 16 else 0).getbbox()
                    path = args.geometry.with_suffix(f".ink-{current.hwnd}.png")
                    temporary = path.with_suffix(".tmp")
                    alpha.save(temporary, format="PNG")
                    try:
                        os.replace(temporary, path)
                    except PermissionError:
                        pass
            finally:
                canvas.text, canvas._shell_icon = draw_text, shell
                del canvas.qa_type, canvas.qa_glyph, canvas.qa_line

        make_surface(surface, title, observe, *values, **kwargs)

    if not args.positions_only:
        native.Surface.__init__ = observe_surface

    native_desktop = v08.Desktop

    class ObservedDesktop(native_desktop):
        def __init__(self, root, *values):
            super().__init__(root, *values)
            self.last_update = None
            self.publish_geometry()
            if args.show_settings:
                root.after_idle(self.keep_settings_visible)

        def keep_settings_visible(self):
            # Place this test-owned Tk window above the nonactivating reference
            # plate from its own toolkit thread, without taking input focus.
            if (prefs := getattr(self, "prefs", None)) and prefs.winfo_exists():
                prefs.attributes("-topmost", True)

        def publish_geometry(self):
            if args.menu_log:
                selection = args.menu_log.with_suffix(".selection")
                if opened_menu is not None and selection.is_file():
                    indexes = json.loads(selection.read_text(encoding="utf-8"))
                    selection.unlink()
                    menu = opened_menu
                    for index in indexes[:-1]:
                        menu = menu.nametowidget(menu.entrycget(index, "menu"))
                    if menu.winfo_exists():
                        menu.invoke(indexes[-1])
            show_search = args.geometry.with_suffix(".show-search")
            if show_search.is_file():
                show_search.unlink()
                if self.search_panel and not self.search_panel.surface.visible:
                    self.open_search()
            next_page = args.geometry.with_suffix(".next-search")
            if next_page.is_file():
                next_page.unlink()
                panel = self.search_panel
                if panel and panel.surface.visible:
                    last = panel.offset + 2 * panel.page_size - 1
                    panel.navigate(last - panel.selected)
            expand = args.geometry.with_suffix(".expand-island")
            if expand.is_file():
                expand.unlink()
                if not self.island_controller.expanded:
                    self.island_controller.toggle()
            current = {
                str(surface.hwnd): {"position": list(surface.position), "scale": surface.scale,
                                    "backdrop": surface.backdrop,
                                    "geometry_radius_px": [*surface.geometry.corner_radius]
                                    if surface.target else None,
                                    "requested_radius_dip": surface.radius,
                                    "type": getattr(surface, "qa_type", []),
                                    "ink": getattr(surface, "qa_ink", None),
                                    "widget_snap": self.cfg.get("widget_snap"),
                                    "icons": getattr(surface, "qa_icons", []),
                                    "lines": getattr(surface, "qa_lines", []),
                                    "hits": [[*hit[:4], hit[6], bool(hit[4])] for hit in surface.hits]
                                    if surface.role != "search" else []}
                for surface in self.surfaces if surface.visible and surface.position
            }
            if args.media_art and (row := current.get(str(self.island.hwnd))):
                row["artwork"] = bool(self.island_controller.media.art.image)
            if self.search_panel and (search := current.get(str(self.search_panel.surface.hwnd))):
                panel = self.search_panel
                search.update(result_count=len(panel.results), offset=panel.offset,
                              busy=bool(panel.loading or panel.icon_jobs))
            if args.soak_events:
                panel = self.search_panel
                for surface in self.surfaces:
                    row = current.get(str(surface.hwnd))
                    if row is None:
                        continue
                    row.update(hover=repr(surface.hover),
                               targets=[[*hit[:4], repr(hit[-1])] for hit in surface.hits])
                if panel and (row := current.get(str(panel.surface.hwnd))):
                    row.update(query=panel.query, edit=panel.edit, row_hover=bool(panel.row_motion))
            if current != self.last_update:
                temporary = args.geometry.with_suffix(".tmp")
                temporary.write_text(json.dumps(current), encoding="utf-8")
                try:
                    os.replace(temporary, args.geometry)
                except PermissionError:
                    pass  # Retry if the reader briefly holds the previous file open.
                else:
                    self.last_update = current
            self.root.after(75, self.publish_geometry)

    # The startup function owns the factory, including when v08 re-exports it.
    v08.main.__globals__["Desktop"] = ObservedDesktop
    entry = source / "v11.py"
    sys.argv = [str(entry), "--settings", str(args.profile),
                *(["--show-settings"] if args.show_settings else []),
                *(["--safe"] if args.safe else [])]
    runpy.run_path(str(entry), run_name="__main__")


if __name__ == "__main__":
    main()
