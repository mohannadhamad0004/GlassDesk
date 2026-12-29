"""User-initiated commands and lightweight island activity reconciliation."""
import os
from pathlib import Path
import subprocess
import sys
import time
import tkinter.messagebox as dialogs
import studio_model as model


def open_studio(desktop, page="Overview"):
    proc=getattr(desktop,"studio_process",None)
    if proc and proc.poll() is None:
        from settings_qt.windows import focus_settings_window
        model.storage.save_normalized({"page":page,"stamp":time.time()}, model.child(desktop.path,"navigate.json"))
        focus_settings_window(proc.pid)
        return
    desktop.studio_process=subprocess.Popen([sys.executable,"-B","-m","studio_hub",
            "--settings",str(desktop.path.resolve()),"--page",page,"--owner",str(desktop.recovery.hwnd)],
            cwd=Path(__file__).resolve().parent,creationflags=subprocess.CREATE_NO_WINDOW)


def execute(d,text):
    action=model.command(text)
    if not action:
        return
    kind,value,label=action
    try:
        if kind=="open":
            open_studio(d,value)
        elif kind=="timer":
            model.add_activity(d.path,"Timer",value)
            d.status=label
        elif kind=="settings":
            os.startfile("ms-settings:"+("network-wifi" if value=="wifi" else "bluetooth"))
        elif kind=="answer":
            d.root.clipboard_clear()
            d.root.clipboard_append(value)
            d.status="Copied "+value
        elif kind in ("brightness","volume"):
            import system_levels
            if dialogs.askyesno("GlassDesk",label+"?",parent=d.root):
                if kind=="volume":
                    system_levels.set_volume(value/100)
                elif not system_levels.set_brightness(value/100):
                    d.status="Brightness control unavailable"
        elif kind in ("shutdown","cancel"):
            question=(f"Shut down Windows in {value} seconds? Unsaved work may be lost."
                      if kind=="shutdown" else "Cancel the pending Windows shutdown?")
            if dialogs.askyesno("GlassDesk",question,parent=d.root,default="no"):
                args=["/s","/t",str(value)] if kind=="shutdown" else ["/a"]
                exe=Path(os.environ["SystemRoot"])/"System32"/"shutdown.exe"
                result=subprocess.run([str(exe),*args],creationflags=subprocess.CREATE_NO_WINDOW)
                d.status=("Shutdown scheduled" if kind=="shutdown" else "Shutdown canceled") if not result.returncode else "Windows declined the request"
    except (OSError,ValueError,RuntimeError) as exc:
        d.status=str(exc)


def tick(d):
    if not getattr(d,"search_panel",None) or not hasattr(d,"path"):
        return
    now=time.time()
    if d.cfg.get("studio_schedule"):
        hour=time.localtime(now).tm_hour
        phase=7<=hour<19
        if getattr(d,"studio_phase",None)!=phase:
            d.studio_phase=phase
            data=model.schedule_values(d.path,hour)
            if data:
                cfg=d.edition.load(d.path)
                cfg.update(data)
                if cfg!=d.cfg:
                    d.apply_settings(d.edition.normalize(cfg),save=True,apply_taskbar=False)
    else:
        d.studio_phase=None
    path=model.child(d.path,"activities.json")
    try:
        stamp=path.stat().st_mtime_ns
    except OSError:
        stamp=None
    if getattr(d,"activity_stamp",None)!=stamp:
        d.activity_stamp=stamp
        d.activity_rows=model.read(path,[]) if stamp else []
    active=model.activity_text(getattr(d,"activity_rows",[]),now)
    timer=getattr(getattr(d,"widgets",None),"focus_timer",None)
    if timer is not None and timer.running:
        active.append("Focus  "+timer.text())
    child=getattr(d,"studio_process",None)
    if child and child.poll() is None:
        sensor=model.read(model.child(d.path,"sensors.json"),{})
        if sensor.get("label") and type(sensor.get("time")) in (int,float) and now-sensor["time"]<10:
            active.append(str(sensor["label"])[:58])
        progress=model.read(model.child(d.path,"progress.json"),{})
        if type(progress.get("time")) in (int,float) and now-progress["time"]<10:
            active.insert(0,str(progress.get("label",""))[:60])
    if d.cfg.get("power_notices"):
        from liquid_layer import power
        ac,battery=power()
        state=(ac,battery<=20)
        if getattr(d,"previous_power",state)!=state and battery<=100:
            d.status=("Charging" if ac==1 else "On battery")+f" · {battery}%"
        d.previous_power=state
    label=active[int(now//5)%len(active)] if active else ""
    if label!=getattr(d,"activity_label",""):
        d.activity_label=label
        if "· Done" in label and label!=getattr(d,"last_activity_completion",""):
            d.status=label
            d.last_activity_completion=label
        elif not active:
            d.last_activity_completion=""
        if d.island.visible or d.island.prepared:
            d.island.redraw()
