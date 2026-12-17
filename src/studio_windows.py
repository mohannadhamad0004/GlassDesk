"""Window actions operate only on the selected, still-owned top-level window."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import window_tracker as wt

u=C.WinDLL("user32",use_last_error=True)

def api(name,args,ret=W.BOOL):
    return wt.bind(u,name,args,ret)

def verify(window):
    if not wt.same_owner(window):
        raise ValueError("The window changed. Refresh and select it again.")


class Monitor(C.Structure):
    _fields_=[("size",W.DWORD),("screen",W.RECT),("work",W.RECT),("flags",W.DWORD),("name",W.WCHAR*32)]


def areas():
    screens={}
    proc=C.WINFUNCTYPE(W.BOOL,W.HANDLE,W.HDC,C.POINTER(W.RECT),W.LPARAM)
    @proc
    def add(handle,dc,rect,data):
        info=Monitor(C.sizeof(Monitor))
        if api("GetMonitorInfoW",[W.HANDLE,C.POINTER(Monitor)])(handle,C.byref(info)):
            r=info.work
            screens[info.name]=(r.left,r.top,r.right-r.left,r.bottom-r.top)
        return True
    api("EnumDisplayMonitors",[W.HDC,C.c_void_p,proc,W.LPARAM])(None,None,add,0)
    if not screens:
        raise OSError("No monitor work area available.")
    return screens


def current():
    return [w for w in wt.enumerate_windows(app_ids=True) if not w.title.startswith("GlassDesk")]


def capture(w,screens):
    verify(w)
    r=W.RECT()
    if api("IsIconic",[W.HWND])(w.hwnd) or not api("GetWindowRect",[W.HWND,C.POINTER(W.RECT)])(w.hwnd,C.byref(r)):
        return None
    def area(box):
        x,y,a,b=box
        return max(0,min(x+a,r.right)-max(x,r.left))*max(0,min(y+b,r.bottom)-max(y,r.top))
    key=max(screens,key=lambda name:area(screens[name]))
    x,y,a,b=screens[key]
    return dict(app=w.path,display=key,zone=[(r.left-x)/a,(r.top-y)/b,(r.right-r.left)/a,(r.bottom-r.top)/b],
                maximized=bool(api("IsZoomed",[W.HWND])(w.hwnd)))


def rect(box,zone):
    x,y,a,b=box
    l,t,f,g=zone
    w,h=min(a,max(160,round(a*f))),min(b,max(100,round(b*g)))
    return x+max(0,min(a-w,round(a*l))),y+max(0,min(b-h,round(b*t))),w,h


def move(w,box,zone,maximized=False):
    verify(w)
    x,y,a,b=rect(box,zone)
    if api("IsZoomed",[W.HWND])(w.hwnd) or api("IsIconic",[W.HWND])(w.hwnd):
        api("ShowWindowAsync",[W.HWND,C.c_int])(w.hwnd,9)
    position(w,0,x,y,a,b,0x4014)
    if maximized:
        api("ShowWindowAsync",[W.HWND,C.c_int])(w.hwnd,3)


def position(w,z,x,y,width,height,flags):
    verify(w)
    if not api("SetWindowPos",[W.HWND,W.HWND,*([C.c_int]*4),W.UINT])(w.hwnd,z,x,y,width,height,flags):
        raise C.WinError(C.get_last_error())


def pin(w,on):
    position(w,-1 if on else -2,0,0,0,0,0x4013)


def minimize_others(w,windows):
    verify(w)
    for other in windows:
        if other.hwnd!=w.hwnd and wt.same_owner(other):
            api("ShowWindowAsync",[W.HWND,C.c_int])(other.hwnd,6)


def restore(rows):
    windows=current()
    screens=areas()
    missing=[]
    done=0
    for row in rows:
        matches=wt.matches(row["app"],windows)
        if not matches:
            missing.append(row["app"])
            continue
        window=matches[0]
        windows.remove(window)
        move(window,screens.get(row["display"],next(iter(screens.values()))),row["zone"],row.get("maximized"))
        done+=1
    return done,missing


def launch(path):
    p=Path(path)
    if not p.is_absolute() or p.drive.startswith("\\\\") or p.suffix.lower()!=".exe" or not p.is_file():
        raise ValueError("Choose an installed local application.")
    if p.name.casefold() in ("glassdesk.exe","python.exe","pythonw.exe"):
        raise ValueError("This launcher is excluded from workspace launches.")
    os.startfile(str(p))
