"""Search layout, native EDIT drawing, and input routing without using the display."""

from contextlib import contextmanager
import ctypes as C
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    from v08 import PALETTES
    import v09_search as search
    from v09_search_model import Result


def desktop():
    return SimpleNamespace(
        root=Mock(), defer=Mock(), background=Mock(), surface_event=Mock(), contrast=False,
        colors=PALETTES[False].copy(), cfg={"animation_speed": 0, "dock_position": "top",
                                           "search_recent": True, "search_web": True, "shortcuts": []},
        area=(0, 0, 1920, 1080), dock=SimpleNamespace(visible=False), scale=1,
    )


@contextmanager
def hidden_panel():
    with (patch.object(search.shell, "Worker"),
          patch.object(search.n, "_CompositionDevice", side_effect=OSError("off-screen software host"))):
        panel = search.SearchPanel(desktop())
    try:
        yield panel
    finally:
        panel.close()
        panel.surface.close()


def print_edit(panel, width, height):
    n = search.n
    header = (n.I * 10)(40, width, -height, (32 << 16) | 1)
    bits = n.P()
    dc = n.make_dc(None)
    bitmap = n.bind(n.gdi, "CreateDIBSection", n.P, n.P, n.P, n.U, C.POINTER(n.P), n.P, n.D)(
        dc, header, 0, C.byref(bits), None, 0)
    old = n.select(dc, bitmap)
    try:
        panel.send(panel.edit, 0x318, dc, 0xC)  # WM_PRINTCLIENT: client and background
        n.bind(n.gdi, "GdiFlush", n.BOOL)()
        return C.string_at(bits, width * height * 4)
    finally:
        n.select(dc, old)
        n.delete(bitmap)
        n.delete_dc(dc)


@unittest.skipUnless(sys.platform == "win32", "native search is Windows-only")
class SearchTests(unittest.TestCase):
    def setUp(self):
        self.panel = self.enterContext(hidden_panel())
        self.panel.results = [Result(f"Result {number}", rf"C:\item{number}.exe", "Desktop apps")
                              for number in range(8)]

    def paint(self, scale):
        panel = self.panel
        canvas = Mock(width=524, height=search.CHROME_HEIGHT + panel.page_size * search.ROW_STRIDE,
                      px=lambda size: round(size * scale))
        with patch.object(search, "_widget_text") as text:
            panel.paint(panel.surface, canvas)
        return canvas, text

    def test_layout_uses_token_padding_and_row_bounds_at_three_scales(self):
        panel = self.panel
        self.addCleanup(panel.icons.clear)
        panel.selected = 1
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale):
                handle = object()
                panel.icons[(panel.results[0].target, round(search.ROW_ICON * scale))] = handle
                canvas, text = self.paint(scale)
                hits = canvas.hit.call_args_list
                self.assertEqual(len(hits), panel.page_size)
                first, second = [entry.args for entry in hits[:2]]
                self.assertEqual(tuple(map(canvas.px, first[:4])),
                                 tuple(round(value * scale) for value in (16, 64, 492, 40)))
                self.assertEqual(canvas.px(second[1]) - canvas.px(first[1]), round(44 * scale))
                selected = next(entry.args for entry in canvas.plate.call_args_list
                                if entry.args[4] == panel.desktop.colors["accent"])
                self.assertEqual(selected[:4], second[:4])
                self.assertEqual(selected[5], search.TOKENS["radius"]["control"])
                self.assertIn(call(28, 72, search.ROW_ICON, handle), canvas.icon.call_args_list)
                title, caption = text.call_args_list[:2]
                self.assertEqual(title.args[2:6], ("Result 0", 13, 400, "text_primary"))
                self.assertEqual(caption.args[2:6], ("DESKTOP APPS", 11, 500, "text_secondary"))

    def test_icon_requests_include_device_size_and_keep_separate_cache_entries(self):
        panel = self.panel
        item = panel.results[0]
        panel.results = [item, Result("Sound", "ms-settings:sound", "Windows settings"),
                         Result("Web", "https://example.com", "Web")]
        submit = panel.icon_worker.submit
        with patch.object(search.shell, "get_icon", return_value=None) as get_icon:
            for scale in (1, 1.5, 2):
                panel.surface.scale = scale
                panel.load_icons()
                panel.load_icons()
                work, ready, _ = submit.call_args.args
                ready(work())
                panel.load_icons()
        self.assertEqual(submit.call_count, 3)
        self.assertEqual(get_icon.call_args_list, [call(item.target, px) for px in (24, 36, 48)])
        self.assertEqual(set(panel.icons), {(item.target, px) for px in (24, 36, 48)})

    def test_keyboard_pages_and_activates_the_selected_result(self):
        panel = self.panel
        panel.desktop.defer.side_effect = lambda action, *args: action(*args)
        panel.open = Mock()
        panel.surface.visible = True
        panel.page_size = 3
        for key, selected, offset in ((0x28, 1, 0), (0x22, 4, 2), (0x22, 7, 5),
                                      (0x28, 7, 5), (0x21, 4, 4), (0x26, 3, 3)):
            self.assertEqual(panel.edit_message(panel.edit, 0x100, key, 0, 1, 0), 0)
            self.assertEqual((panel.selected, panel.offset), (selected, offset))
        panel.edit_message(panel.edit, 0x100, 0x0D, 0, 1, 0)
        panel.open.assert_called_once_with(panel.results[3])
        panel.edit_message(panel.edit, 0x100, 0x1B, 0, 1, 0)
        self.assertFalse(panel.surface.visible)

    def test_fallbacks_use_fluent_glyphs_and_rows_keep_their_context_actions(self):
        panel = self.panel
        panel.results = [panel.results[0], Result("Sound", "ms-settings:sound", "Windows settings"),
                         Result("Web", "https://example.com", "Web"), Result("Recent", "x.lnk", "Recent"),
                         Result("Folder", r"C:\folder", "Files and folders")]
        canvas, text = self.paint(1.5)
        glyphs = [entry.args[0] for entry in canvas.icon.call_args_list]
        self.assertEqual(len(glyphs), len(panel.results) + 1)
        for glyph in glyphs:
            self.assertTrue(glyph in search.n.ICON_GLYPHS if isinstance(glyph, str) else 0xE000 <= glyph <= 0xF8FF)
        self.assertFalse(any(entry.kwargs.get("icon") for entry in text.call_args_list))
        action, context = canvas.hit.call_args_list[3].args[4:6]
        context()
        action()
        self.assertEqual(panel.desktop.defer.call_args_list,
                         [call(panel.context, panel.results[3]), call(panel.open, panel.results[3])])

    def test_rebuild_keeps_recent_results_web_search_and_selection(self):
        panel = self.panel
        panel.recent = [Result("Meeting notes", "meeting.lnk", "Recent")]
        panel.query = "meeting"
        panel.rebuild()
        self.assertEqual([item.category for item in panel.results], ["Recent", "Web"])
        panel.navigate(1)
        selected = panel.results[panel.selected]
        self.assertEqual(selected.description, "Web search")
        panel.indexed = [Result("Meeting notes draft", r"C:\meeting.txt", "Files and folders")]
        panel.rebuild()
        self.assertEqual([item.category for item in panel.results], ["Files and folders", "Recent", "Web"])
        self.assertEqual(panel.results[panel.selected], selected)

    def test_hover_and_press_move_the_visual_without_moving_the_hit_box(self):
        panel = self.panel
        panel.surface.visible = True
        resting, _ = self.paint(2)
        bounds = resting.hit.call_args_list[1].args[:4]
        item = panel.results[1]
        panel.surface.hits = [(16, 108, 508, 148, None, None, item)]
        panel.event("move", panel.surface, 28, 120)
        hovered, _ = self.paint(2)
        self.assertEqual(panel.row_motion[item].end, (1, search.MOTION["hover_lift"]))
        self.assertEqual(hovered.hit.call_args_list[1].args[:4], bounds)
        self.assertEqual(hovered.plate.call_args.args[1], bounds[1] + search.MOTION["hover_lift"])
        panel.surface.pressed = (*bounds, item)
        panel.event("down", panel.surface, 28, 120)
        self.assertEqual(panel.row_motion[item].end[0], search.MOTION["press_scale"])
        panel.event("leave", panel.surface, 0, 0)
        self.assertNotIn(item, panel.row_motion)

    def test_native_edit_prints_prompt_and_typed_text_in_the_matching_field(self):
        panel = self.panel
        panel.results = []
        set_text = search.n.bind(search.n.user, "SetWindowTextW", search.n.BOOL, search.n.P, search.W.LPCWSTR)
        for scale in (1, 1.5, 2):
            with self.subTest(scale=scale), patch.object(panel.surface, "place"):
                panel.desktop.scale = scale
                panel.position()
                width, height = round((524 - 77) * scale), round(27 * scale)
                set_text(panel.edit, "")
                empty = print_edit(panel, width, height)
                set_text(panel.edit, "Windows")
                typed = print_edit(panel, width, height)
                field = bytes.fromhex(panel.desktop.colors["field"][1:])[::-1]
                self.assertEqual(empty[-4:-1], field)
                self.assertEqual(typed[-4:-1], field)
                self.assertNotEqual(typed, empty)
                for pixels, role in ((empty, "label"), (typed, "text_primary")):
                    colors = {pixels[i:i + 3] for i in range(0, len(pixels), 4)}
                    self.assertIn(bytes.fromhex(panel.edit_ink(role)[1:])[::-1], colors)
