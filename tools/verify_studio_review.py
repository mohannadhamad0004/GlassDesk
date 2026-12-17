"""Run against an extracted review folder. Uses temporary sample data only."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from statistics import median
import os

base=Path(sys.argv[1]).resolve()
sys.path.insert(0,str(base/"src"))
import studio_hub as hub
from PySide6.QtCore import QEventLoop,QTimer
import studio_bridge
import studio_model as m
import v09_settings
from types import SimpleNamespace

def run(root):
    app=hub.QApplication([])
    app.setStyle("Fusion")
    p=root/"profile.json"
    v09_settings.save(dict(dock_look="Studio",island_look="Focus",dock_icon=39,dock_spacing=8,
        dock_thickness=59,dock_transparency=61,dock_glass="Liquid",island_glass="Liquid",
        studio_history=True),p)
    w=hub.Studio(p)
    w.confirm=lambda _text: True
    w.show()
    try:
        for page in m.PAGES:
            w.goto(page)
            app.processEvents()
            assert w.active==page and not w.grab().isNull()
        assert w.preview.gpu and w.sample.gpu and not w.sample.failed
        assert not w.watch.isChecked() and not w.signals.isChecked()
        w.goto("Glass")
        w.preferences["lens_bend"].setValue(24)
        w.slot("day")
        assert m.schedule_values(p,8)["lens_bend"]==24
        w.save(w.design())
        assert v09_settings.load(p)["lens_bend"]==24
        w.goto("History")
        assert w.revisions.count()==1
        w.restore_version()
        assert v09_settings.load(p)["lens_bend"]==16
        w.goto("Workspaces")
        w.workspace_name.setText("QA")
        w.save_workspace()
        w.preset("Focus")
        assert v09_settings.load(p)["dock_look"]=="Focus"
        w.restore_layout()
        assert v09_settings.load(p)["dock_look"]=="Studio"
        w.delete_layout()
        assert not w.spaces
        w.search.setText("25*48")
        w.run_command()
        assert "1200" in w.status.text()
        w.search.setText("timer 3m")
        w.run_command()
        assert w.tasks.count()==1
        d=SimpleNamespace(cfg=w.cfg,search_panel=True,path=p,island=SimpleNamespace(visible=False,prepared=False))
        studio_bridge.tick(d)
        assert "Timer" in d.activity_label
        w.remove_timer()
        w.add_timer(None)
        assert "Stopwatch" in w.tasks.item(0).text()
        w.goto("Clipboard")
        w.clips.add("Text","Example","Example")
        w.refresh_clips()
        w.cliplist.setCurrentRow(0)
        w.pin_clip()
        assert w.clips.items[0]["pin"]
        w.clear_clips()
        assert not w.clips.items
        w.goto("Files")
        image=root/"generated.png"
        assert w.grab().save(str(image))
        from shelf_store import ShelfStore
        shelf=ShelfStore(p.with_name("shelf.json"))
        w.files.add_paths(shelf.add([str(image)]))
        assert w.files.count()==1
        w.work(lambda progress:m.export_files([image],root,"JPEG","Sample",progress))
        end=perf_counter()+8
        while w.jobs and perf_counter()<end:
            app.processEvents()
        assert not w.jobs and list(Path(w.destination).glob("*.jpeg"))
        w.transfer=(image,image.stat().st_size)
        w.file_progress()
        assert "100%" in w.watch_label.text()
        w.files.selectAll()
        w.remove_files()
        assert image.is_file() and shelf.load()==[str(image)]
        print("Studio workflows passed",flush=True)
        from liquid_layer import configure
        import v08_native as n
        import v08_dock as dock
        n.gdiplus_ready()
        s=dock.DockSurface("Native review test",lambda s,c:None,role="dock")
        try:
            s.style("#15202e",39,18,"#15202e",None,None,"dark")
            s.prepare(649,59,1)
            configure(s,{"dock_glass":"Liquid"},2)
            layer=s.optical_layer
            assert layer and layer.texture.size==(649,59)
            gpu=layer.gpu
            photo=w.preview.image
            times=[]
            for i in range(140):
                t=perf_counter()
                gpu.draw((649,59),1.,18,(i*4,20),(16,13,84),photo,(0,0,1/photo[0],1/photo[1]),liquid=True)
                gpu.publish(layer.texture)
                pixels=gpu.preview_pixels()
                times.append(1000*(perf_counter()-t))
            assert 0 < pixels[(649*28+120)*4+3] < 255
            t=sorted(times[20:])
            print("D3D draw + publish + test readback, 120 frames after 20 warmups. Median and p95 ms",round(median(t),3),round(t[113],3))
        finally:
            s.close()
    finally:
        w.close()

if __name__=="__main__":
    with TemporaryDirectory() as root:
        run(Path(root))
