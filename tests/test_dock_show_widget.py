from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(sys.platform == "win32", "native widgets are Windows-only")
class DockShowWidgetTests(unittest.TestCase):
    def test_dock_menu_restores_hidden_widget_at_saved_position(self):
        import v08_dock
        import v08_widgets
        import v09_settings

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        path = Path(self.enterContext(TemporaryDirectory())) / "profile.json"
        display = v08_widgets._Display("test", (0, 0, 1280, 800), (0, 0, 1280, 760), 1)
        self.enterContext(patch.object(v08_widgets, "_displays", return_value=[display]))
        self.enterContext(patch.object(v08_dock.shell, "system_status", return_value=("Power", "Network")))
        saved = dict(screen_x=420, screen_y=170, display=display.device, w=220, h=112, locked=True)
        cfg = v09_settings.load(path)
        cfg.update(widget=True, widget_layout={name: {"show": True} for name in v08_widgets.settings.WIDGETS})
        cfg["widget_layout"]["Clock"].update(saved)
        v09_settings.save(cfg, path)

        desktop = SimpleNamespace(root=root, edition=v09_settings, path=path, cfg=cfg,
                                  area=display.work, scale=display.scale, summoned=True,
                                  island_controller=SimpleNamespace(fullscreen=False),
                                  open_settings=Mock(), sync_widget_controls=Mock())

        def apply_settings(profile, *, save):
            if save:
                v09_settings.save(profile, path)
            desktop.cfg = profile
            desktop.widgets.layout()

        desktop.apply_settings = apply_settings
        with (patch.object(v08_widgets.native, "Surface", side_effect=lambda *args: Mock(widget_hover=None)),
              patch.object(v08_dock.shell, "Worker"), patch.object(v08_dock.shell, "allow_drop")):
            desktop.widgets = v08_widgets.Widgets(desktop)
            dock = v08_dock.Dock(desktop)
        dock.popup = Mock()
        clock = desktop.widgets.surfaces["Clock"]

        desktop.widgets.layout()
        self.assertEqual(clock.place.call_args.args[:5], (420, 170, 220, 112, 1))
        clock.place.reset_mock()
        desktop.widgets.hide("Clock")
        clock.hide.assert_called_once_with()
        clock.place.assert_not_called()

        dock.controls()
        menu = dock.popup.call_args.args[0]
        self.assertEqual(menu.type("Show widget"), "cascade")
        submenu = menu.nametowidget(menu.entrycget("Show widget", "menu"))
        self.assertEqual(submenu.index("end"), 0)
        self.assertEqual(submenu.entrycget(0, "label"), "Clock")
        submenu.invoke("Clock")

        self.assertTrue(desktop.widgets.shown("Clock"))
        clock.place.assert_called_once()
        self.assertEqual(clock.place.call_args.args[:5], (420, 170, 220, 112, 1))
        self.assertEqual(v09_settings.load(path)["widget_layout"]["Clock"], dict(saved, show=True))
        dock.controls()
        menu = dock.popup.call_args.args[0]
        cascades = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)
                    if menu.type(i) == "cascade"]
        self.assertNotIn("Show widget", cascades)
