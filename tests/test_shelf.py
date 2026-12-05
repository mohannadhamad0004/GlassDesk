"""Shelf persistence and host interactions without showing a window."""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_island_host import Clock

from shelf_store import ShelfStore

if sys.platform == "win32":
    import island_host
    from island_panels import levels, shelf


class ShelfStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.location = self.directory / "settings" / "shelf.json"
        self.store = ShelfStore(self.location)

    def test_round_trip_dedupes_and_preserves_order_and_missing_paths(self):
        first = str(self.directory / "Résumé.txt")
        second = str(self.directory / "notes.md")
        alias = os.path.join(self.directory, "subdir", "..", "Résumé.txt")
        paths = [first, second]
        self.assertEqual(self.store.add([first, alias, second, first]), paths)
        self.assertEqual(self.store.add([second]), paths)
        self.assertEqual(ShelfStore(self.location).load(), paths)
        self.assertEqual(json.loads(self.location.read_text(encoding="utf-8")), paths)
        self.store.clear()
        self.assertEqual(ShelfStore(self.location).load(), [])
        self.assertEqual(json.loads(self.location.read_text(encoding="utf-8")), [])

    @unittest.skipUnless(sys.platform == "win32", "Windows path casing")
    def test_dedupes_windows_path_casing(self):
        path = str(self.directory / "MiXeD.docx")
        self.assertEqual(self.store.add([path, path.upper()]), [path])

    def test_failed_replace_keeps_previous_json_and_removes_temporary_file(self):
        first = str(self.directory / "first.txt")
        self.store.add([first])
        with patch("shelf_store.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.store.add([str(self.directory / "new.txt")])
        self.assertEqual(self.store.load(), [first])
        self.assertEqual(list(self.location.parent.iterdir()), [self.location])


@unittest.skipUnless(sys.platform == "win32", "native island is Windows-only")
class ShelfPanelTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        profile = self.directory / "settings" / "settings-v09.json"
        self.root = Clock()
        self.desktop = SimpleNamespace(
            root=self.root, path=profile, cfg={"animation_speed": 0}, scale=2,
            contrast=False, background=Mock(), place_island=Mock(), dock_controller=Mock(),
        )
        surface = SimpleNamespace(visible=True, redraw=Mock(), hits=[],
                                  motion=SimpleNamespace(hover=lambda key: 0, press=lambda key: 0))

        def make_surface(_title, _paint, event, **_options):
            surface.event = event
            return surface

        with patch.object(island_host.native, "Surface", side_effect=make_surface):
            self.host = island_host.IslandHost(self.desktop)
        self.addCleanup(self.host.close)
        media = island_host.Panel()
        media.id = "media"
        media.size = lambda _scale: (200, 56)
        self.host.register(media)
        with patch.object(levels.system_levels, "subscribe", return_value=Mock()):
            self.host.discover_panels()
        self.panel = self.host._panels["shelf"]

    def drop(self, paths):
        self.assertTrue(self.host._drag_enter())
        self.host._enqueue(self.host._receive_drop, "shelf", paths)
        self.root.drain()

    def canvas(self):
        canvas = Mock(px=lambda value: round(value * self.desktop.scale))
        self.host.paint(self.host.surface, canvas)
        return canvas

    def test_discovered_queued_drop_stores_only_reference_and_survives_restart(self):
        source = self.directory / "Source file.txt"
        source.write_bytes(b"original file contents")
        before = source.stat()

        self.assertEqual(self.host.current(), "media")
        self.drop([str(source), str(source)])
        self.assertEqual(self.host.current(), "shelf")
        self.assertEqual(self.panel.paths, [str(source)])
        after = source.stat()
        self.assertEqual((after.st_ino, after.st_size), (before.st_ino, before.st_size))
        self.assertEqual(source.read_bytes(), b"original file contents")
        self.assertCountEqual([p for p in self.directory.rglob("*") if p.is_file()],
                              [source, self.desktop.path.with_name("shelf.json")])

        restarted = shelf.create(self.host)
        restarted.on_show(self.host)
        self.assertEqual(restarted.paths, [str(source)])
        self.assertEqual(self.host.dimensions(), restarted.size(2))

    def test_clear_button_and_context_action_clear_the_same_store(self):
        path = str(self.directory / "file.txt")
        self.drop([path])
        clear = next(hit.args[4] for hit in self.canvas().hit.call_args_list
                     if hit.kwargs["key"] == "shelf-clear")
        clear()
        self.assertEqual(self.panel.paths, [])
        self.assertEqual(self.panel.store.load(), [])

        self.drop([path])
        with patch.object(shelf.tk, "Menu") as menu:
            self.assertTrue(self.host.event("context", self.host.surface, 16, 52))
            self.desktop.dock_controller.popup.assert_called_once_with(menu.return_value)
            command = menu.return_value.add_command.call_args.kwargs
            self.assertEqual(command["label"], "Clear shelf")
            command["command"]()
        self.assertEqual(self.panel.paths, [])
        self.assertEqual(self.panel.store.load(), [])

    def test_deleted_file_uses_dimmed_missing_state_and_keeps_its_reference(self):
        source = self.directory / "Report.txt"
        source.touch()
        self.drop([str(source)])
        with patch.object(self.panel, "_icon_bitmap", return_value=123) as icon:
            present = self.canvas()
            icon.assert_called_once_with(str(source), 48)
            source.unlink()
            missing = self.canvas()
            icon.assert_called_once()

        labels = [call.args[4] for call in missing.text.call_args_list]
        self.assertIn(source.name, labels)
        self.assertIn("Missing", labels)
        self.assertLess(missing.plate.call_args.args[-1], present.plate.call_args.args[-1])
        self.assertEqual(self.panel.store.load(), [str(source)])

    def test_additional_pages_keep_every_dropped_reference_accessible(self):
        paths = [str(self.directory / f"file-{index}.txt") for index in range(10)]
        self.drop(paths)
        self.assertEqual(self.panel.visible_paths, paths[8:])
        previous = next(hit.args[4] for hit in self.canvas().hit.call_args_list
                        if hit.kwargs["key"] == "shelf-previous")
        previous()
        self.assertEqual(self.panel.visible_paths, paths[:8])
