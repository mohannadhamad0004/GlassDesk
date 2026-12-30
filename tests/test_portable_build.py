import os
from pathlib import Path
import struct
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
import textwrap
import unittest
from zipfile import ZipFile

from tools.build_portable import default_output, scan_imports


ROOT = Path(__file__).resolve().parents[1]
TAG = "GlassDesk-v3.0"


class ImportScanTests(unittest.TestCase):
    def test_reports_missing_deferred_imports_and_symbols(self):
        with TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "widget.py").write_text(textwrap.dedent("""\
                def load():
                    from math import sqrt
                    import glassdesk_missing_projection
                    from math import glassdesk_missing_symbol
            """), encoding="utf-8")
            with self.assertRaises(SystemExit) as caught:
                scan_imports(source)
            self.assertIn("widget.py:3: ModuleNotFoundError", str(caught.exception))
            self.assertIn("widget.py:4: ImportError", str(caught.exception))

    def test_v321_default_zip_path(self):
        self.assertEqual(default_output("3.2.1"), ROOT / "dist" / "GlassDesk-v3.2.1-portable.zip")

    def test_v351_default_zip_path(self):
        self.assertEqual(default_output("3.5.1"), ROOT / "dist" / "GlassDesk-v3.5.1-portable.zip")

    def test_v340_default_zip_path(self):
        self.assertEqual(default_output("3.4.0"), ROOT / "dist" / "GlassDesk-v3.4.0-portable.zip")

    def test_v322_default_zip_path(self):
        self.assertEqual(default_output("3.2.2"), ROOT / "dist" / "GlassDesk-v3.2.2-portable.zip")

    def test_v32_default_zip_path(self):
        self.assertEqual(default_output("3.2"), ROOT / "dist" / "GlassDesk-v3.2-portable.zip")

    def test_v3_default_zip_path(self):
        self.assertEqual(default_output("3.0"), ROOT / "dist" / "GlassDesk-v3.0-portable.zip")


@unittest.skipUnless(sysconfig.get_platform() == "win-amd64", "Requires Windows x64 CPython")
class PortableBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = Path(cls.enterClassContext(TemporaryDirectory(prefix="GlassDesk portable test ")))
        output = work / f"{TAG}-portable.zip"
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_portable.py"), "--version", "3.0", str(output)],
            cwd=work, capture_output=True, text=True, timeout=600,
        )
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        cls.outside = work / "outside"
        cls.outside.mkdir()
        cls.bundle = work / "extract" / TAG
        with ZipFile(output) as archive:
            cls.members = set(archive.namelist())
            archive.extractall(cls.bundle.parent)

    def run_extracted(self, program, *args):
        env = {
            key: value for key, value in os.environ.items()
            if not key.upper().startswith(("PYTHON", "TCL_", "TK_", "QT_", "QML"))
        }
        windows = Path(os.environ["SystemRoot"])
        env.update(
            PATH=os.pathsep.join(map(str, (windows / "System32", windows))),
            PYTHONHOME=str(self.outside / "missing-python-home"),
            PYTHONPATH=str(ROOT / "src"),
            QT_QPA_PLATFORM="offscreen",
            QT_QUICK_BACKEND="software",
            QT_QPA_FONTDIR=str(windows / "Fonts"),
        )
        result = subprocess.run(
            [str(self.bundle / program), *map(str, args)],
            cwd=self.outside, env=env, capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW, timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_v11_launches_headlessly(self):
        help_text = self.run_extracted("runtime/python.exe", self.bundle / "src/v11.py", "--help")
        self.assertIn("GlassDesk v1.1", help_text)
        self.run_extracted("GlassDesk.exe", "--help")

    def test_fresh_launcher_can_read_signin_status_without_registering_a_task(self):
        self.run_extracted("GlassDesk.exe", "--signin", "read")

    def test_launcher_and_pythonw_use_the_windows_gui_subsystem(self):
        for program in ("GlassDesk.exe", "runtime/pythonw.exe"):
            with self.subTest(program=program), (self.bundle / program).open("rb") as executable:
                executable.seek(0x3C)
                pe_header = struct.unpack("<I", executable.read(4))[0]
                executable.seek(pe_header)
                self.assertEqual(executable.read(4), b"PE\0\0")
                executable.seek(pe_header + 4 + 20 + 68)
                self.assertEqual(struct.unpack("<H", executable.read(2))[0], 2)

    def test_every_tracked_source_and_contract_is_bundled(self):
        tracked = subprocess.check_output(
            ["git", "ls-files", "-z", "--", "src", "contracts"], cwd=ROOT,
        ).decode("utf-8").split("\0")
        self.assertTrue({f"{TAG}/{file}" for file in tracked if file} <= self.members)

    def test_phase_zero_modules_are_bundled_without_legacy_media_script(self):
        modules = (
            "app_startup", "config", "config_legacy", "config_paths",
            "desktop_common", "desktop_core", "desktop_dock", "desktop_hotkeys",
            "desktop_island", "desktop_settings", "desktop_taskbar", "desktop_tray",
            "desktop_windows",
        )
        for name in modules:
            with self.subTest(module=name):
                self.assertIn(f"{TAG}/src/{name}.py", self.members)
        self.assertFalse(any(Path(member).name.lower() == "v08_media.ps1" for member in self.members))

    def test_tokens_and_composition_wheels_are_bundled(self):
        tokens = "contracts/tokens.json"
        self.assertIn(f"{TAG}/{tokens}", self.members)
        self.assertEqual((self.bundle / tokens).read_bytes(), (ROOT / tokens).read_bytes())
        prefix = f"{TAG}/runtime/Lib/site-packages/"
        metadata = {
            member.removeprefix(prefix).split("/", 1)[0].removesuffix(".dist-info").lower()
            for member in self.members
            if member.startswith(prefix) and member.endswith(".dist-info/METADATA")
        }
        for requirements in ("requirements.txt", "requirements-settings.txt"):
            for line in (ROOT / requirements).read_text(encoding="utf-8").splitlines():
                if "==" in line:
                    name, version = line.split("==")
                    normalized = name.translate(str.maketrans({"-": "_", ".": "_"}))
                    self.assertIn(f"{normalized}-{version}".lower(), metadata)

        self.run_extracted("runtime/python.exe", "-c", textwrap.dedent("""
            from pathlib import Path
            import sys
            import tkinter
            import v11
            from winrt.runtime.interop import as_interface, interface_pointer
            from winrt.windows.foundation.numerics import Vector2
            from winrt.windows.graphics.directx import DirectXPixelFormat
            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager
            from winrt.windows.storage.streams import IBuffer
            from winrt.windows.system import DispatcherQueue
            from winrt.windows.system.interop import create_dispatcher_queue_controller
            from winrt.windows.ui import Color
            from winrt.windows.ui.composition import Compositor
            from winrt.windows.ui.composition.desktop import DesktopWindowTarget
            from winrt.windows.ui.composition.interop import create_desktop_window_target

            root = Path(sys.executable).resolve().parents[1]
            assert sys.flags.isolated
            assert all(Path(entry).resolve().is_relative_to(root) for entry in sys.path), sys.path
            assert Path(v11.__file__).resolve() == root / "src" / "v11.py", v11.__file__
            assert tkinter.Tcl().eval("info patchlevel")
        """))

    def test_settings_loads_qml_with_bundled_qt(self):
        self.assertIn(f"{TAG}/src/settings_qt/qml/SettingsWindow.qml", self.members)
        self.assertIn(f"{TAG}/runtime/Lib/site-packages/PySide6/plugins/platforms/qwindows.dll",
                      self.members)
        self.run_extracted("runtime/python.exe", "-m", "settings_qt", "--help")
        self.run_extracted("runtime/python.exe", "-c", textwrap.dedent("""
            from pathlib import Path
            from PySide6.QtGui import QGuiApplication
            from settings_qt.__main__ import create_window

            app = QGuiApplication([])
            assert app.platformName() == "offscreen"
            engine, window = create_window(app, Path("smoke-profile.json"), safe=True)
            assert window in engine.rootObjects()
            assert not window.isVisible()
        """))
