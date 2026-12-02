import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import config, clock_model
from glassdesk import GlassDesk

class ClockTests(unittest.TestCase):
    def test_format(self):
        now=datetime(2026,12,2,16,5,7)
        self.assertEqual(clock_model.time_text(now,'12',True),'4:05:07 PM')
        self.assertEqual(clock_model.time_text(now,'24',False),'16:05')
        self.assertEqual(clock_model.date_text(now,'iso'),'2026-12-02')
        self.assertEqual(clock_model.time_text(now.replace(hour=0),'12'),'12:05 AM')
    def test_calendar(self):
        self.assertEqual(clock_model.month_shift(2026,12,1),(2027,1))
        self.assertEqual(clock_model.month_shift(2026,1,-1),(2025,12))
        self.assertEqual(clock_model.month_rows(2026,12)[0],[0,1,2,3,4,5,6])
        self.assertEqual(clock_model.month_rows(2026,12,True)[0],[0,0,1,2,3,4,5])
        self.assertEqual(len(clock_model.month_rows(2026,12)),6)
    def test_migration(self):
        cfg=config.normalize({'acrylic':True,'opacity':94,'widget':False,'shortcuts':[{'name':'Chrome','path':'chrome.exe'}]})
        self.assertFalse(cfg['acrylic']); self.assertEqual(cfg['opacity'],100); self.assertFalse(cfg['widget']); self.assertEqual(len(cfg['shortcuts']),1)
        cfg=config.normalize({'version':5,'opacity':95,'clock_format':'12','clock_seconds':True,'clock_mode':'compact','date_format':'iso'})
        self.assertEqual(config.normalize(cfg),cfg)
    def test_ui(self):
        with tempfile.TemporaryDirectory() as d:
            root=tk.Tk(); path=Path(d)/'settings.json'; config.save(config.normalize({'on_demand':False}),path); app=GlassDesk(root,path); root.update()
            try:
                self.assertTrue(app.widget.win.winfo_ismapped())
                app.expanded=True; app.render(); root.update()
                self.assertFalse(app.notch.glass)
                app.clock_change('clock_format','12'); app.clock_change('clock_seconds',True)
                self.assertTrue(config.load(app.settings_path)['clock_seconds'])
                self.assertEqual(config.load(app.settings_path)['clock_format'],'12')
                app.move_month(1); self.assertIsNotNone(app.clock_month); app.today(); self.assertIsNone(app.clock_month)
                app.clock_change('clock_mode','compact'); self.assertEqual(app.widget.bounds[1],135)
                app.clock_change('clock_side','left'); self.assertEqual(app.widget.bounds[2],14)
                app.toggle_clock(); root.update(); self.assertFalse(app.widget.win.winfo_ismapped())
                app.toggle_clock(); root.update(); self.assertTrue(app.widget.win.winfo_ismapped())
                app.open_clock_settings(); root.update(); self.assertTrue(app.clock_settings_win.winfo_ismapped())
            finally: app.exit()
