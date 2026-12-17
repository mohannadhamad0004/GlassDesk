"""Studio tools. No access to clipboard contents or window list before user action."""
from datetime import datetime
from pathlib import Path
import os
import time
import subprocess
import re

from PySide6.QtCore import Qt,QThread,Signal,QMimeData,QUrl,QTimer
from PySide6.QtGui import QImage,QGuiApplication
from PySide6.QtWidgets import (QCheckBox,QLineEdit,QListWidget,QListWidgetItem,QFileDialog,
    QSpinBox,QPlainTextEdit,QAbstractItemView,QInputDialog,QComboBox,QProgressBar)
from shelf_store import ShelfStore
import studio_model as m
import studio_windows as win
import v09_settings as settings


class Batch(QThread):
    progress=Signal(int)
    result=Signal(str,bool)

    def __init__(self,task):
        super().__init__()
        self.task=task

    def run(self):
        try:
            value=self.task(self.progress.emit)
            self.result.emit(str(value),True)
        except Exception as exc:
            self.result.emit(str(exc),False)


class FileList(QListWidget):
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setMinimumHeight(160)

    def dragEnterEvent(self,e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dragMoveEvent(self,e):
        self.dragEnterEvent(e)

    def dropEvent(self,e):
        self.add_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
        e.acceptProposedAction()

    def add_paths(self,paths):
        for path in paths:
            if path and Path(path).is_file() and not self.findItems(path,Qt.MatchExactly):
                self.addItem(path)


def ocr(path):
    # Local WinRT OCR via Windows PowerShell. Never interpolate the selected filename as code.
    script=Path(__file__).with_name("studio_ocr.ps1").read_text(encoding="utf-8")
    host=Path(os.environ["SystemRoot"])/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    result=subprocess.run([str(host),"-NoProfile","-NonInteractive","-Command",script],
        env={**os.environ,"GLASSDESK_SELECTED_IMAGE":str(path)},capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,timeout=40)
    if result.returncode:
        raise ValueError("Local OCR unavailable. Check Windows OCR languages and use a supported image.")
    return result.stdout.decode("utf-8-sig").strip() or "No text found."


def device_hints():
    """Windows usage records can be incomplete. Never interpret no entry as safe."""
    import winreg
    base=r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"
    def recent(key,depth):
        try:
            start=winreg.QueryValueEx(key,"LastUsedTimeStart")[0]
            end=winreg.QueryValueEx(key,"LastUsedTimeStop")[0]
            if type(start) is int and start>0 and end==0:
                return True
        except OSError:
            pass
        if depth:
            for i in range(min(winreg.QueryInfoKey(key)[0],256)):
                try:
                    with winreg.OpenKey(key,winreg.EnumKey(key,i)) as sub:
                        if recent(sub,depth-1):
                            return True
                except OSError:
                    continue
        return False
    active=[]
    for key,title in [("microphone","Mic"),("webcam","Camera")]:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,base+chr(92)+key) as root:
                if recent(root,2):
                    active.append(title)
        except OSError:
            pass
    return " + ".join(active)


class WindowList(QListWidget):
    def mimeData(self,items):
        data=QMimeData()
        data.setData("application/x-glassdesk-zone",b"position")
        return data


class Zones(QListWidget):
    def __init__(self,callback):
        super().__init__()
        self.callback=callback
        self.setAcceptDrops(True)
        self.setMaximumHeight(75)
        self.setFlow(QListWidget.LeftToRight)
        self.addItems(["Left half","Right half","Center","Full area","Mini","Saved zone"])
        self.setToolTip("Drag a window from the list onto a zone, or double-click a zone.")
        self.itemDoubleClicked.connect(lambda item:self.callback(self.row(item)))

    def dragEnterEvent(self,e):
        if e.source() is self.window().windowlist:
            e.acceptProposedAction()

    def dragMoveEvent(self,e):
        self.dragEnterEvent(e)

    def dropEvent(self,e):
        target=self.itemAt(e.position().toPoint())
        if target is not None and e.source() is self.window().windowlist:
            self.callback(self.row(target))
            e.setDropAction(Qt.CopyAction)
            e.accept()


class Tools:
    def page_activities(self,l):
        from studio_hub import label,row
        l.addWidget(label("Timers and reminders","section"))
        l.addWidget(label("Active items rotate every five seconds in the compact island. Volume and brightness indicators keep priority."))
        self.activity_name=QLineEdit(placeholderText="Activity or meeting name")
        self.minutes=QSpinBox()
        self.minutes.setRange(1,1440)
        self.minutes.setSuffix(" min")
        self.minutes.setValue(20)
        row(l,self.activity_name,self.minutes,self.button("Start timer",lambda:self.add_timer(self.minutes.value()*60),"primary"))
        row(l,self.button("Start stopwatch",lambda:self.add_timer(None)),
            self.button("Remind at…",self.reminder),None,self.button("Stop selected",self.remove_timer))
        self.tasks=QListWidget()
        self.tasks.setMinimumHeight(192)
        l.addWidget(self.tasks)
        self.power=QCheckBox("Notify on power connection and low battery changes")
        self.power.setChecked(self.cfg.get("power_notices",False))
        self.power.clicked.connect(lambda on:self.guard(lambda:self.save({"power_notices":on})))
        l.addWidget(self.power)
        l.addWidget(label("Timers use local time. Reminders require GlassDesk to be running. Watch a local file while Studio is open by entering its expected final size."))
        row(l,self.button("Watch file",self.watch_file),self.button("Stop watching",self.stop_watching),
            self.button("Bluetooth battery",self.device_battery),None)
        self.watch_label=label("No transfer selected.")
        self.devices=label("")
        l.addWidget(self.watch_label)
        l.addWidget(self.devices)
        self.signals=QCheckBox("Check Windows mic and camera activity hints this session")
        self.signals.toggled.connect(self.signal_toggle)
        self.signals_label=label("Windows may omit activity or keep stale entries. No audio or video is accessed.")
        l.addWidget(self.signals)
        l.addWidget(self.signals_label)
        row(l,label("Windows privacy"),self.button("Microphone",lambda:os.startfile("ms-settings:privacy-microphone")),
            self.button("Camera",lambda:os.startfile("ms-settings:privacy-webcam")),None)

    def signal_toggle(self,on):
        if on:
            self.check_sensors()
        else:
            self.signals_label.setText("Activity hints off.")
            if self.owner:
                m.storage.save_normalized({},m.child(self.profile,"sensors.json"))

    def check_sensors(self):
        if self.jobs or not self.signals.isChecked():
            return
        job=Batch(lambda progress:device_hints())
        self.jobs.add(job)
        job.result.connect(self.sensor_result)
        job.finished.connect(self.job_finished)
        job.start()

    def sensor_result(self,text,ok):
        if not self.signals.isChecked():
            return
        value=text+"  ·  Windows activity hint" if ok and text else ""
        self.signals_label.setText(value or "No current signal. Windows records can be incomplete.")
        if self.owner:
            m.storage.save_normalized({"time":time.time(),"label":value},m.child(self.profile,"sensors.json"))

    def device_battery(self):
        if self.jobs:
            raise ValueError("Wait for the current task.")
        def scan(progress):
            from system_controls import paired_devices
            return "    ·    ".join(i.name+"  "+str(i.battery)+"%" for i in paired_devices()
                             if i.connected and i.battery is not None) or "No connected device reported a battery level."
        self.devices.setText("Checking connected devices…")
        job=Batch(scan)
        self.jobs.add(job)
        job.result.connect(self.device_done)
        job.finished.connect(self.job_finished)
        job.start()

    def device_done(self,value,ok):
        self.devices.setText(value if ok else "Bluetooth battery information unavailable.")

    def watch_file(self):
        name=QFileDialog.getOpenFileName(self,"Select a growing local file")[0]
        if not name:
            return
        if not Path(name).drive.endswith(":"):
            raise ValueError("Select a local file.")
        mb,ok=QInputDialog.getDouble(self,"Expected final size","Size in MiB",1,.01,1000000,2)
        if ok:
            self.transfer=(Path(name),mb*1048576)
            self.file_progress()

    def stop_watching(self):
        self.transfer=None
        self.watch_label.setText("No transfer selected.")
        if self.owner:
            m.storage.save_normalized({},m.child(self.profile,"progress.json"))

    def file_progress(self):
        if not getattr(self,"transfer",None):
            return
        path,total=self.transfer
        try:
            amount=path.stat().st_size
        except OSError:
            self.stop_watching()
            self.watch_label.setText("File was moved or became unavailable.")
            return
        pct=min(100,int(100*amount/total))
        self.watch_label.setText(f"{path.name}   ·   {pct}% of expected size")
        if self.owner and not self.jobs:
            m.storage.save_normalized({"time":time.time(),"label":f"Transfer  ·  {pct}%"},
                    m.child(self.profile,"progress.json"))
        if pct==100:
            self.transfer=None

    def add_timer(self,seconds):
        name=self.activity_name.text().strip() or ("Stopwatch" if seconds is None else "Timer")
        m.add_activity(self.profile,name,seconds)
        self.activity_name.clear()
        self.refresh_activities()
        self.message("Activity started.")

    def reminder(self):
        t,ok=QInputDialog.getText(self,"Next reminder","Next local time in 24-hour format (HH:mm)")
        if ok:
            stamp=datetime.strptime(t.strip(),"%H:%M")
            now=datetime.now()
            target=now.replace(hour=stamp.hour,minute=stamp.minute,second=0,microsecond=0)
            self.add_timer((target-now).seconds or 86400)

    def refresh_activities(self):
        i=self.tasks.currentRow()
        self.tasks.clear()
        self.activity_rows=m.read(m.child(self.profile,"activities.json"),[])
        for item in self.activity_rows:
            if not isinstance(item,dict):
                continue
            text=m.activity_text([item],time.time())
            self.tasks.addItem(text[0] if text else str(item.get("name","Timer"))+"   ·   Finished")
        self.tasks.setCurrentRow(max(0,i))

    def remove_timer(self):
        i=self.tasks.currentRow()
        if i>=0:
            path=m.child(self.profile,"activities.json")
            data=m.read(path,[])
            if data==self.activity_rows:
                data.pop(i)
                m.storage.save_normalized(data,path)
            self.refresh_activities()

    def page_clipboard(self,l):
        from studio_hub import label,row
        l.addWidget(label("Private clipboard","section"))
        l.addWidget(label("Off by default. Only new copies are stored while enabled. Up to 24 items stay in memory. Turning this off or closing Studio clears them, including pins. Sensitive text can be copied by any app."))
        self.watch=QCheckBox("Remember new copies this session")
        self.watch.clicked.connect(lambda on:self.guard(lambda:self.capture(on)))
        self.ttl=QSpinBox()
        self.ttl.setRange(1,120)
        self.ttl.setValue(15)
        self.ttl.setSuffix(" min expiry")
        self.ttl.valueChanged.connect(lambda n:setattr(self.clips,"expiry",n*60))
        row(l,self.watch,None,self.ttl)
        self.filter=QLineEdit(placeholderText="Search clipboard history")
        self.filter.textChanged.connect(self.refresh_clips)
        l.addWidget(self.filter)
        self.cliplist=QListWidget()
        self.cliplist.setMinimumHeight(185)
        l.addWidget(self.cliplist)
        row(l,self.button("Copy selected",self.copy_clip,"primary"),self.button("Pin or unpin",self.pin_clip),
            self.button("Remove",self.delete_clip),None,self.button("Clear all",self.clear_clips))
        l.addWidget(label("Text is copied without formatting. Paste with Ctrl+V. Pinned items do not expire during this session. Windows history and other apps are independent."))
        self.block=QLineEdit(placeholderText="Ignore text containing these words, comma separated")
        l.addWidget(self.block)

    def capture(self,on):
        if on:
            self.connected=True
            QGuiApplication.clipboard().dataChanged.connect(self.record)
        else:
            self.stop_capture()

    def stop_capture(self):
        if getattr(self,"connected",False):
            QGuiApplication.clipboard().dataChanged.disconnect(self.record)
            self.connected=False
        self.clips.items.clear()
        self.refresh_clips()

    def record(self):
        if not self.watch.isChecked() or getattr(self,"writing",False):
            return
        data=QGuiApplication.clipboard().mimeData()
        if data is None or any("excludeclipboard" in fmt.lower() or "canincludeinclipboardhistory" in fmt.lower()
                               or "password" in fmt.lower() for fmt in data.formats()):
            return
        if data.hasUrls() and all(u.isLocalFile() for u in data.urls()):
            files=[u.toLocalFile() for u in data.urls()][:64]
            self.clips.add("Files",files,", ".join(Path(f).name for f in files))
        elif data.hasImage():
            image=QGuiApplication.clipboard().image()
            if 0<image.sizeInBytes()<=6*1024*1024:
                self.clips.add("Image",image.copy(),f"{image.width()} × {image.height()}")
        elif data.hasText():
            text=data.text()
            if any(w.strip().lower() in text.lower() for w in self.block.text().split(",") if w.strip()):
                return
            self.clips.add("Text",text," ".join(text.split()))
        self.refresh_clips()

    def refresh_clips(self,*args):
        self.clips.expire()
        self.cliplist.clear()
        for i,item in enumerate(self.clips.items):
            if self.filter.text().casefold() in item["label"].casefold():
                line=QListWidgetItem(("★   " if item["pin"] else "")+item["kind"]+"    "+item["label"])
                line.setData(Qt.UserRole,i)
                self.cliplist.addItem(line)

    def clip_index(self):
        item=self.cliplist.currentItem()
        if item is None:
            raise ValueError("Select a clipboard entry.")
        return item.data(Qt.UserRole)

    def copy_clip(self):
        item=self.clips.items[self.clip_index()]
        clip=QGuiApplication.clipboard()
        self.writing=True
        try:
            if item["kind"]=="Text":
                clip.setText(item["value"])
            elif item["kind"]=="Image":
                clip.setImage(item["value"])
            else:
                d=QMimeData()
                d.setUrls([QUrl.fromLocalFile(p) for p in item["value"]])
                clip.setMimeData(d)
        finally:
            self.writing=False
        self.message("Copied. Paste with Ctrl+V.")

    def pin_clip(self):
        item=self.clips.items[self.clip_index()]
        item["pin"]=not item["pin"]
        self.refresh_clips()

    def delete_clip(self):
        self.clips.items.pop(self.clip_index())
        self.refresh_clips()

    def clear_clips(self):
        if self.confirm("Clear this session, including pins?"):
            self.clips.items.clear()
            self.refresh_clips()

    def page_files(self,l):
        from studio_hub import label,row
        l.addWidget(label("Drop files here or import the island shelf. Exports create new copies in a unique folder. Removing references never deletes original files."))
        self.files=FileList()
        l.addWidget(self.files)
        row(l,self.button("Add files",lambda:self.files.add_paths(QFileDialog.getOpenFileNames(self,"Add files")[0])),
            self.button("From shelf",lambda:self.files.add_paths(ShelfStore(self.profile.with_name("shelf.json")).load())),
            self.button("Remove selected",self.remove_files),None,self.button("Extract text",self.extract))
        self.prefix=QLineEdit("Collection")
        self.format=QComboBox()
        self.format.addItems(["Zip","Rename copies","PNG","JPEG"])
        row(l,label("Output prefix"),self.prefix,self.format,self.button("Export list",self.export,"primary"))
        self.bar=QProgressBar()
        self.bar.hide()
        l.addWidget(self.bar)
        self.ocrtext=QPlainTextEdit()
        self.ocrtext.setPlaceholderText("Choose an image above for local Windows text recognition.")
        self.ocrtext.setMaximumHeight(112)
        l.addWidget(self.ocrtext)
        row(l,self.button("Copy text",lambda:QGuiApplication.clipboard().setText(self.ocrtext.toPlainText())),
            self.button("Open output",self.open_output),None)

    def remove_files(self):
        for item in self.files.selectedItems():
            self.files.takeItem(self.files.row(item))

    def work(self,fn,ocr_job=False):
        if self.jobs:
            raise ValueError("Another export is still running.")
        self.last_progress=-1
        job=Batch(fn)
        self.jobs.add(job)
        self.bar.setValue(0)
        self.bar.show()
        job.progress.connect(self.progress)
        job.result.connect(self.ocr_done if ocr_job else self.export_done)
        job.finished.connect(self.job_finished)
        job.start()

    def job_finished(self):
        self.bar.hide()
        job=self.sender()
        self.jobs.discard(job)
        job.deleteLater()

    def progress(self,value):
        if self.last_progress==value:
            return
        self.last_progress=value
        self.bar.setValue(value)
        if self.owner:
            m.storage.save_normalized({"time":time.time(),"label":f"Export  ·  {value}%"},
                    m.child(self.profile,"progress.json"))

    def ocr_done(self,text,ok):
        if ok:
            self.ocrtext.setPlainText(text)
        self.message("Text recognition finished." if ok else text,not ok)

    def export_done(self,text,ok):
        if ok:
            self.destination=text
        self.message("Saved to "+text if ok else text,not ok)

    def open_output(self):
        if getattr(self,"destination",None):
            os.startfile(self.destination)
        else:
            self.message("Export a list first.")

    def extract(self):
        if not self.files.currentItem():
            raise ValueError("Select an image in the list.")
        path=self.files.currentItem().text()
        self.work(lambda progress:ocr(path),True)

    def export(self):
        paths=[self.files.item(i).text() for i in range(self.files.count())]
        if not paths:
            raise ValueError("Add files first.")
        dest=QFileDialog.getExistingDirectory(self,"Choose destination")
        if dest:
            mode=self.format.currentText()
            prefix=self.prefix.text()
            self.work(lambda progress:m.export_files(paths,dest,mode,prefix,progress))

    def page_workspaces(self,l):
        from studio_hub import label,row
        l.addWidget(label("Save dock, widgets, appearance and optionally selected app windows. Window titles are not stored. Layouts use the monitor work area."))
        self.workspace_name=QLineEdit(placeholderText="Name this workspace")
        self.include=QCheckBox("Include selected windows from Windows")
        row(l,self.workspace_name,self.button("Save layout",self.save_workspace,"primary"))
        l.addWidget(self.include)
        self.layouts=QListWidget()
        self.layouts.setMinimumHeight(170)
        l.addWidget(self.layouts)
        self.load_workspaces()
        row(l,self.button("Restore layout",self.restore_layout),self.button("Open missing apps",self.open_missing),
            None,self.button("Remove",self.delete_layout))
        l.addWidget(label("Layout restore repositions matching open windows. Open missing apps requests confirmation per executable. Apply the layout again after they open."))
        row(l,label("Quick layouts","section"),None,self.button("Focus",lambda:self.preset("Focus")),
            self.button("Gaming",lambda:self.preset("Gaming")),self.button("Standard",lambda:self.preset("Standard")))

    def load_workspaces(self):
        self.spaces=m.read(m.child(self.profile,"layouts.json"),{})
        self.layouts.clear()
        for name,data in self.spaces.items():
            entry=QListWidgetItem(name+"     ·     "+str(len(data["windows"]))+" windows")
            entry.setData(Qt.UserRole,name)
            self.layouts.addItem(entry)
        self.layouts.setCurrentRow(0)

    def selected_layout(self):
        if not self.layouts.currentItem():
            raise ValueError("Save or select a workspace first.")
        return self.layouts.currentItem().data(Qt.UserRole)

    def save_workspace(self):
        name=self.workspace_name.text().strip()[:48]
        if not name:
            raise ValueError("Give this layout a name.")
        if name in self.spaces and not self.confirm("Replace "+name+"?"):
            return
        captures=[]
        if self.include.isChecked():
            selected=self.selected_windows()
            screens=win.areas()
            captures=[item for w in selected if (item:=win.capture(w,screens))]
            if not captures:
                raise ValueError("Choose a visible, non-minimized window.")
        self.spaces[name]={"settings":m.select_values(settings.load(self.profile),"Workspace"),"windows":captures}
        m.storage.save_normalized(self.spaces,m.child(self.profile,"layouts.json"))
        self.load_workspaces()
        self.message("Saved "+name+".")

    def delete_layout(self):
        name=self.selected_layout()
        if self.confirm("Delete the saved layout "+name+"?"):
            self.spaces.pop(name)
            m.storage.save_normalized(self.spaces,m.child(self.profile,"layouts.json"))
            self.load_workspaces()

    def restore_layout(self):
        data=self.spaces[self.selected_layout()]
        if self.confirm("Restore layout settings and reposition matching open windows?"):
            self.save(m.select_values(data["settings"],"Workspace"))
            self.sync_controls()
            done,missing=win.restore(data["windows"]) if data["windows"] else (0,[])
            self.message(f"Layout restored. {done} window requests, {len(missing)} missing.")

    def open_missing(self):
        windows=win.current()
        for path in dict.fromkeys(i["app"] for i in self.spaces[self.selected_layout()]["windows"]):
            if not win.wt.matches(path,windows) and self.confirm("Launch this program?\n"+path):
                win.launch(path)

    def preset(self,key):
        cfg={"Focus":dict(dock_look="Focus",island_look="Focus",widget=False),
             "Gaming":dict(graphics_policy="Economy",dock_autohide=True,suppress_fullscreen=True),
             "Standard":dict(graphics_policy="Adaptive",widget=True,dock_autohide=False,dock_look="Studio")}[key]
        if self.confirm("Apply the "+key+" preset? Save a layout first to keep your current arrangement."):
            self.save(cfg)
            self.sync_controls()

    def page_windows(self,l):
        from studio_hub import label,row
        l.addWidget(label("Refresh lists open application windows. Select one or more for a workspace. Snap, pin and focus apply to the first selection."))
        self.windowlist=WindowList()
        self.windowlist.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.windowlist.setMinimumHeight(176)
        self.open_windows=[]
        self.display_box=QComboBox()
        row(l,self.button("Refresh windows",self.list_windows,"primary"),label("Destination"),self.display_box,None)
        self.windowlist.setDragEnabled(True)
        l.addWidget(self.windowlist)
        l.addWidget(label("Drag a listed window to a zone below, or select it and double-click a zone."))
        self.zones=Zones(lambda i:self.guard(lambda:self.apply_zone(i)))
        l.addWidget(self.zones)
        row(l,self.button("Custom zone",self.custom_zone),self.button("Pin on top",lambda:self.keep(True)),
            self.button("Unpin",lambda:self.keep(False)),self.button("Focus only",self.minimize))
        l.addWidget(label("Mini resizes and pins the window. Some apps impose minimum sizes. Elevated and protected windows may refuse actions."))

    def list_windows(self):
        self.open_windows=win.current()
        self.windowlist.clear()
        for w in self.open_windows:
            self.windowlist.addItem(Path(w.path).stem+"    ·    "+w.title[:100])
        self.screens=win.areas()
        self.display_box.clear()
        self.display_box.addItems(list(self.screens))
        self.message("Select a window to continue.")

    def selected_windows(self):
        selected=[self.open_windows[self.windowlist.row(i)] for i in self.windowlist.selectedItems()]
        if not selected:
            raise ValueError("Refresh and select a window on the Windows page first.")
        return selected

    def snap(self,zone):
        w=self.selected_windows()[0]
        win.move(w,self.screens[self.display_box.currentText()],zone)
        if zone==(.71,.69,.28,.3):
            win.pin(w,True)
        self.message("Window request sent.")

    def apply_zone(self,i):
        values=[(0,0,.5,1),(.5,0,.5,1),(.14,.08,.72,.84),(0,0,1,1),(.71,.69,.28,.3),
                m.read(m.child(self.profile,"zone.json"),[.1,.1,.8,.8])]
        self.snap(values[i])

    def custom_zone(self):
        text,ok=QInputDialog.getText(self,"Custom zone","Left, top, width and height in percent",text="10,10,80,80")
        if ok:
            values=[int(i.strip()) for i in text.split(",")]
            if len(values)!=4 or any(v<0 or v>100 for v in values) or min(values[2:])==0:
                raise ValueError("Enter four percentages.")
            zone=tuple(v/100 for v in values)
            self.snap(zone)
            m.storage.save_normalized(zone,m.child(self.profile,"zone.json"))

    def keep(self,on):
        win.pin(self.selected_windows()[0],on)
        self.message("Pin request sent.")

    def minimize(self):
        w=self.selected_windows()[0]
        if self.confirm("Minimize the other listed windows?"):
            win.minimize_others(w,self.open_windows)
            win.wt.activate(w)

    def page_stacks(self,l):
        from studio_hub import label,row
        self.peek=QCheckBox("Show live window previews when hovering over a dock stack")
        self.peek.setChecked(self.cfg.get("stack_previews",False))
        self.peek.clicked.connect(lambda on:self.guard(lambda:self.save({"stack_previews":on})))
        l.addWidget(self.peek)
        l.addWidget(label("Uses the existing native Windows thumbnails for running stack members. Select a thumbnail to focus the window. Create and edit stacks in Dock & Island settings."))
        self.stacklist=QListWidget()
        self.stacklist.setMinimumHeight(184)
        l.addWidget(self.stacklist)
        row(l,self.button("Refresh stacks",self.refresh_stacks),self.button("List running members",self.running_stack))
        self.members=QListWidget()
        self.members.setMinimumHeight(130)
        l.addWidget(self.members)
        l.addWidget(self.button("Focus selected member",self.focus_member))

    def refresh_stacks(self):
        self.stacks=settings.load(self.profile).get("dock_stacks",[])
        self.stacklist.clear()
        self.members.clear()
        for s in self.stacks:
            self.stacklist.addItem(s["name"]+"    ·    "+str(len(s["members"]))+" apps")
        if not self.stacks:
            self.message("No stacks in this profile yet.")
        self.stacklist.setCurrentRow(0)

    def running_stack(self):
        idx=self.stacklist.currentRow()
        if idx<0:
            raise ValueError("Choose a stack first.")
        self.members.clear()
        members=self.stacks[idx]["members"]
        links=win.wt.resolve_shortcuts(members)
        windows=win.current()
        self.running=[w for p in members for w in win.wt.matches(links.get(p,p),windows)]
        for w in self.running:
            self.members.addItem(w.title)
        self.message(f"{len(self.running)} matching windows.")

    def focus_member(self):
        i=self.members.currentRow()
        if i>=0 and not win.wt.activate(self.running[i]):
            self.message("Windows declined the focus request.",True)
