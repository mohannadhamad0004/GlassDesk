import json
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import config
import app_catalog
import windows_icons
import platform_api
from glassdesk import GlassDesk

class ConfigTest(unittest.TestCase):
    def test_defaults_and_bad_values(self):
        self.assertEqual(config.normalize(None)['theme'],'Midnight')
        cfg=config.normalize({'theme':'bad','opacity':200,'dock':False,'notch':False,'shortcuts':['bad']})
        self.assertEqual(cfg['opacity'],100); self.assertTrue(cfg['notch']); self.assertEqual(cfg['shortcuts'],[])
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'nested'/'settings.json'; c=config.normalize({'theme':'Ocean','widget':True}); config.save(c,p); self.assertEqual(config.load(p),c)
            p.write_text('{broken'); self.assertEqual(config.load(p),config.normalize({}))
    def test_position(self):
        self.assertEqual(config.normalize({})['dock_position'],'top')
        self.assertEqual(config.normalize({'dock_position':'bottom'})['dock_position'],'bottom')
        self.assertEqual(config.normalize({'dock_position':'left'})['dock_position'],'top')
    def test_shortcuts_limit(self):
        self.assertEqual(len(config.normalize({'shortcuts':[{'name':'a','path':str(i)} for i in range(30)]})['shortcuts']),24)
        self.assertEqual(len(config.normalize({'shortcuts':[{'name':'a','path':'b'}]*8})['shortcuts']),1)
    def test_metrics(self):
        m=platform_api.Metrics(); _,ram=m.read(); time.sleep(.05); cpu,ram2=m.read()
        for value in (ram,cpu,ram2): self.assertIsNotNone(value); self.assertTrue(0<=value<=100)
    def test_agents(self): self.assertIsInstance(platform_api.agent_processes(),list)
    def test_invalid_launch(self):
        with self.assertRaises(ValueError): platform_api.launch('bad')
        with self.assertRaises(OSError): platform_api.launch('custom','missing.exe')

class CatalogTest(unittest.TestCase):
    def test_discovery_and_search(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'Visual Studio.lnk').touch(); (root/'Steam.lnk').touch(); (root/'Uninstall Steam.lnk').touch()
            self.assertEqual([i['name'] for i in app_catalog.discover([root])],['Steam','Visual Studio'])
            self.assertEqual(app_catalog.search(app_catalog.discover([root]),'visual studio')[0]['name'],'Visual Studio')
    def test_pin_reorder_and_duplicate(self):
        pins=[]; self.assertTrue(app_catalog.add_pin(pins,{'name':'Chrome','path':'chrome.exe'})); self.assertFalse(app_catalog.add_pin(pins,{'name':'Duplicate','path':'CHROME.EXE'}))
        app_catalog.add_pin(pins,{'name':'Discord','path':'discord.exe'}); self.assertEqual(app_catalog.move_pin(pins,1,-1),0); self.assertEqual(pins[0]['name'],'Discord')
        for i in range(22): app_catalog.add_pin(pins,{'name':str(i),'path':str(i)})
        with self.assertRaises(ValueError): app_catalog.add_pin(pins,{'name':'overflow','path':'overflow'})
    def test_png(self):
        import struct
        png=windows_icons.png_rgba(1,1,b'\xff\x00\x00\xff'); self.assertEqual(png[:8],b'\x89PNG\r\n\x1a\n'); self.assertEqual(struct.unpack('>II',png[16:24]),(1,1))

class UITest(unittest.TestCase):
    def test_overlay_interactions(self):
        with tempfile.TemporaryDirectory() as d:
            root=tk.Tk(); path=Path(d)/'settings.json'; config.save(config.normalize({'widget':False,'on_demand':False}),path); app=GlassDesk(root,path); root.update()
            self.assertTrue(app.dock.win.winfo_ismapped()); self.assertTrue(app.notch.win.winfo_ismapped()); self.assertFalse(app.widget.win.winfo_ismapped())
            self.assertTrue(app.expanded); self.assertEqual(app.notch.bounds[1],310)
            with patch('platform_api.media') as media:
                key=app.notch.targets[3][0]; app.notch.canvas.event_generate('<Button-1>',x=key[0]+5,y=key[1]+5); root.update(); media.assert_called_once_with('play')
            app.cfg['widget']=True; app.cfg['theme']='Violet'; app.render(); root.update(); self.assertTrue(app.widget.win.winfo_ismapped())
            self.assertEqual(app.cfg['dock_position'],'top')
            self.assertEqual(app.dock.bounds[3],8)
            self.assertGreater(app.notch.bounds[3],app.dock.bounds[3]+app.dock.bounds[1])
            app.flip_dock(); root.update(); self.assertEqual(app.cfg['dock_position'],'bottom'); self.assertGreater(app.dock.bounds[3],root.winfo_screenheight()//2)
            app.flip_dock(); root.update(); self.assertEqual(app.cfg['dock_position'],'top')
            with patch('platform_api.taskbar_autohide',return_value=False) as api:
                self.assertTrue(app.set_taskbar_hidden(True)); self.assertFalse(app.taskbar_original)
                self.assertTrue(app.set_taskbar_hidden(False)); self.assertIsNone(app.taskbar_original)
                self.assertEqual([c.args for c in api.call_args_list],[(),(True,),(False,)])
            app.open_settings(); root.update(); self.assertTrue(app.settings_win.winfo_ismapped())
            app.open_library(); root.update(); self.assertTrue(app.library_win.winfo_ismapped())
            app.pin({'name':'Chrome','path':'chrome.exe'}); app.pin({'name':'Steam','path':'steam.exe'}); app.reorder(1,-1)
            self.assertEqual(config.load(app.settings_path)['shortcuts'][0]['name'],'Steam')
            with patch('platform_api.launch') as launch:
                key=app.dock.context[0][0]; app.dock.canvas.event_generate('<Button-1>',x=key[0]+5,y=key[1]+5); root.update(); launch.assert_called_once_with('custom','steam.exe')
            app.unpin(0); self.assertEqual(app.cfg['shortcuts'][0]['name'],'Chrome')
            for i in range(22): app.pin({'name':str(i),'path':str(i)})
            self.assertLessEqual(app.dock.bounds[0],root.winfo_screenwidth()); app.next_page(3); self.assertGreater(app.dock_page,0)
            app.library_win.destroy()
            app.persist(); self.assertEqual(config.load(app.settings_path)['theme'],'Violet')
            app.cfg['dock']=False; app.render(); root.update(); self.assertFalse(app.dock.win.winfo_ismapped())
            with patch('platform_api.taskbar_autohide',side_effect=[False, OSError('failed'), False]) as api:
                self.assertFalse(app.set_taskbar_hidden(True)); self.assertIsNone(app.taskbar_original)
                self.assertEqual(app.taskbar_error,'failed')
            with patch('platform_api.taskbar_autohide',return_value=True) as api:
                self.assertTrue(app.set_taskbar_hidden(True)); app.exit()
                self.assertEqual([c.args for c in api.call_args_list],[(),(True,),(True,)])
            self.assertFalse(app.running)

if __name__=='__main__': unittest.main()
