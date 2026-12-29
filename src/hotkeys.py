"""Local, session-only Win key tap handling. No key history or persistence.
The optional bare-Win mode defers Win-down until another key is pressed;
ordinary Windows chords are replayed, never intentionally swallowed.
Ctrl+Alt+G is a registered fallback, and the mouse tab always works.
"""
import ctypes as C
import platform
import threading
import queue

WINDOWS = platform.system() == 'Windows'
WIN = (0x5B, 0x5C)

class WinTap:
    """Pure input state machine. Results: suppress, replay down, toggle."""
    def __init__(self): self.pending = None; self.chord = set()
    def event(self, key, down, enabled=True, modifier=False):
        if key in WIN:
            if down:
                if key == self.pending: return True, None, False
                if self.pending is not None:
                    old=self.pending; self.pending=None; self.chord.update((old,key)); return False,old,False
                if not enabled or modifier or self.chord:
                    self.chord.add(key); return False,None,False
                self.pending=key; return True,None,False
            if key == self.pending:
                self.pending=None
                return True,None,enabled
            self.chord.discard(key); return False,None,False
        if down and self.pending is not None:
            old=self.pending; self.pending=None; self.chord.add(old); return False,old,False
        return False,None,False

class Hotkeys:
    def __init__(self):
        self.events=queue.SimpleQueue(); self.enabled=False; self.thread=None; self.tid=0; self.stop=threading.Event(); self.fallback=True
    def start(self,enabled,fallback=True):
        self.enabled=enabled; self.fallback=fallback
        if WINDOWS and (enabled or fallback):
            self.thread=threading.Thread(target=self._run,daemon=True); self.thread.start()
    def close(self):
        self.stop.set(); self.enabled=False
        if self.thread and self.tid:
            C.windll.user32.PostThreadMessageW(self.tid,0x12,0,0)
        if self.thread: self.thread.join(timeout=.4)
    def _run(self):
        from ctypes import wintypes as W
        u=C.windll.user32; k=C.windll.kernel32
        def bind(lib,name,args,ret):
            fn=getattr(lib,name); fn.argtypes=args; fn.restype=ret; return fn
        callback=C.WINFUNCTYPE(C.c_ssize_t,C.c_int,W.WPARAM,W.LPARAM)
        class KBD(C.Structure):
            _fields_=[('vk',W.DWORD),('scan',W.DWORD),('flags',W.DWORD),('time',W.DWORD),('extra',C.c_size_t)]
        next_hook=bind(u,'CallNextHookEx',[W.HANDLE,C.c_int,W.WPARAM,W.LPARAM],C.c_ssize_t)
        set_hook=bind(u,'SetWindowsHookExW',[C.c_int,callback,W.HMODULE,W.DWORD],W.HANDLE)
        unhook=bind(u,'UnhookWindowsHookEx',[W.HANDLE],W.BOOL)
        module=bind(k,'GetModuleHandleW',[W.LPCWSTR],W.HMODULE)
        get_state=bind(u,'GetAsyncKeyState',[C.c_int],C.c_short)
        inject=bind(u,'keybd_event',[W.BYTE,W.BYTE,W.DWORD,C.c_size_t],None)
        register=bind(u,'RegisterHotKey',[W.HWND,C.c_int,W.UINT,W.UINT],W.BOOL)
        unregister=bind(u,'UnregisterHotKey',[W.HWND,C.c_int],W.BOOL)
        msg=W.MSG(); u.PeekMessageW(C.byref(msg),None,0,0,0); self.tid=k.GetCurrentThreadId()
        state=WinTap()
        @callback
        def hook(code,wp,lp):
            if code==0 and wp in (0x100,0x101,0x104,0x105):
                try:
                    data=C.cast(lp,C.POINTER(KBD)).contents
                    if not data.flags & 0x10:
                        down=wp in (0x100,0x104)
                        # Only query pre-existing modifier state, not the current event.
                        modifier=bool(data.vk in WIN and down and any(get_state(v)&0x8000 for v in (0x10,0x11,0x12)))
                        suppress,replay,toggle=state.event(data.vk,down,self.enabled,modifier)
                        if replay is not None: inject(replay,0,1,0)
                        if toggle: self.events.put('toggle')
                        if suppress: return 1
                except Exception: pass
            return next_hook(None,code,wp,lp)
        handle=None; registered=False
        try:
            if self.fallback:
                registered=bool(register(None,1,0x4000|0x0001|0x0002,0x47))
            handle=set_hook(13,hook,module(None),0)
            if not handle: self.events.put('win_unavailable')
            if self.fallback and not registered: self.events.put('fallback_unavailable')
            # Windows silently drops a keyboard hook that answers late even a few
            # times. Then the Windows key opens Start again. Renew it regularly.
            timer=bind(u,'SetTimer',[W.HWND,C.c_size_t,W.UINT,C.c_void_p],C.c_size_t)(None,0,20000,None)
            while not self.stop.is_set() and u.GetMessageW(C.byref(msg),None,0,0)>0:
                if msg.message==0x113 and timer and msg.wParam==timer:
                    if handle and state.pending is None and not state.chord:
                        renewed=set_hook(13,hook,module(None),0)
                        if renewed: unhook(handle); handle=renewed
                elif msg.message==0x312 and msg.wParam==1: self.events.put('toggle')
                else: u.TranslateMessage(C.byref(msg)); u.DispatchMessageW(C.byref(msg))
        finally:
            if handle: unhook(handle)
            if registered: unregister(None,1)
            # Pending Win-down was never sent, so no key-up is required.
