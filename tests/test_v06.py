import json
import os
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import app_catalog, config, hotkeys, platform_api
from glassdesk import GlassDesk

class NewFeatures(unittest.TestCase):
    def test_win_tap(self):
        state=hotkeys.WinTap(); win=0x5B
        self.assertEqual(state.event(win,True),(True,None,False))
        self.assertEqual(state.event(win,True),(True,None,False))
        self.assertEqual(state.event(win,False),(True,None,True))
        self.assertEqual(state.event(win,True),(True,None,False))
        self.assertEqual(state.event(0x45,True),(False,win,False))
        self.assertEqual(state.event(win,False),(False,None,False))
        self.assertEqual(state.event(win,True,False),(False,None,False))
        self.assertEqual(state.event(win,False,False),(False,None,False))
    def test_win_chord_modifiers(self):
        state=hotkeys.WinTap(); win=0x5B
        self.assertEqual(state.event(win,True,modifier=True),(False,None,False))
        self.assertEqual(state.event(win,False),(False,None,False))
        state.event(win,True)
        self.assertEqual(state.event(0x5C,True),(False,win,False))
        self.assertEqual(state.event(win,False),(False,None,False))
        self.assertEqual(state.event(0x5C,False),(False,None,False))
    def test_catalog(self):
        data=[{'Name':'Snipping Tool','AppID':'Microsoft.ScreenSketch_8wekyb3d8bbwe!App'},{'Name':'Spotify','AppID':'SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify'},{'Name':'Invalid','AppID':'bad\\foo'}]
        apps=app_catalog.start_apps_from_json(json.dumps(data)); self.assertEqual(len(apps),2)
        self.assertTrue(app_catalog.is_app_id(apps[0]['path']))
        self.assertEqual(app_catalog.search(apps,'snip')[0]['name'],'Snipping Tool')
        self.assertEqual(app_catalog.start_apps_from_json(json.dumps(data[0])),apps[:1])
        with patch('app_catalog.start_apps',return_value=apps):
            self.assertTrue(any(x['name']=='Spotify' for x in app_catalog.discover()))
        with patch('platform_api.WINDOWS',True),patch('platform_api.subprocess.Popen') as launch:
            platform_api.launch('custom',apps[0]['path']); launch.assert_called_once_with(['explorer.exe',apps[0]['path']], cwd=str(Path.home()))
    def test_windows_launch_directories(self):
        home = str(Path.home())
        with patch('platform_api.subprocess.Popen') as spawn:
            for action in ('terminal', 'files'):
                platform_api.launch(action)
                self.assertEqual(spawn.call_args.kwargs['cwd'], home)
        with patch('platform_api.os.startfile') as launch:
            for action, target in [('browser', None), ('custom', sys.executable)]:
                platform_api.launch(action, target)
                self.assertEqual(launch.call_args.kwargs['cwd'], home)

    def test_links(self):
        for url in ('https://open.spotify.com','https://apps.microsoft.com/detail/9abc','ms-windows-store://pdp/?productid=9abc'):
            self.assertTrue(app_catalog.is_web_link(url))
        for url in ('javascript:alert(1)','file:///c:/foo','https://','https://example.com/a b'):
            self.assertFalse(app_catalog.is_web_link(url))
        with patch('platform_api.WINDOWS', False), patch('platform_api.webbrowser.open') as launch:
            platform_api.launch('custom','https://open.spotify.com'); launch.assert_called_once_with('https://open.spotify.com')
        saved=config.normalize({'version':5,'opacity':90,'shortcuts':[{'name':'Spotify','path':'https://open.spotify.com'}]}); self.assertEqual(saved['opacity'],90); self.assertTrue(saved['on_demand']); self.assertEqual(saved['shortcuts'][0]['path'],'https://open.spotify.com')
    @patch('hotkeys.Hotkeys.start')
    def test_on_demand_layout(self, _start):
        with tempfile.TemporaryDirectory() as folder:
            root = tk.Tk()
            app = GlassDesk(root, Path(folder) / 'settings.json')
            try:
                # Let Tk map the windows without delivering input or polling focus.
                root.update_idletasks()
                self.assertFalse(app.dock.win.winfo_ismapped())
                self.assertTrue(app.handle.win.winfo_ismapped())
                app.handle.click(SimpleNamespace(x=40, y=15))
                root.update_idletasks()
                self.assertTrue(app.summoned)
                self.assertTrue(app.expanded)
                self.assertTrue(app.dock.win.winfo_ismapped())
                self.assertFalse(app.handle.win.winfo_ismapped())
                self.assertGreater(app.notch.bounds[3], app.dock.bounds[3] + app.dock.bounds[1])

                app.flip_dock()
                root.update_idletasks()
                self.assertLess(app.notch.bounds[3] + app.notch.bounds[1], app.dock.bounds[3])
                app.notch.click(SimpleNamespace(x=app.notch.bounds[0] - 20, y=22))
                root.update_idletasks()
                self.assertTrue(app.summoned)
                self.assertFalse(app.notch.win.winfo_ismapped())
                app.hide_overlay()
                root.update_idletasks()
                self.assertFalse(app.summoned)

                app.toggle_overlay()
                root.update_idletasks()
                self.assertTrue(app.summoned)
                with patch('platform_api.launch') as launch:
                    app.act('custom', 'https://open.spotify.com')
                    launch.assert_called_once_with('custom', 'https://open.spotify.com')
                root.update_idletasks()
                self.assertFalse(app.summoned)
                self.assertFalse(app.widget.win.winfo_ismapped())

                app.show_overlay()
                app.last_foreground = os.getpid() + 1
                with patch('platform_api.foreground_pid', return_value=os.getpid() + 2):
                    root.after_cancel(app.hotkey_timer)
                    app.poll_hotkeys()
                root.update_idletasks()
                self.assertFalse(app.summoned)
            finally:
                app.exit()
