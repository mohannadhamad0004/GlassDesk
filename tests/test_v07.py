import os
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import config
from glassdesk import GlassDesk

class IndependentPanelTests(unittest.TestCase):
    @patch('hotkeys.Hotkeys.start')
    def test_panel_hide_and_restore(self, _start):
        with tempfile.TemporaryDirectory() as folder:
            root = tk.Tk()
            app = GlassDesk(root, Path(folder) / 'settings.json')
            try:
                # Deliver clicks synchronously and flush geometry without running
                # the overlay's timers or consuming native focus/input events.
                app.show_overlay()
                for position in ('top', 'bottom'):
                    with self.subTest(position=position):
                        app.cfg['dock_position'] = position
                        app.render()
                        root.update_idletasks()
                        width, height, _, y = app.notch.bounds
                        _, dock_height, _, dock_y = app.dock.bounds
                        gap = y - (dock_y + dock_height) if position == 'top' else dock_y - (y + height)
                        self.assertEqual(gap, 8)

                        app.notch.click(SimpleNamespace(x=width - 30, y=22))
                        root.update_idletasks()
                        self.assertTrue(app.summoned)
                        self.assertFalse(app.notch.win.winfo_ismapped())
                        self.assertTrue(app.dock.win.winfo_ismapped())
                        self.assertTrue(app.widget.win.winfo_ismapped())
                        self.assertFalse(app.handle.win.winfo_ismapped())
                        app.render()
                        root.update_idletasks()
                        self.assertFalse(app.notch.win.winfo_ismapped())

                        x, y, width, height = next(
                            bounds for bounds, action, _ in app.dock.targets if action == app.toggle
                        )
                        app.dock.click(SimpleNamespace(x=x + width // 2, y=y + height // 2))
                        root.update_idletasks()
                        self.assertTrue(app.notch.win.winfo_ismapped())
                        self.assertEqual(app.notch.bounds[1], 310)

                app.toggle()
                app.toggle_overlay()
                root.update_idletasks()
                for panel in (app.dock, app.notch, app.widget):
                    self.assertFalse(panel.win.winfo_ismapped())
                app.toggle_overlay()
                root.update_idletasks()
                self.assertTrue(app.notch.win.winfo_ismapped())
            finally:
                app.exit()

    @patch('hotkeys.Hotkeys.start')
    @patch('platform_api.foreground_pid')
    def test_on_demand_overlay_dismisses_after_foreground_changes(self, foreground_pid, _start):
        foreground_pid.return_value = os.getpid() + 1
        with tempfile.TemporaryDirectory() as folder:
            root = tk.Tk()
            app = GlassDesk(root, Path(folder) / 'settings.json')
            try:
                app.cfg['on_demand'] = True
                app.show_overlay()

                root.after_cancel(app.hotkey_timer)
                app.poll_hotkeys()
                self.assertTrue(app.summoned)

                foreground_pid.return_value += 1
                root.after_cancel(app.hotkey_timer)
                app.poll_hotkeys()
                self.assertFalse(app.summoned)
                root.update_idletasks()
                self.assertFalse(app.notch.win.winfo_ismapped())
            finally:
                app.exit()
    def test_panel_only_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            root=tk.Tk(); path=Path(d)/'settings.json'; config.save(config.normalize({'dock':False,'widget':False,'on_demand':False}),path); app=GlassDesk(root,path); root.update()
            try:
                app.toggle(); root.update(); self.assertFalse(app.notch.win.winfo_ismapped()); self.assertTrue(app.handle.win.winfo_ismapped())
                app.handle.canvas.event_generate('<Button-1>',x=40,y=15); root.update(); self.assertTrue(app.notch.win.winfo_ismapped()); self.assertFalse(app.handle.win.winfo_ismapped())
            finally: app.exit()
    def test_version_migration(self):
        old={'version':6,'opacity':88,'dock_position':'bottom','shortcuts':[{'name':'Snipping Tool','path':'shell:AppsFolder\\Microsoft.ScreenSketch_8wekyb3d8bbwe!App'}]}
        cfg=config.normalize(old); self.assertEqual(cfg['version'],7); self.assertEqual(cfg['opacity'],88); self.assertEqual(cfg['shortcuts'],old['shortcuts']); self.assertEqual(cfg['dock_position'],'bottom')
