"""GlassDesk Studio. Standalone preview never instantiates Desktop or touches startup."""
import argparse
import ctypes as C
from pathlib import Path
import sys
import time

from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QFont, QIcon, QColor
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFrame, QPushButton,
    QLabel, QStackedWidget, QScrollArea, QLineEdit, QListWidget, QComboBox, QSlider, QFileDialog,
    QMessageBox, QCheckBox, QFontComboBox, QAbstractItemView)
import v09_settings as settings
from v08_settings import GLASS_MODES
import studio_model as m
from studio_preview import Preview
from studio_tools import Tools

STYLE="""
QWidget {background:#11141b;color:#ecf1fa;font:14px 'Segoe UI';}
QLabel,QCheckBox {background:transparent;}
QFrame#rail,QFrame#rail QLabel {background:#191d26;}
QLabel#brand {font:600 21px 'Segoe UI';}
QLabel#title {font:600 28px 'Segoe UI';}
QLabel#section {font:600 16px 'Segoe UI';}
QLabel#small {color:#abb7ca;font-size:13px;}
QLabel#mint {color:#8ab4f8;font:600 13px 'Segoe UI';}
QPushButton {border:none;border-radius:11px;background:#2b3342;color:#f3f5ff;padding:8px 14px;font-weight:500;min-height:19px;}
QPushButton:hover {background:#38445a;}
QPushButton:pressed {background:#46516a;}
QPushButton#primary {background:#8ab4f8;color:#0d1726;font-weight:600;}
QPushButton#primary:hover {background:#b3cffb;}
QPushButton#nav {background:transparent;color:#bdc7d9;text-align:left;padding:10px 12px;font:500 15px 'Segoe UI';}
QPushButton#nav:checked {background:#26354d;color:#a9c7fa;}
QPushButton#nav:hover {background:#232b39;}
QPushButton:disabled {color:#778195;background:#212530;}
QListWidget,QLineEdit,QComboBox,QSpinBox,QPlainTextEdit {padding:8px 10px;background:#1c222e;border:1px solid #353f50;border-radius:11px;selection-background-color:#2f4a73;}
QLineEdit:focus,QComboBox:focus,QListWidget:focus {border:1px solid #8ab4f8;}
QListWidget::item {padding:8px 4px;border-radius:4px;}
QListWidget::item:selected {background:#2a3c58;color:#dbe8ff;}
QComboBox QAbstractItemView {background:#212733;selection-background-color:#33496b;}
QSlider::groove:horizontal {height:4px;background:#424c62;border-radius:2px;}
QSlider::sub-page:horizontal {background:#8ab4f8;border-radius:2px;}
QSlider::handle:horizontal {background:#cfe0ff;width:15px;margin:-6px 0;border-radius:7px;}
QSlider {min-width:120px;min-height:26px;}
QScrollArea {border:none;}
QScrollBar:vertical {width:7px;background:transparent;}
QScrollBar::handle:vertical {background:#3c4859;border-radius:3px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QCheckBox {spacing:9px;min-height:24px;}
QCheckBox::indicator {width:16px;height:16px;border:1px solid #68778a;border-radius:5px;}
QCheckBox::indicator:checked {background:#8ab4f8;border:4px solid #31486b;width:10px;height:10px;}
"""

def label(text,style="small"):
    w=QLabel(text,objectName=style)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(True)
    return w


def picker(options,current=None):
    box=QComboBox()
    box.addItems(options)
    if current in options:
        box.setCurrentText(current)
    return box


def row(layout,*widgets):
    line=QHBoxLayout()
    line.setSpacing(10)
    for item in widgets:
        if item is None:
            line.addStretch()
        else:
            line.addWidget(item)
    layout.addLayout(line)
    return line


class Studio(QWidget,Tools):
    def __init__(self,profile,owner=0,page="Overview"):
        super().__init__()
        self.profile=Path(profile)
        self.owner=owner
        self.cfg=settings.load(self.profile)
        self.preferences={}
        self.clips=m.Clips()
        self.last_request=time.time()
        self.last_minute=-1
        self.jobs=set()
        self.setWindowTitle("GlassDesk Studio"+("   /   Review" if not owner else ""))
        self.setStyleSheet(STYLE)
        main=QHBoxLayout(self)
        main.setContentsMargins(0,0,0,0)
        main.setSpacing(0)
        rail=QFrame(objectName="rail")
        rail.setFixedWidth(195)
        nav=QVBoxLayout(rail)
        nav.setContentsMargins(16,23,16,19)
        nav.setSpacing(5)
        nav.addWidget(label("GlassDesk","brand"))
        nav.addWidget(label("STUDIO     /     "+("DESKTOP" if owner else "REVIEW"),"mint"))
        nav.addSpacing(22)
        main.addWidget(rail)
        self.nav={}
        self.stack=QStackedWidget()
        self.pages={}
        right=QVBoxLayout()
        right.setContentsMargins(26,19,26,17)
        right.setSpacing(12)
        main.addLayout(right,1)
        self.search=QLineEdit(placeholderText="Find a tool, calculate or start a timer")
        self.search.returnPressed.connect(lambda:self.guard(self.run_command))
        self.search.textChanged.connect(self.hint)
        self.title=label("Overview","title")
        self.title.setMinimumWidth(205)
        self.search.setMinimumWidth(290)
        row(right,self.title,None,self.search)
        right.addWidget(self.stack,1)
        self.status=label("","mint")
        self.status.setMinimumHeight(25)
        right.addWidget(self.status)
        self.preview=Preview(self.cfg)
        self.sample=Preview(self.cfg)
        for name in m.PAGES:
            b=self.button(name,lambda name=name:self.goto(name),"nav")
            b.setCheckable(True)
            self.nav[name]=b
            nav.addWidget(b)
            area=QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            content=QWidget()
            page_layout=QVBoxLayout(content)
            page_layout.setContentsMargins(0,4,9,4)
            page_layout.setSpacing(13)
            self.pages[name]=page_layout
            area.setWidget(content)
            self.stack.addWidget(area)
        nav.addStretch()
        nav.addWidget(label("Local profile" if owner else "Isolated profile"))
        nav.addWidget(label("Windows  ·  x64","mint"))
        for name in m.PAGES:
            getattr(self,"page_"+name.lower())(self.pages[name])
            self.pages[name].addStretch()
        self.timer=QTimer(self,interval=1000)
        self.timer.timeout.connect(lambda:self.guard(self.tick))
        self.timer.start()
        self.goto(page)
        self.message("Desktop connected" if owner else "Review profile only. Your installed GlassDesk is unchanged.")
        self.setMinimumSize(860,500)
        avail=self.screen().availableGeometry()
        self.resize(min(1090,avail.width()-28),min(765,avail.height()-80))

    def guard(self,fn):
        try:
            fn()
        except Exception as exc:
            self.message(str(exc) or type(exc).__name__,True)

    def button(self,text,fn,kind=""):
        b=QPushButton(text,objectName=kind)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _=False:self.guard(fn))
        return b

    def message(self,text,error=False):
        self.status.setStyleSheet("color:"+("#ffb19f" if error else "#94e5d6"))
        self.status.setText(str(text)[:220])

    def confirm(self,text):
        return QMessageBox.question(self,"GlassDesk Studio",text,
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes

    def goto(self,name):
        if name not in m.PAGES:
            return
        self.active=name
        self.stack.setCurrentIndex(m.PAGES.index(name))
        self.title.setText(name)
        for key,b in self.nav.items():
            b.setChecked(key==name)
        if name=="History":
            self.refresh_history()
        if name=="Activities":
            self.refresh_activities()
        if name=="Stacks":
            self.refresh_stacks()
        if name=="Clipboard":
            self.refresh_clips()

    def save(self,updates):
        values=settings.load(self.profile)
        values.update(updates)
        settings.save(values,self.profile)
        self.cfg=settings.load(self.profile)
        self.preview.update_cfg(self.cfg)
        if self.owner:
            from settings_qt.windows import SETTINGS_CHANGED
            u=C.windll.user32
            u.PostMessageW(C.c_void_p(self.owner),u.RegisterWindowMessageW(SETTINGS_CHANGED),0,0)
        self.message("Changes saved to "+("GlassDesk." if self.owner else "the isolated review profile."))

    def hint(self,text):
        result=m.command(text)
        self.message(result[2] if result else "Try  25*48     ·     timer 20m     ·     clip     ·     glass     ·     focus")

    def run_command(self):
        cmd=m.command(self.search.text())
        if not cmd:
            self.hint("")
            return
        kind,value,text=cmd
        if kind=="open":
            self.goto(value)
            self.message(text)
        elif kind=="answer":
            self.message(text)
        elif kind=="timer":
            m.add_activity(self.profile,"Timer",value)
            self.goto("Activities")
            self.message(text)
        else:
            self.message("Use GlassDesk desktop Search for Windows controls and confirmed power commands.")

    def page_overview(self,l):
        l.addWidget(self.preview)
        row(l,label("Your desktop","section"),None,self.button("Edit glass",lambda:self.goto("Glass"),"primary"))
        l.addWidget(label("Drag the dock above to inspect the material. The preview uses sample icons and a generated background."))
        for title,body,name in (
            ("Workspaces","Save a desktop layout and restore its windows.","Workspaces"),
            ("Live activities","Timers, reminders, stopwatch and battery alerts.","Activities"),
            ("File tools","Group, convert and archive selected files.","Files"),
            ("Configuration history","Compare saved versions and restore individual sections.","History")):
            a=self.button(title,lambda name=name:self.goto(name))
            a.setFixedWidth(198)
            row(l,a,label(body))
        l.addWidget(label("Desktop Search also accepts  >studio,  >clip,  >timer 5m,  volume 30  and  brightness 60."))

    def page_glass(self,l):
        l.addWidget(self.sample)
        modes=list(GLASS_MODES)
        for key,title,options in (("dock_glass","Dock",modes),("island_glass","Island pill",modes),("widget_glass","Widgets",modes),
                                  ("graphics_policy","Performance",["Adaptive","Quality","Economy"])):
            self.preferences[key]=picker(options,self.cfg[key])
            self.preferences[key].currentTextChanged.connect(self.paint_sample)
        row(l,label("Dock"),self.preferences["dock_glass"],label("Island"),self.preferences["island_glass"],
            label("Widgets"),self.preferences["widget_glass"],label("GPU"),self.preferences["graphics_policy"])
        l.addWidget(label("Clear is the brightest and sharpest. Liquid adds more frost. Silk reflects the sample colors over your desktop. Economy turns effects off."))
        for key,title,lo,hi in [("lens_bend","Refraction",0,34),("lens_width","Edge width",3,24),
                    ("lens_frost","Frost",0,90),("lens_light","Highlight",0,160),("dock_transparency","Transparency",35,90)]:
            text=label(title)
            text.setFixedWidth(126)
            s=QSlider(Qt.Horizontal)
            s.setAccessibleName(title)
            self.preferences[key]=s
            s.setRange(lo,hi)
            s.setValue(self.cfg[key])
            def display(v,k=key):
                if k=="lens_frost":
                    return f"{v/10:.1f} px"
                return str(v)+(" px" if k in ("lens_bend","lens_width") else "%")
            num=label(display(s.value()),"mint")
            num.setFixedWidth(64)
            s.valueChanged.connect(lambda v,n=num,fmt=display:n.setText(fmt(v)))
            s.valueChanged.connect(self.paint_sample)
            row(l,text,s,num)
        row(l,self.button("Liquid preset",self.reset_glass),self.button("Load theme",self.load_theme),
            self.button("Export theme",self.export_theme),None,self.button("Apply glass",lambda:self.save(self.design()),"primary"))
        self.font=QFontComboBox()
        self.font.setCurrentFont(QFont(self.cfg.get("studio_font") or "Segoe UI"))
        row(l,label("Dock clock"),self.font,self.button("Set font",lambda:self.save({"studio_font":self.font.currentFont().family()})),
            self.button("Default",lambda:self.save({"studio_font":""})))
        self.icon_pick=picker(["browser","files","terminal"]+[v["path"] for v in self.cfg.get("shortcuts",[])])
        self.icon_pick.setMaximumWidth(170)
        row(l,label("Dock icon"),self.icon_pick,self.button("Choose ICO",self.set_icon),self.button("Reset icon",lambda:self.set_icon(True)),self.button("ICO folder",self.icon_pack))
        l.addWidget(label("Font and icon overrides appear on the desktop dock. The sample keeps generic artwork."))

        self.schedule=QCheckBox("Switch automatically at 07:00 and 19:00")
        self.schedule.setChecked(self.cfg.get("studio_schedule",False))
        self.schedule.clicked.connect(lambda state:self.guard(lambda:self.save({"studio_schedule":state})))
        row(l,self.schedule,None,self.button("Save day",lambda:self.slot("day")),
            self.button("Save night",lambda:self.slot("night")))
        l.addWidget(label("Save the current sliders into both slots first. The desktop applies each slot at the next switch or launch."))

    def slot(self,name):
        path=m.child(self.profile,name+".json")
        if path.exists() and not self.confirm("Replace the saved "+name+" material?"):
            return
        m.storage.save_normalized(self.design(),path)
        self.message("Saved "+name+" material.")

    def icon_pack(self):
        folder=QFileDialog.getExistingDirectory(self,"Choose a folder with matching ICO names")
        if not folder:
            return
        root=Path(folder)
        if not root.drive.endswith(":"):
            raise ValueError("Select a local folder.")
        cfg=settings.load(self.profile)
        keys=["browser","files","terminal"]+[item["path"] for item in cfg.get("shortcuts",[])]
        icons={f.stem.casefold():str(f) for f in root.glob("*.ico") if f.is_file()}
        matches={k:icons[Path(k).stem.casefold()] for k in keys if Path(k).stem.casefold() in icons}
        if not matches:
            raise ValueError("Use browser.ico, files.ico, terminal.ico or the pinned app's filename.")
        if self.confirm(f"Apply {len(matches)} matching icons?"):
            self.save({"studio_icons":{**cfg.get("studio_icons",{}),**matches}})

    def set_icon(self,clear=False):
        key=self.icon_pick.currentText()
        data=dict(self.cfg.get("studio_icons",{}))
        if clear:
            data.pop(key,None)
        else:
            path=QFileDialog.getOpenFileName(self,"Choose a local icon","","Icons (*.ico)")[0]
            if not path:
                return
            path=str(Path(path))
            if not Path(path).drive.endswith(":") or QIcon(path).isNull():
                raise ValueError("Select a local ICO file.")
            data[key]=path
        self.save({"studio_icons":data})

    def design(self):
        return {k:v.value() if isinstance(v,QSlider) else v.currentText() for k,v in self.preferences.items()}

    def paint_sample(self,*args):
        self.sample.update_cfg({**self.cfg,**self.design()})

    def reset_glass(self):
        self.fill_design(dict(dock_glass="Clear",island_glass="Clear",widget_glass="Clear",graphics_policy="Adaptive",lens_frost=32,
                         lens_bend=16,lens_width=13,lens_light=84,dock_transparency=61))

    def fill_design(self,cfg):
        for key,w in self.preferences.items():
            if isinstance(w,QSlider):
                w.setValue(cfg[key])
            else:
                w.setCurrentText(cfg[key])
        self.paint_sample()

    def export_theme(self):
        path=QFileDialog.getSaveFileName(self,"Export material","Glass theme.json","Theme (*.json)")[0]
        if path and self.safe_export(path):
            m.storage.save_normalized(self.design(),Path(path))
            self.message("Material exported without pins or personal paths.")

    def safe_export(self,path):
        if Path(path).resolve()==self.profile.resolve():
            raise ValueError("Choose a separate file.")
        return True

    def load_theme(self):
        path=QFileDialog.getOpenFileName(self,"Load material","","Theme (*.json)")[0]
        if path:
            data=m.read(Path(path),{})
            data.setdefault("lens_frost",32)
            if not set(self.preferences).issubset(data):
                raise ValueError("Choose an exported Studio material.")
            self.fill_design(settings.normalize({k:data[k] for k in self.preferences}))
            self.message("Preview updated. Apply glass to save.")

    def page_history(self,l):
        self.auto=QCheckBox("Keep up to 20 previous profiles on this PC")
        self.auto.setChecked(self.cfg.get("studio_history",False))
        self.auto.clicked.connect(lambda checked:self.guard(lambda:self.save({"studio_history":checked})))
        l.addWidget(self.auto)
        l.addWidget(label("Snapshots include local pins and settings. Clipboard content and original shelf files are never included. Turning this off leaves existing snapshots in place."))
        self.revisions=QListWidget()
        self.revisions.setMinimumHeight(208)
        self.revisions.currentRowChanged.connect(self.compare)
        l.addWidget(self.revisions)
        self.diff=label("")
        l.addWidget(self.diff)
        self.scope=picker(["Appearance","Dock and pins","Widgets","Workspace","All settings"])
        row(l,self.button("Snapshot",self.manual),self.button("Refresh",self.refresh_history),None,
            self.scope,self.button("Restore",self.restore_version,"primary"))

    def refresh_history(self):
        self.files_history=m.history(self.profile)
        self.revisions.clear()
        for path in self.files_history:
            t=path.stem
            self.revisions.addItem(f"{t[:4]}-{t[4:6]}-{t[6:8]}     {t[9:11]}:{t[11:13]}:{t[13:15]}    ·    {t[-6:]}")
        self.revisions.setCurrentRow(0)
        self.compare()

    def manual(self):
        cfg=settings.load(self.profile)
        m.snapshot(self.profile,cfg,manual=True)
        self.refresh_history()
        self.message("Local snapshot created.")

    def revision(self):
        i=self.revisions.currentRow()
        if i<0:
            raise ValueError("Select a snapshot.")
        data=m.read(self.files_history[i],{})
        if data.get("version")!=9:
            raise ValueError("Unreadable snapshot.")
        return settings.normalize(data)

    def compare(self,*args):
        if self.revisions.currentRow()<0:
            self.diff.setText("No saved versions yet. Create a snapshot to start.")
            return
        try:
            cfg=settings.load(self.profile)
            changed=[key for key,val in self.revision().items() if cfg.get(key)!=val]
            self.diff.setText("Changed fields   "+", ".join(changed[:16]) if changed else "Matches current profile.")
        except ValueError as exc:
            self.diff.setText(str(exc))

    def restore_version(self):
        cfg=self.revision()
        scope=self.scope.currentText()
        data=cfg if scope=="All settings" else m.select_values(cfg,scope)
        if self.confirm("Restore "+scope+"? A full restore can change the taskbar mode, shortcuts and overlay visibility."):
            self.save(data)
            self.sync_controls()
            self.refresh_history()

    def sync_controls(self):
        self.fill_design(self.cfg)
        self.auto.setChecked(self.cfg.get("studio_history",False))
        self.schedule.setChecked(self.cfg.get("studio_schedule",False))
        self.peek.setChecked(self.cfg.get("stack_previews",False))
        self.power.setChecked(self.cfg.get("power_notices",False))

    def tick(self):
        if self.owner:
            if not C.windll.user32.IsWindow(C.c_void_p(self.owner)):
                self.close()
                return
            nav=m.read(m.child(self.profile,"navigate.json"),{})
            if nav.get("stamp",0)>self.last_request:
                self.last_request=nav["stamp"]
                self.goto(nav.get("page"))
                self.showNormal()
                self.raise_()
        self.file_progress()
        if self.signals.isChecked() and int(time.time())//5!=getattr(self,"signal_slot",-1):
            self.signal_slot=int(time.time())//5
            self.check_sensors()
        if self.active=="Activities":
            self.refresh_activities()
        if self.clips.items:
            count=len(self.clips.items)
            self.clips.expire()
            if count!=len(self.clips.items):
                self.refresh_clips()

    def closeEvent(self,event):
        if self.jobs:
            self.message("Wait for the file operation to finish.",True)
            event.ignore()
            return
        self.timer.stop()
        self.stop_capture()
        self.preview.close_gpu()
        self.sample.close_gpu()
        super().closeEvent(event)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--settings",type=Path)
    parser.add_argument("--owner",type=int,default=0)
    parser.add_argument("--page",choices=m.PAGES,default="Overview")
    args=parser.parse_args()
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("assets")/"glassdesk.ico")))
    if args.owner and args.settings:
        profile=args.settings
    else:
        profile=Path(__file__).resolve().parents[1]/"ReviewProfile"/"preview.json"
        if not profile.exists():
            settings.save(dict(dock_look="Studio",island_look="Focus",dock_glass="Clear",
                island_glass="Clear",dock_icon=39,dock_spacing=8,dock_thickness=59,
                dock_transparency=61,studio_history=True),profile)
    w=Studio(profile,args.owner,args.page)
    w.show()
    sys.exit(app.exec())


if __name__=="__main__":
    main()
