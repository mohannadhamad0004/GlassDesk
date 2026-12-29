"""Read-only Win32 window tracking; exact executable matching, no injection."""
import ctypes as C
import os
import ntpath
import json
import re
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


def aliases(path):
    """Every path a shortcut to this program can point at.

    Discord, Claude and similar apps run from a versioned app-1.2.3 folder below
    the program their shortcut starts. Steam's windows belong to its web helper.
    """
    found = [key(path)]
    launcher = re.sub(r'\\app-\d[^\\]*(?=\\[^\\]+$)', '', found[0])
    if launcher != found[0]:
        found.append(launcher)
    root, helper, _ = found[0].partition('\\bin\\cef\\')
    if helper and found[0].endswith('\\steamwebhelper.exe'):
        found.append(root + '\\steam.exe')
    return found


def program(path):
    """One stable identity for a program across its updates."""
    return aliases(path)[-1]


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
    script = r"""$ErrorActionPreference='SilentlyContinue'; [Console]::InputEncoding=[Text.Encoding]::UTF8; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $paths=ConvertFrom-Json ([Console]::In.ReadToEnd()); $s=New-Object -ComObject WScript.Shell; $out=@{}; foreach($p in $paths){try { $t=$s.CreateShortcut($p).TargetPath; $a=$s.CreateShortcut($p).Arguments; if($t -and $t.EndsWith('\Update.exe',[StringComparison]::OrdinalIgnoreCase) -and $a -match '--processStart[ =]+"?([^"\\/ ]+\.exe)'){$t=(Split-Path $t)+'\'+$Matches[1]}; if($t -and $t.EndsWith('.exe',[StringComparison]::OrdinalIgnoreCase)){$out[$p]=$t} }catch{}}; ConvertTo-Json -Compress -InputObject $out"""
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
            if app_ids and not app_id and path.lower().endswith('\\applicationframehost.exe'):
                # Store apps share one host process. The window itself names the app.
                app_id=window_app_id(int(hwnd),pid.value)
            if path: result.append(Window(int(hwnd),pid.value,path,buf.value,app_id))
        except (OSError,ValueError): pass
        return True
    enum=bind(u,'EnumWindows',[type(visit),W.LPARAM],W.BOOL); enum(visit,0)
    return result


_window_ids = {}


def window_app_id(hwnd, pid):
    """Read the AppUserModelID that a store app's frame window carries."""
    if (hwnd, pid) in _window_ids:
        return _window_ids[hwnd, pid]
    from bluetooth_audio import _PropertyKey, _PropVariant
    from system_levels import _com, _com_pointer, _guid, _invoke, _ptr
    value, app_id = _PropVariant(), ''
    try:
        with _com(), _com_pointer() as store:
            read = C.OleDLL('shell32').SHGetPropertyStoreForWindow
            read.argtypes = [_ptr, _ptr, _ptr]
            read(hwnd, _guid('886d8eeb-8cf2-4446-8d02-cdba1dbdcf99'), C.byref(store))
            identity = _PropertyKey(_guid('9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3'), 5)
            _invoke(store, 5, (_ptr, _ptr), C.byref(identity), C.byref(value))
            if value.type == 31 and value.value:  # VT_LPWSTR
                app_id = C.wstring_at(value.value)
            C.windll.ole32.PropVariantClear(C.byref(value))
    except OSError:
        return ''
    if len(_window_ids) > 200:
        _window_ids.clear()
    _window_ids[hwnd, pid] = app_id
    return app_id


_names = {}


def program_name(path):
    """The name a program gives itself, such as Google Chrome for chrome.exe."""
    if path not in _names:
        _names[path] = _file_description(path) or ntpath.splitext(ntpath.basename(path))[0]
    return _names[path]


def store_app_name(app_id):
    """The Start menu name of a packaged app, such as Terminal."""
    if app_id not in _names:
        # Ask the Shell, not WinRT: its objects outlive this short-lived thread and crash the process.
        from dock_badges import _shell_strings
        source = 'shell:AppsFolder\\' + app_id
        # PKEY_ItemNameDisplay
        found = _shell_strings([source], 'b725f130-47ef-101a-a5f1-02608c9eebac', 10)
        _names[app_id] = found.get(source, '').strip()[:60]
    return _names[app_id]


def _file_description(path):
    from ctypes import wintypes as W
    library = C.windll.version
    size = bind(library, 'GetFileVersionInfoSizeW', [W.LPCWSTR, C.c_void_p], W.DWORD)(path, None)
    if not size:
        return ''
    data = C.create_string_buffer(size)
    query = bind(library, 'VerQueryValueW', [C.c_void_p, W.LPCWSTR, C.POINTER(C.c_void_p), C.POINTER(W.UINT)], W.BOOL)
    found, length = C.c_void_p(), W.UINT()
    if not bind(library, 'GetFileVersionInfoW', [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p], W.BOOL)(path, 0, size, data):
        return ''
    if not query(data, '\\VarFileInfo\\Translation', C.byref(found), C.byref(length)) or length.value < 4:
        return ''
    language, codepage = (C.c_ushort * 2).from_address(found.value)
    if not query(data, f'\\StringFileInfo\\{language:04x}{codepage:04x}\\FileDescription', C.byref(found), C.byref(length)):
        return ''
    return C.wstring_at(found.value).strip()[:60] if length.value else ''


def close_window(window):
    """Ask a window to close, exactly as the Windows taskbar does. It can still ask to save."""
    if not same_owner(window):
        return False
    from ctypes import wintypes as W
    post = bind(C.windll.user32, 'PostMessageW', [W.HWND, W.UINT, W.WPARAM, W.LPARAM], W.BOOL)
    return bool(post(window.hwnd, 0x112, 0xF060, 0))  # WM_SYSCOMMAND, SC_CLOSE


def end_task(windows):
    """Stop the processes behind these windows, including the ones they started."""
    pids = {window.pid for window in windows if same_owner(window)}
    for pid in pids:
        subprocess.run(['taskkill.exe', '/PID', str(pid), '/T', '/F'], capture_output=True, timeout=15,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    return bool(pids)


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
