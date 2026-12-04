import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import config
import native_glass
import window_tracker as tracker
from glassdesk import GlassDesk

class TrackingTests(unittest.TestCase):
    def test_exact_path_and_multiple_windows(self):
        windows=[tracker.Window(1,10,r'C:\Program Files\Chrome\chrome.exe','One'),tracker.Window(2,10,r'C:\Program Files\Chrome\chrome.exe','Two'),tracker.Window(3,11,r'D:\Other\chrome.exe','Other')]
        self.assertEqual([w.hwnd for w in tracker.matches(r'c:/program files/chrome/CHROME.EXE',windows)],[1,2])
        self.assertEqual(tracker.matches('',windows),[])
    def test_config_migration(self):
        old={'dock_position':'bottom','shortcuts':[{'name':'Chrome','path':r'C:\Chrome.exe'}]}
        cfg=config.normalize(old)
        self.assertEqual(cfg['shortcuts'],old['shortcuts']); self.assertEqual(cfg['dock_position'],'bottom')
        self.assertFalse(cfg['acrylic']); self.assertTrue(cfg['magnification'])
        self.assertFalse(config.normalize({'acrylic':False,'magnification':False})['magnification'])
    def test_non_windows_glass_fallback(self):
        with patch('native_glass.WINDOWS',False):
            a=native_glass.Acrylic(); self.assertFalse(a.sync(None,(20,20,0,0),True)); a.hide(); a.close()
    def test_resolve_direct_executable(self):
        p=r'C:\Apps\Discord.exe'
        with patch('window_tracker.WINDOWS',False): self.assertEqual(tracker.resolve_shortcuts([p,'x.lnk']),{p:p})

class DockTests(unittest.TestCase):
    @patch.object(GlassDesk, 'scan_windows')
    def test_animation_indicators_and_window_dispatch(self, _scan):
        with tempfile.TemporaryDirectory() as d:
            root=tk.Tk(); path=Path(d)/'settings.json'; config.save(config.normalize({'on_demand':False}),path); app=GlassDesk(root,path)
            try:
                app.cfg['builtins']=False
                path=r'C:\Chrome.exe'; link=r'C:\Chrome.lnk'
                app.pin({'name':'Chrome','path':link}); app.resolved[link]=path
                one=tracker.Window(100,42,path,'First window'); two=tracker.Window(200,42,path,'Second window')
                app.window_list=[one,two]; app.render()
                self.assertEqual(app.app_windows(link),[one,two])
                dots=[i for i in app.dock.canvas.find_all() if app.dock.canvas.type(i)=='oval' and app.dock.canvas.itemcget(i,'fill')==app.theme['accent']]
                self.assertEqual(len(dots),2)
                dock = app.dock
                key = dock.context[0][0]

                def finish_animation():
                    self.assertIsNotNone(dock.anim_id)
                    # Run each scheduled frame without pumping Tk's event loop.
                    for _ in range(20):
                        dock.win.after_cancel(dock.anim_id)
                        dock.animation_frame()
                        if dock.anim_id is None:
                            return
                    self.fail('Dock animation did not settle within 20 frames')

                dock.motion(SimpleNamespace(x=key[0]+20, y=key[1]+20))
                finish_animation()
                self.assertGreater(dock.mags.get(key, 1), 1.3)
                dock.leave(None)
                finish_animation()
                self.assertLess(dock.mags.get(key, 1), 1.05)
                with patch('window_tracker.activate',return_value=True) as focus, patch('platform_api.launch') as launch:
                    app.window_list=[one]; app.click_app(link); focus.assert_called_once_with(one); launch.assert_not_called()
                    app.window_list=[]; app.click_app(link); launch.assert_called_once_with('custom',link)
                    app.window_list=[one,two]
                    def select_second(menu,*_):
                        self.assertEqual(menu.entrycget(0,'label'),'First window'); self.assertEqual(menu.entrycget(1,'label'),'Second window'); menu.invoke(1)
                    with patch.object(tk.Menu,'tk_popup',select_second): app.click_app(link)
                    self.assertEqual(focus.call_args.args,(two,))
                app.cfg['magnification']=False; app.render(); self.assertFalse(app.cfg['magnification'])
            finally: app.exit()
