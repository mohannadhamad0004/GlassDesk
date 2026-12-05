"""Search's Windows Index helper releases its connection when idle."""

from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from v09_search_model import Index


@unittest.skipUnless(sys.platform == "win32", "Windows Search requires Windows")
class SearchMemoryTests(unittest.TestCase):
    def test_indexer_exits_when_idle_and_launches_without_a_console_window(self):
        index = Index()
        children = []
        popen = subprocess.Popen

        def launch(*args, **kwargs):
            process = popen(*args, **kwargs)
            children.append(process)
            return process

        try:
            with patch("v09_search_model.subprocess.Popen", side_effect=launch) as start:
                # Punctuation-only input exercises the real pipe protocol even
                # on a machine with Windows Search disabled.
                self.assertEqual(index.query("!!"), (True, []))
                start.assert_called_once()
                self.assertEqual(start.call_args.kwargs["creationflags"], subprocess.CREATE_NO_WINDOW)
                self.assertEqual(children[0].wait(timeout=4), 0)
                self.assertEqual(index.query("??"), (True, []))
                self.assertEqual(start.call_count, 2)
                self.assertEqual(children[1].wait(timeout=4), 0)
        finally:
            index.close()
