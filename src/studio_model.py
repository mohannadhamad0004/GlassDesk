"""Local state and operations shared by the desktop and its Studio window."""
import ast
from datetime import datetime
import json
import math
import operator
import os
from pathlib import Path
import re
import shutil
import time
import uuid
import zipfile

import v08_settings as storage

APPEARANCE = ("appearance","material","theme","tint","radius","animation_speed","opacity",
              "dock_glass","island_glass","widget_glass","lens_frost","lens_bend","lens_width","lens_light","graphics_policy",
              "dock_look","island_look","dock_transparency","match_wallpaper","intensity","role_tint",
              "match_wallpaper_overrides","studio_font")
DOCK = ("dock","dock_position","dock_align","dock_spacing","dock_icon","dock_thickness",
        "dock_autohide","dock_apps","dock_count","dock_previews","running_mark","builtins","shortcuts","dock_stacks","stack_layout",
        "dock_browser","dock_files","dock_terminal","dock_clock","dock_search","dock_power","studio_icons")
WIDGETS = ("widget","widget_layout","widget_snap","clock_face","clock_format","clock_seconds")
GROUPS = {"Appearance":APPEARANCE,"Dock and pins":DOCK,"Widgets":WIDGETS,
          "Workspace":APPEARANCE+DOCK+WIDGETS+("notch","island_edge","island_align","island_size","island_trigger")}
PAGES = ("Overview","Glass","Workspaces","Activities","Clipboard","Files","Windows","Stacks","History")
SHORTCUTS = {name.lower():name for name in PAGES}
SHORTCUTS.update(studio="Overview",clip="Clipboard",shelf="Files",focus="Workspaces",
                 timer="Activities",stopwatch="Activities",restore="History",theme="Glass")


def read(path, default):
    try:
        if path.stat().st_size > 8*1024*1024:
            return default
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if type(data) == type(default) else default
    except (OSError, ValueError):
        return default


def child(profile, suffix):
    return Path(profile).with_suffix(".studio") / suffix


def history(profile):
    return sorted(child(profile,"history").glob("*.json"),reverse=True)


def snapshot(profile, before, manual=False):
    if before.get("version") != 9 or (not manual and before.get("studio_history") is False):
        return
    file = child(profile,"history") / (datetime.now().strftime("%Y%m%d-%H%M%S-%f")+"-"+uuid.uuid4().hex[:6]+".json")
    storage.save_normalized(before,file)
    for old in history(profile)[20:]:
        if re.fullmatch(r"\d{8}-\d{6}-\d{6}-[a-f0-9]{6}\.json",old.name):
            old.unlink(missing_ok=True)


def select_values(cfg,group):
    return {k:cfg[k] for k in GROUPS[group] if k in cfg}


def schedule_values(profile,hour):
    path=child(profile,"day.json" if 7<=hour<19 else "night.json")
    data=read(path,{})
    return {key:data[key] for key in ("dock_glass","island_glass","widget_glass","graphics_policy","lens_frost","lens_bend",
                "lens_width","lens_light","dock_transparency") if key in data}


def calculate(text):
    if not re.fullmatch(r"[0-9.()+*/% \-]{1,80}",text):
        return None
    ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,
         ast.Div:operator.truediv,ast.Mod:operator.mod,ast.FloorDiv:operator.floordiv}
    def value(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            result=n.value
        elif isinstance(n,ast.BinOp) and type(n.op) in ops:
            result=ops[type(n.op)](value(n.left),value(n.right))
        elif isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            result=value(n.operand)*(-1 if isinstance(n.op,ast.USub) else 1)
        else:
            raise ValueError
        if abs(result)>1e18 or not math.isfinite(result):
            raise ValueError
        return result
    try:
        expr=ast.parse(text,mode="eval").body
        if isinstance(expr,ast.BinOp):
            return format(value(expr),".14g")
    except (ArithmeticError,SyntaxError,ValueError,RecursionError):
        pass


def command(text):
    q=text.strip().lower().removeprefix(">").strip()
    if q in SHORTCUTS:
        return "open",SHORTCUTS[q],"Open "+SHORTCUTS[q]
    if q in ("wifi","bluetooth"):
        return "settings",q,"Windows "+("Wi-Fi" if q=="wifi" else "Bluetooth")
    if (v:=calculate(q)) is not None:
        return "answer",v,"= "+v
    m=re.fullmatch(r"(volume|brightness) +(\d{1,3})%?",q)
    if m and int(m[2])<=100:
        return m[1],int(m[2]),f"Set {m[1]} to {m[2]}%"
    m=re.fullmatch(r"(timer|shutdown) +(\d{1,5}) *([smh])",q)
    if m:
        seconds=int(m[2])*dict(s=1,m=60,h=3600)[m[3]]
        if 0<seconds<=86400:
            return m[1],seconds,("Start timer" if m[1]=="timer" else "Confirm shutdown")+" · "+m[2]+m[3]
    if q=="cancel shutdown":
        return "cancel",0,"Confirm cancellation of pending shutdown"
    return None


def duration(seconds):
    seconds=max(0,int(seconds))
    h,s=divmod(seconds,3600)
    return (f"{h}:" if h else "")+f"{s//60:02}:{s%60:02}"


def activity_text(rows,now):
    active=[]
    for item in rows:
        if not isinstance(item,dict):
            continue
        start=item.get("start")
        due=item.get("due")
        title=str(item.get("name","Timer"))[:64]
        if type(start) not in (int,float) or not math.isfinite(start):
            continue
        if due is None:
            active.append(title+"  "+duration(now-start))
        elif type(due) in (int,float) and math.isfinite(due):
            if due>now:
                active.append(title+"  "+duration(math.ceil(due-now)))
            elif now-due<60:
                active.insert(0,title+"  ·  Done")
    return active


def add_activity(profile,name,seconds=None):
    path=child(profile,"activities.json")
    now=time.time()
    rows=[i for i in read(path,[]) if activity_text([i],now)]
    if len(rows)>=12:
        raise ValueError("Remove an activity before adding another.")
    rows.append(dict(name=name.strip()[:64] or "Timer",start=now,
                     due=now+seconds if seconds is not None else None))
    storage.save_normalized(rows,path)


class Clips:
    def __init__(self):
        self.items=[]
        self.expiry=900

    def expire(self):
        cutoff=time.monotonic()-self.expiry
        self.items[:]=[i for i in self.items if i["pin"] or i["time"]>=cutoff]

    def add(self,kind,value,label):
        self.expire()
        if kind=="Text" and (len(value)>65536 or not value.strip()):
            return
        if len(self.items)>=24:
            idx=next((i for i in reversed(range(len(self.items))) if not self.items[i]["pin"]),None)
            if idx is None:
                return
            self.items.pop(idx)
        self.items.insert(0,dict(kind=kind,value=value,label=label[:150],time=time.monotonic(),pin=False))


def export_files(paths, destination, mode, prefix, progress=lambda pct:None):
    """Always create a new output. Even batch rename leaves originals intact."""
    paths=[Path(p) for p in paths]
    if not paths or any(not p.is_file() for p in paths):
        raise ValueError("Choose existing files only.")
    if not re.fullmatch(r"[\w -]{1,48}",prefix) or not prefix.strip():
        raise ValueError("Use a short prefix with letters, numbers, spaces or hyphens.")
    if mode not in ("Zip","Rename copies","PNG","JPEG"):
        raise ValueError("Unsupported output format")
    target=Path(destination)/(prefix+"-"+uuid.uuid4().hex[:8])
    target.mkdir()
    if mode=="Zip":
        used=set()
        with zipfile.ZipFile(target/"Collection.zip","x",compression=zipfile.ZIP_DEFLATED) as archive:
            for i,p in enumerate(paths,1):
                name=p.name
                while name.casefold() in used:
                    name="_"+name
                used.add(name.casefold())
                archive.write(p,name)
                progress(i*100//len(paths))
    else:
        for i,p in enumerate(paths,1):
            stem=f"{prefix}-{i:03}"
            if mode=="Rename copies":
                shutil.copy2(p,target/(stem+p.suffix))
            else:
                from PySide6.QtGui import QImageReader
                reader=QImageReader(str(p))
                reader.setAutoTransform(True)
                img=reader.read()
                if img.isNull() or not img.save(str(target/(stem+"."+mode.lower())),quality=95):
                    raise ValueError("Could not convert an image. Originals were preserved.")
            progress(i*100//len(paths))
    return target
