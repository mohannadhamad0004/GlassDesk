import ast
from collections import Counter
import inspect
from pathlib import Path
import subprocess
import sys
import unittest


SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

V08_EXPORTS = {
    "BUILTINS", "C", "Desktop", "PALETTES", "Path", "RotatingFileHandler", "TINTS",
    "app_catalog", "argparse", "clock_model", "config", "datetime", "defaultdict",
    "edge_position", "high_contrast", "hotkeys", "logging", "main", "native",
    "perf_counter", "personalize", "platform_api", "queue", "settings",
    "settings_windows", "subprocess", "sys", "threading", "tk", "v08_dock",
    "v08_island", "v08_shell", "v08_widgets", "v09_search", "v09_settings",
    "v09_taskbar", "window_tracker", "winreg",
}
CONFIG_EXPORTS = {
    "DEFAULT", "MAX_PINS", "Path", "THEMES", "config_path", "json", "load",
    "normalize", "os", "path_key", "save",
}


class PhaseZeroSplitTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "GlassDesk desktop startup is Windows-only")
    def test_shims_desktop_mixins_and_launcher_remain_compatible(self):
        import app_startup
        import config
        import config_legacy
        import config_paths
        import v08
        from desktop_core import Desktop
        from desktop_dock import DockMixin
        from desktop_hotkeys import HotkeyMixin
        from desktop_island import IslandMixin
        from desktop_settings import SettingsMixin
        from desktop_taskbar import TaskbarMixin
        from desktop_tray import TrayMixin
        from desktop_windows import WindowsMixin

        for module, names in ((v08, V08_EXPORTS), (config, CONFIG_EXPORTS)):
            with self.subTest(module=module.__name__):
                self.assertEqual(names, {name for name in vars(module) if not name.startswith("_")})
        self.assertIs(v08.Desktop, Desktop)
        self.assertIs(v08.main, app_startup.main)
        self.assertIs(config.config_path, config_paths.config_path)
        for name in ("DEFAULT", "THEMES", "load", "normalize", "save"):
            self.assertIs(getattr(config, name), getattr(config_legacy, name))

        mixins = {DockMixin, HotkeyMixin, IslandMixin, SettingsMixin, TaskbarMixin, TrayMixin, WindowsMixin}
        self.assertEqual(set(Desktop.__mro__[1:-1]), mixins)
        methods = Counter()
        for cls in Desktop.__mro__[:-1]:
            class_node = ast.parse(inspect.getsource(cls)).body[0]
            methods.update(node.name for node in class_node.body
                           if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))
        self.assertEqual([name for name, count in methods.items() if count > 1], [])

        imported = subprocess.run(
            [sys.executable, "-c", "import v11"], cwd=SRC,
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(imported.returncode, 0, imported.stderr)
