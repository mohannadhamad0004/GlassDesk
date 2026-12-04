"""Shell icon ownership across fallback and decode failures."""

from pathlib import Path
import sys
import unittest
from unittest.mock import call, patch, sentinel

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
if sys.platform == "win32":
    import v08_shell as shell


@unittest.skipUnless(sys.platform == "win32", "requires the Windows shell")
class GdiLifetimeTests(unittest.TestCase):
    def test_shell_releases_each_temporary_icon_when_decode_falls_back(self):
        shell._cached_bitmap.cache_clear()
        self.addCleanup(shell._cached_bitmap.cache_clear)
        jumbo, probe, retry = 101, 202, 303

        for succeeds in (False, True):
            with self.subTest(retry_succeeds=succeeds):
                def decode(handle, px, *, extra_large=None):
                    if handle == jumbo:
                        self.assertEqual(extra_large(), probe)
                        raise OSError("could not decode the extra-large probe")
                    self.assertEqual(handle, retry)
                    if succeeds:
                        return sentinel.bitmap
                    raise OSError("could not decode the extra-large retry")

                with (
                    patch.object(shell, "get_file_info", return_value=True),
                    patch.object(shell, "shell_image", side_effect=[jumbo, probe, retry]) as extract,
                    patch.object(shell.windows_icons, "load_bitmap", side_effect=decode),
                    patch.object(shell, "destroy_icon") as destroy,
                ):
                    result = shell.icon_bitmap(f"fallback-{succeeds}.exe", 48)

                self.assertIs(result, sentinel.bitmap if succeeds else None)
                self.assertEqual([entry.args[1] for entry in extract.call_args_list], [4, 2, 2])
                self.assertCountEqual(destroy.call_args_list, [call(jumbo), call(probe), call(retry)])
