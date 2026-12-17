import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import studio_model as m
import v09_settings as settings
import liquid_layer as layer
import studio_windows as win


class Review(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.profile=self.root/"profile.json"

    def test_old_profile(self):
        cfg=settings.normalize({"dock_icon":39,"dock_look":"Studio","dock_thickness":59,
            "dock_transparency":61,"island_look":"Focus","island_levels":True})
        self.assertEqual((cfg["dock_glass"],cfg["island_glass"]),("Original","Original"))
        self.assertFalse(cfg["studio_history"] or cfg["stack_previews"])
        self.assertEqual((cfg["dock_thickness"],cfg["dock_icon"],cfg["dock_transparency"]),(59,39,61))
        self.assertTrue(cfg["island_levels"])

    def test_material_roundtrip(self):
        cfg={"dock_glass":"Wallpaper","island_glass":"Lighting","lens_bend":55,
             "lens_light":-2,"lens_width":50,"graphics_policy":"Quality"}
        settings.save(cfg,self.profile)
        saved=settings.load(self.profile)
        self.assertEqual([saved[k] for k in cfg],["Wallpaper","Lighting",34,0,24,"Quality"])
        self.assertEqual(settings.normalize({"dock_glass":[]})["dock_glass"],"Original")

    def test_profile_history(self):
        for n in range(24):
            settings.save({"studio_history":True,"dock_icon":20+n},self.profile)
        revisions=m.history(self.profile)
        self.assertEqual(len(revisions),20)
        self.assertEqual(m.read(revisions[0],{})["dock_icon"],42)
        settings.save({"studio_history":False},self.profile)
        self.assertEqual(m.history(self.profile),revisions)

    def test_no_backup_on_failed_save(self):
        settings.save({"studio_history":True},self.profile)
        with patch("v08_settings.os.replace",side_effect=OSError("busy")), self.assertRaises(OSError):
            settings.save({"studio_history":True,"dock_look":"Focus"},self.profile)
        self.assertFalse(m.history(self.profile))

    def test_partial_restore(self):
        data=settings.normalize({"island_levels":True,"taskbar_mode":"GlassDesk Only"})
        self.assertFalse({"taskbar_mode","overlay_hotkey","island_levels","weather_city"} & set(m.select_values(data,"Workspace")))

    def test_arithmetic(self):
        self.assertEqual(m.calculate("25*48"),"1200")
        for bad in ("1/0","2**1000","__import__('os')","[1]*100","9"*100,"1+float('inf')"):
            self.assertIsNone(m.calculate(bad))

    def test_commands(self):
        self.assertEqual(m.command(">timer 25m")[:2],("timer",1500))
        self.assertEqual(m.command("brightness 40%")[:2],("brightness",40))
        self.assertEqual(m.command(">clip")[1],"Clipboard")
        for bad in ("shutdown now","timer 0s","timer 25h","volume 101","shutdown 5m && calc"):
            self.assertIsNone(m.command(bad))

    def test_activities(self):
        with patch("studio_model.time.time",return_value=100):
            m.add_activity(self.profile,"Test",12)
            m.add_activity(self.profile,"Watch")
        rows=m.read(m.child(self.profile,"activities.json"),[])
        self.assertEqual(m.activity_text(rows,106),["Test  00:06","Watch  00:06"])
        self.assertIn("Done",m.activity_text(rows,113)[0])
        self.assertEqual(m.activity_text(rows,200),["Watch  01:40"])

    def test_clipboard(self):
        clips=m.Clips()
        clips.add("Text","pinned","pinned")
        clips.items[0]["pin"]=True
        for i in range(30):
            clips.add("Text",str(i),str(i))
        self.assertEqual(len(clips.items),24)
        with patch("studio_model.time.monotonic",return_value=1e12):
            clips.expire()
        self.assertEqual([c["value"] for c in clips.items],["pinned"])

    def test_archive_duplicates(self):
        p=self.root/"file.txt"
        p.write_bytes(b"data")
        dest=m.export_files([p,p],self.root,"Zip","Test")
        with ZipFile(dest/"Collection.zip") as z:
            self.assertEqual(len(set(z.namelist())),2)
            self.assertEqual(z.read("file.txt"),b"data")
        output=m.export_files([p],self.root,"Rename copies","Batch")
        self.assertEqual((output/"Batch-001.txt").read_bytes(),p.read_bytes())
        with self.assertRaises(ValueError):
            m.export_files([p],self.root,"Zip","../outside")

    def test_power(self):
        self.assertEqual([layer.quality("Adaptive",False,a,b) for a,b in ((1,75),(0,76),(0,10))],[2,1,0])
        self.assertEqual(layer.quality("Quality",True,1,100),0)
        self.assertEqual(layer.quality("Economy",False,1,100),0)

    def test_window_fit(self):
        self.assertEqual(win.rect((-1920,0,1920,1080),(.5,0,.5,1)),(-960,0,960,1080))
        self.assertEqual(win.rect((0,0,800,600),(-1,5,2,3)),(0,0,800,600))

    def test_refuse_stale_window(self):
        with patch.object(win.wt,"same_owner",return_value=False),self.assertRaises(ValueError):
            win.pin(None,True)

    def test_native_layer(self):
        import v08_dock as dock
        import v08_native as n
        n.gdiplus_ready()
        surface=dock.DockSurface("Studio test",lambda s,c:None,role="dock")
        try:
            surface.style("#15202e",39,18,"#15202e",None,None,"dark")
            surface.prepare(649,59,1)
            layer.configure(surface,{"dock_glass":"Lighting"},2)
            active=surface.optical_layer
            self.assertIsNotNone(active)
            buf=active.gpu.preview_pixels()
            self.assertEqual(buf[(649*28+255)*4+3],0)
            self.assertGreater(buf[350*4+3],0)
            self.assertEqual(active.texture.size,(649,59))
            photo=(64,64,bytes([255,20,100,255,0,200,100,255])*2048)
            with patch.object(layer,"source",return_value=(photo,(0,0,.001,.015),False)):
                layer.configure(surface,{"dock_glass":"Wallpaper"},2)
                self.assertNotEqual(buf,active.gpu.preview_pixels())
                for scale in (1.25,1.5,2):
                    surface.prepare(59,649,scale)
                    layer.sync(surface)
                    self.assertEqual(active.texture.size,(round(59*scale),round(649*scale)))
            layer.configure(surface,{"dock_glass":"Lighting"},0)
            self.assertIsNone(surface.optical_layer)
            self.assertTrue(surface.glass)
            surface.style("#15202e",39,18,"#15202e","high contrast",None,"dark")
            layer.configure(surface,{"dock_glass":"Lighting"},2)
            self.assertIsNone(surface.optical_layer)
        finally:
            surface.close()


if __name__=="__main__":
    unittest.main()
