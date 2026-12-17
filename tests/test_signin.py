from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import v08_startup


class SignInTests(unittest.TestCase):
    def test_registration_uses_portable_launcher(self):
        with patch.object(Path, "is_file", return_value=True), patch("v08_startup.subprocess.run") as run:
            run.return_value.returncode = 10
            run.return_value.stdout = "True"
            self.assertTrue(v08_startup.shortcut("enable"))
            args, kwargs = run.call_args
            self.assertEqual(args[0], [str(Path(v08_startup.__file__).resolve().parents[1] / "GlassDesk.exe"),
                                       "--signin", "enable"])
