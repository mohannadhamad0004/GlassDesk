"""Read-only Win32 window tracking; exact executable matching, no injection."""
import ctypes as C
import os
import ntpath
import json
import subprocess
import platform
from dataclasses import dataclass

WINDOWS = platform.system() == 'Windows'

@dataclass(frozen=True)
class Window:
    hwnd: int
    pid: int
    path: str
    title: str
    app_id: str = ''


def key(path):
    return ntpath.normcase(ntpath.normpath(path)).casefold() if path else ''


def matches(path, windows):
    target = key(path)
    return [w for w in windows if target and key(w.path) == target]


def matches_app_id(app_id, windows):
    target = app_id.casefold()
    return [window for window in windows if window.app_id.casefold() == target]


def resolve_shortcuts(paths):
    """Resolve .lnk targets without executing them; input passed via stdin."""
    result = {p: p for p in paths if p.lower().endswith('.exe')}
    links = [p for p in paths if p.lower().endswith('.lnk')]
    if not WINDOWS or not links:
        return result
    script = r"""$ErrorActionPreference='SilentlyContinue'; [Console]::InputEncoding=[Text.Encoding]::UTF8; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $paths=ConvertFrom-Json ([Console]::In.ReadToEnd()); $s=New-Object -ComObject WScript.Shell; $out=@{}; foreach($p in $paths){try { $t=$s.CreateShortcut($p).TargetPath; if($t -and $t.EndsWith('.exe',[StringComparison]::OrdinalIgnoreCase)){$out[$p]=$t} }catch{}}; ConvertTo-Json -Compress -InputObject $out"""
    try:
        proc = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script], input=json.dumps(links,ensure_ascii=False).encode('utf-8'), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
        data = json.loads(proc.stdout.decode('utf-8-sig'))
        if isinstance(data, dict): result.update({p:t for p,t in data.items() if p in links and isinstance(t,str)})
    except (OSError, ValueError, subprocess.SubprocessError): pass
    return result


def bind(lib, name, args, ret):
    fn=getattr(lib,name); fn.argtypes=args; fn.restype=ret; return fn


def enumerate_windows(app_ids=False):
    if not WINDOWS: return []
    from ctypes import wintypes as W
    u=C.windll.user32; k=C.windll.kernel32; d=C.windll.dwmapi
    pid_of=bind(u,'GetWindowThreadProcessId',[W.HWND,C.POINTER(W.DWORD)],W.DWORD)
    visible=bind(u,'IsWindowVisible',[W.HWND],W.BOOL)
    owner=bind(u,'GetWindow',[W.HWND,W.UINT],W.HWND)
    get_long=bind(u,'GetWindowLongW',[W.HWND,C.c_int],C.c_long)
    length=bind(u,'GetWindowTextLengthW',[W.HWND],C.c_int)
    title=bind(u,'GetWindowTextW',[W.HWND,W.LPWSTR,C.c_int],C.c_int)
    cloak=bind(d,'DwmGetWindowAttribute',[W.HWND,W.DWORD,C.c_void_p,W.DWORD],C.c_long)
    open_process=bind(k,'OpenProcess',[W.DWORD,W.BOOL,W.DWORD],W.HANDLE)
    query=bind(k,'QueryFullProcessImageNameW',[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)],W.BOOL)
    close=bind(k,'CloseHandle',[W.HANDLE],W.BOOL)
    cache={}; result=[]
    package = bind(k,'GetApplicationUserModelId',[W.HANDLE,C.POINTER(W.UINT),W.LPWSTR],C.c_long) if app_ids else None
    @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def visit(hwnd,_):
        try:
            if not visible(hwnd): return True
            ex=get_long(hwnd,-20)
            if ex & 0x80 or (owner(hwnd,4) and not ex & 0x40000): return True
            hidden=W.DWORD()
            if cloak(hwnd,14,C.byref(hidden),C.sizeof(hidden))==0 and hidden.value: return True
            n=length(hwnd)
            if not n: return True
            buf=C.create_unicode_buffer(min(n+1,1024)); title(hwnd,buf,len(buf))
            if not buf.value.strip(): return True
            pid=W.DWORD(); pid_of(hwnd,C.byref(pid))
            if not pid.value or pid.value==os.getpid(): return True
            if pid.value not in cache:
                p=open_process(0x1000,False,pid.value); path=app_id=''
                if p:
                    try:
                        name=C.create_unicode_buffer(32768); size=W.DWORD(len(name))
                        if query(p,0,name,C.byref(size)): path=name.value
                        if package:
                            app_name=C.create_unicode_buffer(512); n=W.UINT(len(app_name))
                            if package(p,C.byref(n),app_name)==0: app_id=app_name.value
                    finally: close(p)
                cache[pid.value]=(path,app_id)
            path, app_id=cache[pid.value]
            if path: result.append(Window(int(hwnd),pid.value,path,buf.value,app_id))
        except (OSError,ValueError): pass
        return True
    enum=bind(u,'EnumWindows',[type(visit),W.LPARAM],W.BOOL); enum(visit,0)
    return result


def activate(window):
    """Validate HWND/PID/path before activation; respect foreground policy."""
    if not same_owner(window): return False
    from ctypes import wintypes as W
    u=C.windll.user32
    valid = any(
        w.hwnd == window.hwnd and w.pid == window.pid and key(w.path) == key(window.path)
        and (not window.app_id or w.app_id.casefold() == window.app_id.casefold())
        for w in enumerate_windows(app_ids=bool(window.app_id))
    )
    if not valid: return False
    iconic=bind(u,'IsIconic',[W.HWND],W.BOOL)
    show=bind(u,'ShowWindowAsync',[W.HWND,C.c_int],W.BOOL)
    foreground=bind(u,'SetForegroundWindow',[W.HWND],W.BOOL)
    if iconic(window.hwnd): show(window.hwnd,9)
    if foreground(window.hwnd): return True
    # Windows can reject focus changes; request attention instead of bypassing it.
    class Flash(C.Structure):
        _fields_=[('size',W.UINT),('hwnd',W.HWND),('flags',W.DWORD),('count',W.UINT),('timeout',W.DWORD)]
    info=Flash(C.sizeof(Flash),window.hwnd,3,3,0)
    bind(u,'FlashWindowEx',[C.POINTER(Flash)],W.BOOL)(C.byref(info))
    return False


def same_owner(window):
    if not WINDOWS:
        return False
    from ctypes import wintypes as W
    read_owner = bind(C.windll.user32, "GetWindowThreadProcessId",
                      [W.HWND, C.POINTER(W.DWORD)], W.DWORD)
    pid = W.DWORD()
    return bool(read_owner(window.hwnd, C.byref(pid)) and pid.value == window.pid)
