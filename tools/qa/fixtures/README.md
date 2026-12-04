# Shared wallpaper and DPI setup for S1

Use these same two PNGs and the primary display for both clock implementations. The fixtures are 1920 × 1080, matching the display resolution. Both use identical line geometry with different palettes. Fine lines reveal blur, while broad color bands should remain visible through the card.

| Windows scale | HWND DPI | Card body in screen pixels (left, top, width, height) | Crop including 44 DIP margin |
|---|---:|---|---|
| 100% | 96 | 851, 424, 218, 112 | 306 × 200 |
| 150% | 144 | 796, 396, 327, 168 | 459 × 300 |
| 175% | 168 | 770, 382, 382, 196 | 536 × 350 |
| 200% | Unavailable | No physical sample | The driver exposes 100%, 125%, 150% and 175% only. |
| 100% Windows + 2× application rendering | 96 | 742, 368, 436, 224 | 612 × 400 |

**Setup and restoration.** Acquire the shared display lock first. Keep the Windows wallpaper layout at Fill and tiling off. In PowerShell on this host, use the helper that S1-A used. The full helper is included below in case the temporary directory has been cleared. The final command restores the original wallpaper. The helper's read-only invocation prints the effective primary-display scale and wallpaper path.

```powershell
$fixtureDir = 'C:/Users/mohan/.ao/data/artifacts/glassdesk-v0.7-6/fixtures'
$displayTool = Join-Path $env:TEMP 'glassdesk-s1a-6/display.py'
$original = 'C:/Users/mohan/AppData/Local/Packages/MicrosoftWindows.Client.CBS_cw5n1h2txyewy/LocalCache/Microsoft/IrisService/15843667515808165354/134407124651180311.jpg'
python -B $displayTool
try {
    foreach ($scale in 100,150,175) {
        foreach ($tone in 'light','dark') {
            python -B $displayTool --scale $scale --wallpaper (Join-Path $fixtureDir "wallpaper-$tone.png")
            if ($LASTEXITCODE -ne 0) { throw 'Display transition failed' }
            # Start a fresh PMv2 application, verify HWND DPI, capture, then close.
        }
    }
    # Supplemental 2x pass. Repeat each wallpaper at Windows 100%, rendering at
    # 2 device pixels per DIP inside the app. Use filenames with app2x-win100.
} finally {
    python -B $displayTool --scale 100 --wallpaper $original
    python -B $displayTool
}
```

**Capture alignment.** Center the 218 × 112 DIP card at physical (960,480), rounding its DIPs before translating to physical pixels as shown above. Capture the monitor composite at native resolution with the clock visible. The probe placed an owned, nonactivating wallpaper patch underneath the clock, covering physical (480,160) through (1440,800). It drew exactly that source rectangle of the currently selected PNG at 1:1, aligned to screen coordinates. This keeps other apps out of the crop and presents the same unblurred scene to each window compositor. Wait at least 1.2 s, flush the compositor and capture a 44 DIP margin on all sides. Check a 12×12 patch near each exterior corner against the source.

**400% detail crops.** Use the light fixture at physical 100%, physical 175%, and 2× app raster. The clock's top-left is the crop origin. In S1-A, the corner region spans (-6, -6) through (26, 26) DIPs, the calendar icon spans (13, 71) through (30, 88), and the time line spans (13, 32) through (122, 71). Multiply each coordinate by the render scale and round it before cropping the PNG. Add the 44 DIP margin converted to pixels for the image coordinates. For S1-B, keep the corner region and align the other two rectangles to the visible calendar icon and time line if their placement differs. Enlarge each crop by exactly 4× using nearest-neighbor.

**200% substitute.** The display supports up to 175% at 1920 × 1080. For the agreed 2× substitute, set each exact fixture at Windows 100% using `--scale 100 --wallpaper <fixture>`. In S1-A, the capture harness overrides the monitor scale to 2.0 in memory via `capture.py 200 <light|dark> --app-2x --x 371 --y 184`. Windows reports 96 DPI for the HWND. Clock layout, its 436 × 224 texture, text, shadows and clipping all render at 2 device pixels per DIP. In S1-B, launch a fresh Qt process with `QT_SCALE_FACTOR=2` for that process only. Verify Qt's device pixel ratio is 2, the HWND still reports 96 DPI, and the clock card occupies 436 × 224 physical pixels at the position in the table. Capture the same 612 × 400 physical screen rectangle. Use filenames containing `app2x-win100` for this pass.

### Display helper used by S1-A

Save as `display.py`. It queries the primary source by its GDI name and uses that adapter and source ID for the per-monitor DPI request. Windows' device-info types −3/−4 are private and version-dependent. It checks the supported range and effective result on this build. Wallpaper uses `SystemParametersInfoW` and is read back via SPI_GETDESKWALLPAPER.


```python
"""Primary-display scaling for the controlled S1 run (Windows build 26300)."""
import argparse,ctypes as C,time
from ctypes import wintypes as W
from pathlib import Path
u=C.WinDLL('user32',use_last_error=True)
u.SetProcessDpiAwarenessContext(C.c_void_p(-4))
def check(code):
    if code: raise C.WinError(code)
class Luid(C.Structure):
    _fields_=[('low',W.DWORD),('high',W.LONG)]
class Source(C.Structure):
    _fields_=[('adapter',Luid),('id',W.UINT),('mode',W.UINT),('status',W.UINT)]
class PathInfo(C.Structure):
    _fields_=[('source',Source),('target',C.c_byte*48),('flags',W.UINT)]
class Header(C.Structure):
    _fields_=[('kind',C.c_int),('size',W.UINT),('adapter',Luid),('id',W.UINT)]
class Name(C.Structure):
    _fields_=[('header',Header),('name',W.WCHAR*32)]
class Scale(C.Structure):
    _fields_=[('header',Header),('minimum',C.c_int),('current',C.c_int),('maximum',C.c_int)]
class SetScale(C.Structure):
    _fields_=[('header',Header),('relative',C.c_int)]
class Monitor(C.Structure):
    _fields_=[('size',W.DWORD),('rect',W.RECT),('work',W.RECT),('flags',W.DWORD),('device',W.WCHAR*32)]
def primary():
    u.MonitorFromPoint.argtypes=[W.POINT,W.DWORD];u.MonitorFromPoint.restype=W.HANDLE
    mi=Monitor(C.sizeof(Monitor));h=u.MonitorFromPoint(W.POINT(0,0),1)
    if not u.GetMonitorInfoW(W.HANDLE(h),C.byref(mi)): raise C.WinError()
    return mi
def find_source(name):
    for attempt in range(4):
        pc,mc=W.UINT(),W.UINT()
        check(u.GetDisplayConfigBufferSizes(2,C.byref(pc),C.byref(mc)))
        paths=(PathInfo*pc.value)();modes=(C.c_byte*(64*mc.value))()
        err=u.QueryDisplayConfig(2,C.byref(pc),paths,C.byref(mc),modes,None)
        if err==122:continue
        check(err)
        for path in paths[:pc.value]:
            s=path.source;v=Name(Header(1,C.sizeof(Name),s.adapter,s.id))
            check(u.DisplayConfigGetDeviceInfo(C.byref(v)))
            if v.name==name:return s
    raise RuntimeError('Primary source unavailable')
def get_scale(s):
    q=Scale(Header(-3,C.sizeof(Scale),s.adapter,s.id))
    check(u.DisplayConfigGetDeviceInfo(C.byref(q)))
    return q
SCALES=(100,125,150,175,200,225,250,300,350,400,450,500)
def percent(q):return SCALES[q.current-q.minimum]
def wall():
    buf=C.create_unicode_buffer(32768)
    if not u.SystemParametersInfoW(0x73,len(buf),buf,0):raise C.WinError()
    return buf.value
def main():
    p=argparse.ArgumentParser();p.add_argument('--scale',type=int,choices=(100,150,175,200));p.add_argument('--wallpaper',type=Path)
    a=p.parse_args();m=primary();s=find_source(m.device);q=get_scale(s)
    if a.scale is not None and percent(q)!=a.scale:
        relative=SCALES.index(a.scale)+q.minimum
        assert q.minimum<=relative<=q.maximum
        change=SetScale(Header(-4,C.sizeof(SetScale),s.adapter,s.id),relative)
        check(u.DisplayConfigSetDeviceInfo(C.byref(change)))
        for _ in range(30):
            time.sleep(.2);q=get_scale(s)
            if percent(q)==a.scale:break
        assert percent(q)==a.scale
        time.sleep(1)
    if a.wallpaper:
        path=a.wallpaper.resolve(strict=True)
        if not u.SystemParametersInfoW(20,0,C.c_wchar_p(str(path)),3): raise C.WinError()
        time.sleep(.7)
    print('display',m.device,'physical',m.rect.right-m.rect.left,m.rect.bottom-m.rect.top,'scale',percent(q),'wallpaper',wall())
if __name__=='__main__': main()
```
