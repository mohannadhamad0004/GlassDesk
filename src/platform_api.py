"""Small OS adapters. No registry, shell replacement, or persistent OS changes."""
import ctypes
import os
import platform
import subprocess
import webbrowser
from pathlib import Path
import app_catalog

WINDOWS = platform.system() == 'Windows'

class Metrics:
    def __init__(self):
        self.previous = None
    def read(self):
        try:
            if WINDOWS:
                from ctypes import wintypes
                class Memory(ctypes.Structure):
                    _fields_ = [('length', wintypes.DWORD), ('load', wintypes.DWORD)] + [(n, ctypes.c_ulonglong) for n in ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','avail_extended')]
                mem = Memory(); mem.length = ctypes.sizeof(mem)
                if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                    raise OSError('GlobalMemoryStatusEx')
                idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
                if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
                    raise OSError('GetSystemTimes')
                def val(x): return (x.dwHighDateTime << 32) | x.dwLowDateTime
                total, busy = val(kernel)+val(user), val(kernel)+val(user)-val(idle)
                ram = mem.load
            else:
                with open('/proc/stat', encoding='utf-8') as f:
                    parts = list(map(int, f.readline().split()[1:9]))
                total, busy = sum(parts), sum(parts)-parts[3]-parts[4]
                with open('/proc/meminfo', encoding='utf-8') as f:
                    entries = {line.split(':')[0]: int(line.split()[1]) for line in f if len(line.split()) > 1}
                ram = 100*(1-entries['MemAvailable']/entries['MemTotal'])
            cpu = None
            if self.previous and total > self.previous[0]:
                cpu = max(0, min(100, round(100*(busy-self.previous[1])/(total-self.previous[0]))))
            self.previous = total, busy
            return cpu, max(0, min(100, round(ram)))
        except (OSError, ValueError, KeyError, AttributeError):
            return None, None

def agent_processes():
    """Process-name heuristic only; not agent status or session discovery."""
    try:
        if WINDOWS:
            flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            raw = subprocess.check_output(['tasklist','/FO','CSV','/NH'], text=True, errors='replace', timeout=4, creationflags=flags)
            import csv
            names = [r[0].lower() for r in csv.reader(raw.splitlines()) if r]
        else:
            raw = subprocess.check_output(['ps','-eo','comm='], text=True, timeout=4)
            names = [n.strip().lower() for n in raw.splitlines()]
        return [label for label, match in [('Codex','codex'),('Claude','claude'),('Antigravity','antigravity')] if any(match in n for n in names)]
    except (OSError, subprocess.SubprocessError):
        return []

def launch(action, target=None):
    home = str(Path.home())
    if action == 'browser':
        if WINDOWS: return os.startfile('https://www.google.com', cwd=home)
        return webbrowser.open('https://www.google.com')
    if action == 'files':
        if WINDOWS: return subprocess.Popen(['explorer.exe', home], cwd=home)
        return subprocess.Popen(['xdg-open', str(Path.home())])
    if action == 'terminal':
        if WINDOWS: return subprocess.Popen(['cmd.exe'], cwd=home, creationflags=subprocess.CREATE_NEW_CONSOLE)
        return subprocess.Popen(['x-terminal-emulator'])
    if action == 'system':
        if WINDOWS: return os.startfile('ms-settings:')
        raise OSError('Windows Settings is only available on Windows.')
    if action == 'custom':
        if not target: raise OSError('Shortcut is missing.')
        if app_catalog.is_app_id(target):
            if WINDOWS: return subprocess.Popen(['explorer.exe',target], cwd=home)
            raise OSError('Start menu apps require Windows.')
        if app_catalog.is_web_link(target):
            if target.startswith('ms-windows-store:'):
                if WINDOWS: return os.startfile(target, cwd=home)
                raise OSError('Microsoft Store requires Windows.')
            if WINDOWS: return os.startfile(target, cwd=home)
            return webbrowser.open(target)
        if not Path(target).exists(): raise OSError('Shortcut target is missing.')
        if WINDOWS: return os.startfile(target, cwd=home)
        return subprocess.Popen([target])
    raise ValueError('Unknown action')

def media(action):
    keys = {'previous':0xB1, 'play':0xB3, 'next':0xB0, 'mute':0xAD, 'down':0xAE, 'up':0xAF}
    if not WINDOWS: raise OSError('Media keys are available on Windows only.')
    key = keys[action]
    ctypes.windll.user32.keybd_event(key, 0, 0, 0)
    ctypes.windll.user32.keybd_event(key, 0, 2, 0)

def work_area(root):
    """Primary monitor work area, excludes normal taskbar on Windows."""
    if WINDOWS:
        from ctypes import wintypes
        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()

def enable_dpi_awareness():
    if WINDOWS:
        try: ctypes.windll.user32.SetProcessDPIAware()
        except (OSError, AttributeError): pass


def taskbar_autohide(value=None):
    """Read or change Windows' supported taskbar auto-hide preference."""
    if not WINDOWS: raise OSError('Taskbar auto-hide is Windows-only.')
    from ctypes import wintypes
    class AppBarData(ctypes.Structure):
        _fields_ = [('cbSize',wintypes.DWORD),('hWnd',wintypes.HWND),
                    ('uCallbackMessage',wintypes.UINT),('uEdge',wintypes.UINT),
                    ('rc',wintypes.RECT),('lParam',ctypes.c_ssize_t)]
    user32=ctypes.windll.user32
    find=user32.FindWindowW; find.argtypes=[wintypes.LPCWSTR,wintypes.LPCWSTR]; find.restype=wintypes.HWND
    send=ctypes.windll.shell32.SHAppBarMessage
    send.argtypes=[wintypes.DWORD,ctypes.POINTER(AppBarData)]; send.restype=ctypes.c_size_t
    data=AppBarData(); data.cbSize=ctypes.sizeof(data); data.hWnd=find('Shell_TrayWnd',None)
    if not data.hWnd: raise OSError('Windows taskbar was not found.')
    if value is not None:
        data.lParam=2 | int(bool(value))
        send(0x0A,ctypes.byref(data))
    actual=bool(send(0x04,ctypes.byref(data)) & 1)
    if value is not None and actual != bool(value): raise OSError('Windows did not confirm the requested taskbar setting.')
    return actual


def foreground_pid():
    if not WINDOWS: return None
    from ctypes import wintypes as W
    u=ctypes.windll.user32
    get=u.GetForegroundWindow; get.restype=W.HWND
    pid_of=u.GetWindowThreadProcessId; pid_of.argtypes=[W.HWND,ctypes.POINTER(W.DWORD)]; pid_of.restype=W.DWORD
    pid=W.DWORD(); hwnd=get()
    if hwnd: pid_of(hwnd,ctypes.byref(pid))
    return pid.value or None
