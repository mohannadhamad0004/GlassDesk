"""Optional native Windows 11 Desktop Acrylic behind a Tk overlay.
Uses public DWM APIs; request success is not proof of visual blur.
"""
import ctypes as C
import platform

WINDOWS=platform.system()=='Windows'

class Acrylic:
    def __init__(self):
        self.hwnd=None; self.geometry=None; self.error=''; self.enabled=False
    def hide(self):
        if self.hwnd:
            self._show(self.hwnd,0)
        self.geometry=None
    def close(self):
        if self.hwnd:
            self._destroy(self.hwnd); self.hwnd=None
        self.geometry=None; self.enabled=False
    def _create(self):
        from ctypes import wintypes as W
        from window_tracker import bind
        u=C.windll.user32; g=C.windll.gdi32; d=C.windll.dwmapi
        self._show=bind(u,'ShowWindow',[W.HWND,C.c_int],W.BOOL)
        self._destroy=bind(u,'DestroyWindow',[W.HWND],W.BOOL)
        self._ancestor=bind(u,'GetAncestor',[W.HWND,W.UINT],W.HWND)
        self._pos=bind(u,'SetWindowPos',[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT],W.BOOL)
        self._region=bind(u,'SetWindowRgn',[W.HWND,W.HANDLE,W.BOOL],C.c_int)
        self._round=bind(g,'CreateRoundRectRgn',[C.c_int]*6,W.HANDLE)
        self._delete=bind(g,'DeleteObject',[W.HANDLE],W.BOOL)
        # Native non-layered popup; no taskbar entry, no activation.
        create=bind(u,'CreateWindowExW',[W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,W.HMENU,W.HINSTANCE,C.c_void_p],W.HWND)
        self.hwnd=create(0x08000000|0x80|0x20,'STATIC','',0x80000000|0x4,0,0,10,10,None,None,None,None)
        # SS_BLACKRECT provides a black client surface for extended DWM frame.
        if not self.hwnd: raise OSError('Backdrop window could not be created')
        class Margins(C.Structure):
            _fields_=[('left',C.c_int),('right',C.c_int),('top',C.c_int),('bottom',C.c_int)]
        margins=Margins(-1,-1,-1,-1)
        extend=bind(d,'DwmExtendFrameIntoClientArea',[W.HWND,C.POINTER(Margins)],C.c_long)
        attr=bind(d,'DwmSetWindowAttribute',[W.HWND,W.DWORD,C.c_void_p,W.DWORD],C.c_long)
        if extend(self.hwnd,C.byref(margins))!=0: raise OSError('DWM frame extension unavailable')
        dark=C.c_int(1); attr(self.hwnd,20,C.byref(dark),C.sizeof(dark))
        acrylic=C.c_int(3)
        if attr(self.hwnd,38,C.byref(acrylic),C.sizeof(acrylic))!=0: raise OSError('Desktop Acrylic unavailable (requires Windows 11 22H2+)')
        self.enabled=True
    def sync(self,win,bounds,topmost):
        if not WINDOWS or self.error: return False
        try:
            if not self.hwnd: self._create()
            if self.geometry and self.geometry[:2]==(bounds,topmost): return True
            win.update_idletasks()
            overlay=self._ancestor(win.winfo_id(),2)
            if not overlay: raise OSError('Overlay window unavailable')
            w,h,x,y=bounds; state=(bounds,topmost,overlay)
            if self.geometry==state: return True
            r=min(42,h-2); region=self._round(1,1,w-1,h-1,r,r)
            if not region: raise OSError('Backdrop region unavailable')
            if not self._region(self.hwnd,region,True):
                self._delete(region); raise OSError('Backdrop clipping failed')
            # Move in the same topmost band, directly behind the overlay.
            if not self._pos(self.hwnd,C.c_void_p(-1 if topmost else -2),x,y,w,h,0x10|0x200): raise OSError('Backdrop positioning failed')
            if not self._pos(self.hwnd,overlay,x,y,w,h,0x10|0x40|0x200): raise OSError('Backdrop stacking failed')
            self.geometry=state; return True
        except (OSError,AttributeError,ValueError,C.ArgumentError) as e:
            self.close(); self.error=str(e); return False
