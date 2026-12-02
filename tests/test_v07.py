import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import config
from glassdesk import GlassDesk

class IndependentPanelTests(unittest.TestCase):
    def test_panel_hide_and_restore(self):
        with tempfile.TemporaryDirectory() as d:
            root=tk.Tk(); app=GlassDesk(root,Path(d)/'settings.json'); root.update()
            try:
                app.show_overlay(); root.update()
                for position in ('top','bottom'):
                    app.cfg['dock_position']=position; app.render(); root.update()
                    w,h,x,y=app.notch.bounds; dw,dh,dx,dy=app.dock.bounds
                    self.assertEqual(y-(dy+dh) if position=='top' else dy-(y+h),8)
                    app.notch.canvas.event_generate('<Button-1>',x=w-30,y=22); root.update()
                    self.assertTrue(app.summoned)
                    self.assertFalse(app.notch.win.winfo_ismapped())
                    self.assertTrue(app.dock.win.winfo_ismapped())
                    self.assertTrue(app.widget.win.winfo_ismapped())
                    self.assertFalse(app.handle.win.winfo_ismapped())
                    app.render(); root.update()
                    self.assertFalse(app.notch.win.winfo_ismapped())
                    key=next(k for k,action,_ in app.dock.targets if action==app.toggle)
                    app.dock.canvas.event_generate('<Button-1>',x=key[0]+20,y=key[1]+20); root.update()
                    self.assertTrue(app.notch.win.winfo_ismapped()); self.assertEqual(app.notch.bounds[1],310)
                app.toggle(); app.toggle_overlay(); root.update()
                self.assertFalse(app.dock.win.winfo_ismapped()); self.assertFalse(app.notch.win.winfo_ismapped()); self.assertFalse(app.widget.win.winfo_ismapped())
                app.toggle_overlay(); root.update(); self.assertTrue(app.notch.win.winfo_ismapped())
            finally: app.exit()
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
