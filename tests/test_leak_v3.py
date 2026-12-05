"""Native upload storage and pixel regressions for repeated resizes."""

import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_icon_alpha import read_surface
import v08_native as native
import v08_shell as shell
from v09_search import ICON_CACHE_LIMIT, SearchPanel
from v09_search_model import Result


@unittest.skipUnless(sys.platform == "win32", "Windows composition")
class ResizeUploadTests(unittest.TestCase):
    def test_morph_reuses_staging_storage_across_surfaces(self):
        device = native._CompositionDevice()
        self.addCleanup(device.close)
        textures = []
        for _ in range(2):
            brush = device.compositor.create_surface_brush()
            texture = native._ContentTexture(device, brush)
            textures.append(texture)
            self.addCleanup(texture.close)

        com_call = native.com_call
        staging_creations = 0

        def count_creations(pointer, index, result, *args):
            create = com_call(pointer, index, result, *args)
            if pointer is not device.device or index != 5:
                return create

            def count_upload_texture(d3d, description, initial, out):
                nonlocal staging_creations
                if description[9] == 0x10000:  # D3D11_CPU_ACCESS_WRITE
                    staging_creations += 1
                return create(d3d, description, initial, out)

            return count_upload_texture

        with patch.object(native, "com_call", count_creations):
            # Warm one capacity, then alternate varying row widths and heights.
            textures[0].upload(bytes(48 * 48 * 4), 48, 48)
            first_upload_buffer = device.upload_texture.value
            drawing_interfaces = {textures[0]: textures[0].drawing.value}
            for cycle in range(80):
                size = (17, 31, 23, 47, 25)[cycle % 5]
                texture = textures[cycle % 2]
                pixels = b"".join(bytes((cycle, row, 0, 255)) * size for row in range(size))
                texture.upload(pixels, size, size)
                drawing = drawing_interfaces.setdefault(texture, texture.drawing.value)
                self.assertEqual(texture.drawing.value, drawing)
                self.assertEqual(device.upload_texture.value, first_upload_buffer)
                if cycle % 13 == 0:
                    self.assertEqual(read_surface(texture, size), pixels)

            self.assertEqual(staging_creations, 1)
            textures[0].upload(bytes(80 * 80 * 4), 80, 80)
            self.assertEqual(staging_creations, 2)
            self.assertNotEqual(device.upload_texture.value, first_upload_buffer)

    def test_identical_upload_publishes_deferred_frame_without_copying_again(self):
        device = native._CompositionDevice()
        self.addCleanup(device.close)
        brush = device.compositor.create_surface_brush()
        texture = native._ContentTexture(device, brush)
        self.addCleanup(texture.close)
        size = 17
        frame = bytes((10, 20, 30, 255)) * size**2
        changed = bytes((11, 20, 30, 255)) + frame[4:]

        with patch.object(device, "copy_content", wraps=device.copy_content) as copy:
            texture.upload(frame, size, size, defer_texture=True)
            self.assertTrue(texture.pending_source)
            texture.upload(frame, size, size)
            self.assertFalse(texture.pending_source)
            self.assertEqual(copy.call_count, 1)
            self.assertEqual(read_surface(texture, size), frame)

            texture.upload(changed, size, size)
            self.assertEqual(copy.call_count, 2)
            self.assertEqual(read_surface(texture, size), changed)

            original_drawing = texture.drawing.value
            texture.upload(bytes(31 * 31 * 4), 31, 31, defer_texture=True)
            self.assertNotEqual(texture.drawing.value, original_drawing)
            self.assertTrue(texture.pending_source)


@unittest.skipUnless(sys.platform == "win32", "Windows shell icons")
class FixedIconTests(unittest.TestCase):
    def test_shared_shell_sizes_retain_one_original(self):
        path = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
        bitmaps = [shell.icon_bitmap(path, size) for size in (36, 40, 41, 43, 48)]
        original = bitmaps[0].source
        for bitmap, size in zip(bitmaps, (36, 40, 41, 43, 48)):
            self.assertIs(bitmap.source, original)
            self.assertEqual(len(bitmap.pixels), size * size * 4)

    def test_fixed_icon_releases_handle_and_retains_only_premultiplied_output(self):
        path = Path(os.environ["SystemRoot"]) / "System32" / "notepad.exe"
        get_image = shell.shell_image
        handles = []

        def record_image(info, list_size):
            self.assertNotEqual(list_size, 4)  # SHIL_JUMBO
            handle = get_image(info, list_size)
            if handle:
                handles.append(handle)
            return handle

        with patch.object(shell, "shell_image", side_effect=record_image), \
                patch.object(shell, "destroy_icon", wraps=shell.destroy_icon) as release:
            for size in (24, 48):
                bitmap = shell.fixed_icon_bitmap(path, size)
                self.assertIsNotNone(bitmap)
                self.assertEqual(len(bitmap.pixels), 4 * size**2)
                self.assertTrue(any(bitmap.pixels[3::4]))
                self.assertIs(bitmap.source[0], bitmap.pixels)
        self.assertEqual([call.args[0] for call in release.call_args_list], handles)

    def test_search_discards_old_pixels_at_cache_limit(self):
        panel = SearchPanel.__new__(SearchPanel)
        panel.surface = SimpleNamespace(scale=1, visible=False)
        panel.icons, panel.icon_jobs = {}, set()
        panel.offset, panel.page_size = 0, 1
        panel.icon_worker = SimpleNamespace(submit=lambda work, done: done(work()))

        with patch.object(shell, "fixed_icon_bitmap", return_value=None):
            for index in range(ICON_CACHE_LIMIT + 4):
                path = f"app-{index}.exe"
                panel.results = [Result(path, path, "Desktop apps")]
                panel.load_icons()

        self.assertEqual(len(panel.icons), ICON_CACHE_LIMIT)
        self.assertEqual([path for path, _ in panel.icons],
                         [f"app-{index}.exe" for index in range(4, ICON_CACHE_LIMIT + 4)])
        self.assertFalse(panel.icon_jobs)
