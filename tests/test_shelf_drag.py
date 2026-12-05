"""Exercise the drag gesture, native file formats, and OLE cancellation off-screen."""

import ctypes as C
from contextlib import contextmanager
from ctypes import wintypes as W
from pathlib import Path
from struct import unpack_from
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

if sys.platform == "win32":
    from island_panels import shelf
    import shelf_drag as drag
    import v08_native as native
    from v08_shell import query_drop


@unittest.skipUnless(sys.platform == "win32", "OLE drag-out requires Windows")
class ShelfDragTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.first = self.directory / "Résumé first.txt"
        self.second = self.directory / "子" / "Second.txt"
        self.second.parent.mkdir()
        self.first.touch()
        self.second.touch()
        self.paths = [str(self.first), str(self.second)]

    @contextmanager
    def _get_medium(self, data, clipboard_format):
        args = C.POINTER(drag._FormatEtc), C.POINTER(drag._StorageMedium)
        query = native.com_call(data, 5, W.LONG, args[0])
        get = native.com_call(data, 3, W.LONG, *args)
        release = native.bind(C.windll.ole32, "ReleaseStgMedium", None, args[1])
        spec = drag._FormatEtc(clipboard_format, None, 1, -1, drag.TYMED_HGLOBAL)
        self.assertEqual(query(data, C.byref(spec)), 0)
        medium = drag._StorageMedium()
        self.assertEqual(get(data, C.byref(spec), C.byref(medium)), 0)
        try:
            self.assertEqual(medium.kind, drag.TYMED_HGLOBAL)
            yield medium.handle
        finally:
            release(C.byref(medium))

    def _hdrop_paths(self, data):
        paths = []
        with self._get_medium(data, drag.CF_HDROP) as handle:
            for i in range(query_drop(handle, 0xFFFFFFFF, None, 0)):
                size = query_drop(handle, i, None, 0)
                path = C.create_unicode_buffer(size + 1)
                self.assertEqual(query_drop(handle, i, path, len(path)), size)
                paths.append(path.value)
        return paths

    def test_real_data_object_publishes_exact_paths_and_shell_ids(self):
        # The Shell can canonicalize the name's casing when generating CF_HDROP.
        supplied = [str(self.first.with_name("résumé first.TXT")), str(self.second)]
        self.assertGreaterEqual(drag._initialize(None), 0)
        self.addCleanup(drag._uninitialize)
        data = drag._file_data_object(supplied)
        self.addCleanup(drag._release_data, data)
        self.assertEqual(self._hdrop_paths(data), supplied)

        register = native.bind(native.user, "RegisterClipboardFormatW", W.UINT, W.LPCWSTR)
        handle = self.enterContext(self._get_medium(data, register("Shell IDList Array")))
        address = drag._global_lock(handle)
        self.assertTrue(address)
        self.addCleanup(drag._global_unlock, handle)
        count, parent, *children = unpack_from("<4I", C.string_at(address, 16))
        self.assertEqual(count, len(self.paths))
        self.assertEqual(C.string_at(address + parent, 2), b"\0\0")
        get_path = native.bind(native.shell, "SHGetPathFromIDListW", W.BOOL, C.c_void_p, W.LPWSTR)
        for offset, expected in zip(children, self.paths, strict=True):
            path = C.create_unicode_buffer(W.MAX_PATH)
            self.assertTrue(get_path(address + offset, path))
            self.assertEqual(path.value, expected)

    def test_tile_drag_reaches_do_drag_drop_and_escape_cancels(self):
        panel = shelf.ShelfPanel(None)
        panel.paths = self.paths
        surface = SimpleNamespace(visible=True, hwnd=123, hover=None, pressed=None,
                                  redraw=Mock(), motion=Mock())
        host = SimpleNamespace(surface=surface)
        surface.event = lambda event, _, x, y: panel.event(host, event, x, y)
        left, top = shelf.PAD, shelf.TILE_TOP
        hit = (left, top, left + shelf.TILE_WIDTH, top + shelf.TILE_HEIGHT,
               None, None, (panel.id, self.paths[0]))
        tile_paths = self.paths[:1]

        def escape(data, source, effects, _effect):
            self.assertEqual(effects, drag.DROPEFFECT_COPY)
            self.assertEqual(self._hdrop_paths(data), tile_paths)
            self.assertIsNone(surface.pressed)
            query = native.com_call(source, 3, W.LONG, W.BOOL, W.DWORD)
            self.assertEqual(query(source, False, drag.MK_LBUTTON), 0)
            self.assertEqual(query(source, False, 0), drag.DRAGDROP_S_DROP)
            self.assertEqual(query(source, True, 0), drag.DRAGDROP_S_CANCEL)
            return query(source, True, drag.MK_LBUTTON)

        with (patch.object(drag, "_has_pressed_capture", return_value=True),
              patch.object(native, "release") as release,
              patch.object(drag, "_do_drag_drop", side_effect=escape) as do_drag,
              patch.object(shelf, "start_drag", wraps=drag.start_drag) as start):
            native.deliver_pointer(surface, "down", hit, left + 1, top + 1)
            native.deliver_pointer(surface, "move", hit, left + 2, top + 1)
            native.deliver_pointer(surface, "up", hit, left + 2, top + 1)
            do_drag.assert_not_called()

            native.deliver_pointer(surface, "down", hit, left + 1, top + 1)
            native.deliver_pointer(surface, "cancel", None, 0, 0)
            native.deliver_pointer(surface, "move", None, left - 10, top + 1)
            do_drag.assert_not_called()

            native.deliver_pointer(surface, "down", hit, left + 1, top + 1)
            native.deliver_pointer(surface, "move", None, left - 10, top + 1)
            native.deliver_pointer(surface, "move", None, left - 20, top + 1)
            start.assert_called_once_with(tile_paths, surface.hwnd)
            do_drag.assert_called_once()
            release.assert_called_once()

            # A cancelled OLE drag leaves the tile ready for the next gesture.
            native.deliver_pointer(surface, "down", hit, left + 1, top + 1)
            native.deliver_pointer(surface, "move", None, left - 10, top + 1)
            self.assertEqual(do_drag.call_count, 2)
            self.assertEqual(panel.paths, self.paths)

    def test_missing_tile_and_released_capture_do_not_start_drag(self):
        panel = shelf.ShelfPanel(None)
        panel.paths = self.paths
        self.first.unlink()
        with patch.object(shelf, "start_drag") as start:
            panel.event(None, "down", shelf.PAD + 1, shelf.TILE_TOP + 1)
            panel.event(None, "move", shelf.PAD + 20, shelf.TILE_TOP + 1)
        start.assert_not_called()

        with (patch.object(drag, "_has_pressed_capture", side_effect=[True, False]),
              patch.object(drag, "_do_drag_drop") as do_drag):
            self.assertFalse(drag.start_drag([str(self.second)], 123))
        do_drag.assert_not_called()
