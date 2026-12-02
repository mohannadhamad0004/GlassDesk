"""Read the Shell's associated app/shortcut icon; no external dependencies."""
import ctypes as C
import struct
import zlib
import base64
import platform
import app_catalog

def png_rgba(width,height,rgba):
    def chunk(kind, data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    stride=width*4
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\0'+rgba[i:i+stride] for i in range(0,len(rgba),stride))))+chunk(b'IEND',b'')

def icon_data(path):
    if platform.system() != 'Windows': return None
    from ctypes import wintypes as W
    class Info(C.Structure):
        _fields_=[('hIcon',W.HANDLE),('iIcon',C.c_int),('dwAttributes',W.DWORD),('szDisplayName',W.WCHAR*260),('szTypeName',W.WCHAR*80)]
    class Header(C.Structure):
        _fields_=[('size',W.DWORD),('width',W.LONG),('height',W.LONG),('planes',W.WORD),('bits',W.WORD),('compression',W.DWORD),('imageSize',W.DWORD),('x',W.LONG),('y',W.LONG),('used',W.DWORD),('important',W.DWORD)]
    shell=C.windll.shell32; gdi=C.windll.gdi32; user=C.windll.user32
    def bind(lib,name,args,ret):
        f=getattr(lib,name); f.argtypes=args; f.restype=ret; return f
    get=bind(shell,'SHGetFileInfoW',[C.c_void_p,W.DWORD,C.POINTER(Info),W.UINT,W.UINT],C.c_size_t)
    create_dc=bind(gdi,'CreateCompatibleDC',[W.HANDLE],W.HANDLE)
    create_dib=bind(gdi,'CreateDIBSection',[W.HANDLE,C.POINTER(Header),W.UINT,C.POINTER(C.c_void_p),W.HANDLE,W.DWORD],W.HANDLE)
    select=bind(gdi,'SelectObject',[W.HANDLE,W.HANDLE],W.HANDLE)
    delete=bind(gdi,'DeleteObject',[W.HANDLE],W.BOOL)
    delete_dc=bind(gdi,'DeleteDC',[W.HANDLE],W.BOOL)
    destroy=bind(user,'DestroyIcon',[W.HANDLE],W.BOOL)
    draw=bind(user,'DrawIconEx',[W.HANDLE,C.c_int,C.c_int,W.HANDLE,C.c_int,C.c_int,W.UINT,W.HANDLE,W.UINT],W.BOOL)
    info=Info()
    if app_catalog.is_app_id(path):
        ole=C.windll.ole32; pidl=C.c_void_p()
        init=bind(ole,'CoInitializeEx',[C.c_void_p,W.DWORD],C.c_long)
        uninit=bind(ole,'CoUninitialize',[],None)
        free=bind(ole,'CoTaskMemFree',[C.c_void_p],None)
        parse=bind(shell,'SHParseDisplayName',[W.LPCWSTR,C.c_void_p,C.POINTER(C.c_void_p),W.DWORD,C.c_void_p],C.c_long)
        hr=init(None,2)
        try:
            if parse(path,None,C.byref(pidl),0,None)<0 or not pidl.value: return None
            if not get(pidl,0,C.byref(info),C.sizeof(info),0x108) or not info.hIcon: return None
        finally:
            if pidl.value: free(pidl)
            if hr>=0: uninit()
    elif app_catalog.is_web_link(path): return None
    elif not get(C.cast(C.c_wchar_p(path),C.c_void_p),0,C.byref(info),C.sizeof(info),0x100) or not info.hIcon: return None
    dc=bitmap=old=None
    try:
        n=32; dc=create_dc(None)
        if not dc: return None
        bits=C.c_void_p(); hdr=Header(C.sizeof(Header),n,-n,1,32,0,0,0,0,0,0)
        bitmap=create_dib(dc,C.byref(hdr),0,C.byref(bits),None,0)
        if not bitmap or not bits.value: return None
        old=select(dc,bitmap)
        if not old or old == C.c_void_p(-1).value: old=None; return None
        C.memset(bits,0,n*n*4)
        if not draw(dc,0,0,info.hIcon,n,n,0,None,3): return None
        raw=C.string_at(bits,n*n*4)
        rgba=bytearray(len(raw))
        # DrawIconEx returns premultiplied alpha for modern icons.
        has_alpha=any(raw[3::4])
        mask=None
        if not has_alpha:
            C.memset(bits,0,n*n*4)
            if draw(dc,0,0,info.hIcon,n,n,0,None,1): mask=C.string_at(bits,n*n*4)
        for i in range(0,len(raw),4):
            b,g,r,a=raw[i:i+4]
            if not has_alpha: a=0 if mask and mask[i]>127 else 255
            elif 0<a<255: r,g,b=(min(255,round(x*255/a)) for x in (r,g,b))
            rgba[i:i+4]=bytes((r,g,b,a))
        return base64.b64encode(png_rgba(n,n,rgba)).decode('ascii')
    finally:
        if old: select(dc,old)
        if bitmap: delete(bitmap)
        if dc: delete_dc(dc)
        destroy(info.hIcon)
