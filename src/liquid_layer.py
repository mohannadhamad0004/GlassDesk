"""Opt-in visual for GlassDesk. No windows are captured by this module."""
import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
import logging
import os
from time import monotonic
from pathlib import Path

import v08_native as n
from liquid_gpu import Pass

MODES = ("Original", "Lighting", "Wallpaper", "Liquid", "Silk", "Clear")
ROLES = ("dock", "island", "widget")


def quality(policy, fullscreen, ac, battery):
    if fullscreen or policy == "Economy":
        return 0
    if policy == "Adaptive" and ac == 0:
        return 0 if battery <= 20 else 1
    return 2


def power():
    # Widgets bind this shared ctypes function too. Use the same structure
    # so reading the battery cannot break subsequent live material changes.
    from v08_shell import PowerStatus
    info = PowerStatus()
    read = n.bind(C.windll.kernel32, "GetSystemPowerStatus", n.BOOL, C.POINTER(PowerStatus))
    if read(C.byref(info)):
        return info.ac, info.percentage
    return 255, 255


@lru_cache(maxsize=1)
def window_libraries():
    # Private handles: other modules bind the shared ones with their own signatures.
    return C.WinDLL("user32"), C.WinDLL("dwmapi")


def desktop_windows():
    """Return app window rectangles and GlassDesk's own windows, both ranked from the front.

    Only sizes and positions are read, never titles or contents.
    """
    apps, own = [], {}
    pid = n.D()
    user, dwm = window_libraries()
    process = n.bind(user, "GetWindowThreadProcessId", n.D, n.P, C.POINTER(n.D))
    is_visible = n.bind(user, "IsWindowVisible", n.BOOL, n.P)
    is_minimized = n.bind(user, "IsIconic", n.BOOL, n.P)
    style = n.bind(user, "GetWindowLongW", W.LONG, n.P, n.I)
    class_name = n.bind(user, "GetClassNameW", n.I, n.P, W.LPWSTR, n.I)
    dwm_read = n.bind(dwm, "DwmGetWindowAttribute", n.I, n.P, n.D, n.P, n.D)
    name = C.create_unicode_buffer(64)
    this_process = os.getpid()
    rank = 0

    @C.WINFUNCTYPE(n.BOOL, n.P, W.LPARAM)
    def visit(hwnd, _):
        nonlocal rank
        rank += 1
        process(hwnd, C.byref(pid))
        if pid.value == this_process:
            own[int(hwnd)] = rank
            return True
        if not is_visible(hwnd) or is_minimized(hwnd):
            return True
        extended = style(hwnd, -20)
        # Click-through layers and layered tool windows are other overlays.
        if extended & 0x20 or extended & 0x80080 == 0x80080:
            return True
        class_name(hwnd, name, len(name))
        if name.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return True
        hidden = n.D()
        if dwm_read(hwnd, 14, C.byref(hidden), 4) == 0 and hidden.value:
            return True  # Cloaked: suspended store apps and other virtual desktops
        rect = W.RECT()
        # The extended frame leaves out the invisible resize border.
        if dwm_read(hwnd, 9, C.byref(rect), C.sizeof(rect)) != 0:
            return True
        if rect.right - rect.left > 40 and rect.bottom - rect.top > 40:
            apps.append((rank, (rect.left, rect.top, rect.right, rect.bottom)))
        return True

    n.bind(user, "EnumWindows", n.BOOL, type(visit), W.LPARAM)(visit, 0)
    return apps, own


def is_covered(surface, windows):
    """Whether an app window is behind this pane."""
    apps, own = windows
    x, y, w, h = surface.position
    front = own.get(getattr(surface, "hwnd", None), 0) if surface.visible else 0
    inset = 6  # A window that only touches the pane is not behind it.
    return any(rank > front and left < x+w-inset and right > x+inset and top < y+h-inset and bottom > y+inset
               for rank, (left, top, right, bottom) in apps)


def follow_windows(surfaces, windows=None):
    """Show the live backdrop in Clear panes that currently sit over a window."""
    panes = [s for s in surfaces if getattr(s, "optics", None) and s.optics[0] == "Clear" and s.position]
    if not panes:
        return
    windows = desktop_windows() if windows is None else windows
    for surface in panes:
        covered = is_covered(surface, windows)
        if covered != surface.covered:
            surface.covered = covered
            if surface.visible or surface.prepared:
                sync(surface)


def source(position):
    if not position:
        return None, (0,0,0,0), False
    x,y,w,h = position
    monitor = n.monitor_at(W.POINT(x+w//2,y+h//2),0)
    info = n.Monitor(C.sizeof(n.Monitor))
    if not monitor or not n.get_monitor(monitor,C.byref(info)):
        return None, (0,0,0,0), False
    r = info.monitor
    style, sample = n._wallpaper_source((r.left,r.top,r.right,r.bottom), 2048)
    if not sample:
        return None, (0,0,0,0), False
    left,top,width,height = r.left,r.top,r.right-r.left,r.bottom-r.top
    iw,ih,tw,th,data = sample
    if style == "22":
        left,top,width,height = [n.user.GetSystemMetrics(i) for i in (76,77,78,79)]
    sw,sh = iw,ih
    if style == "2":
        sw,sh = width,height
    elif style in ("6","10","22"):
        ratio = (min if style=="6" else max)(width/iw,height/ih)
        sw,sh = iw*ratio, ih*ratio
    if style != "tile":
        left += (width-sw)/2
        top += (height-sh)/2
    return (tw,th,data), ((x-left)/sw,(y-top)/sh,1/sw,1/sh), style=="tile"


def silk_source(size, pill):
    # Align the environment map with the portion visible in the reference scene.
    # This does not change the user's desktop wallpaper.
    path = Path(__file__).with_name("studio-silk.jpg")
    try:
        sample = n._wallpaper_bitmap(path, path.stat().st_mtime_ns, 1640)
    except OSError:
        sample = None
    if not sample:
        return None, (0,0,0,0), False
    _, _, w, h, data = sample
    sx, sy = size
    span = .32 if pill else .79
    step = span / max(sx,sy)
    height = step * w / h
    return ((w,h,data), (.5 - sx*step/2, (.35 if pill else .62) - sy*height/2,
                         step, height), False)


def dye(surface, bright):
    """The tint chosen in Settings, near white for light glass and dark otherwise."""
    tint = bytes.fromhex(surface.appearance[0][1:]) if surface.appearance else (15, 22, 33)
    limit = .90 if bright else .17
    level = max(1/255, sum(c*w for c, w in zip(tint, (.299, .587, .114))) / 255)
    if bright:
        blend = max(0, (limit - level) / max(.001, 1 - level))
        return tuple(c/255 + (1 - c/255)*blend for c in tint)
    return tuple(c/255 * min(1, limit/level) for c in tint)


class Layer:
    def __init__(self, surface):
        self.parent = surface
        self.last = self.checked = None
        self.stamp = self.checked_at = 0
        self.image = None
        self.gpu = self.texture = self.visual = None
        try:
            self.gpu = Pass(n.Surface._device)
            brush = surface.compositor.create_surface_brush()
            self.texture = n._ContentTexture(n.Surface._device, brush)
            self.visual = surface.compositor.create_sprite_visual()
            self.visual.brush = brush
            surface.card.children.insert_below(
                self.visual, surface.face if surface.halo is None else surface.halo)
        except Exception:
            self.close()
            raise

    def render(self, point=None):
        s = self.parent
        size, scale = s.card_pixels
        options = s.optics
        bright = bool(s.appearance and s.appearance[-1] == "light")
        key = size,scale,s.radius,options,s.position,getattr(s,"optics_generation",0),bright,s.covered,s.appearance and s.appearance[0]
        if self.last == key:
            if point is None or monotonic()-self.stamp < .016:
                return
        else:
            if options[0] == "Silk":
                self.image,self.mapping,self.tile = silk_source(size, s.role == "island")
            else:
                self.image,self.mapping,self.tile = source(s.position if options[0] in ("Wallpaper", "Liquid", "Clear") else None)
            self.last = key
        self.stamp = monotonic()
        radius = min(s.radius*scale,min(size)/2)
        self.gpu.draw(size,scale,radius,point or (-999,-999),options[1:4],
                      self.image,self.mapping,self.tile,liquid=options[0] in ("Liquid","Silk"),
                      frost=options[4],tint=options[5],bright=bright,pill=s.role=="island",
                      clear=options[0]=="Clear",covered=int(s.covered),dye=dye(s, bright))
        self.gpu.publish(self.texture)
        self.visual.size = size
        state = options[0], self.image is not None
        if state != getattr(self, "reported", None):
            logging.getLogger(n.__name__).info("%s Direct3D 11 material=%s texture=%s", s.role, *state)
            self.reported = state

    def close(self):
        if self.visual:
            try:
                self.parent.card.children.remove(self.visual)
            except OSError:
                pass
        if self.texture:
            self.texture.close()
        if self.gpu:
            self.gpu.close()
        self.parent = self.visual = self.texture = self.gpu = self.image = None


def remove(surface):
    current = getattr(surface,"optical_layer",None)
    if current:
        surface.optical_layer = None
        current.close()
    legibility(surface, False)


def legibility(surface, clear):
    """Clear glass gets a soft shadow in the shape of its text and icons, and less tint."""
    if getattr(surface, "clear_look", False) == clear:
        return
    surface.clear_look = clear
    try:
        surface.tint.opacity = .8 if clear else 1
        if surface.halo is not None:
            surface.halo.is_visible = clear
    except OSError:
        pass  # The next draw recovers from a lost composition device.


def sync(surface, point=None):
    if not (surface.target and surface.glass and surface.card_pixels and surface.optics
            and not surface.card_shape and surface.optics != getattr(surface,"failed_optics",None)):
        remove(surface)
        return
    try:
        if not getattr(surface,"optical_layer",None):
            surface.optical_layer = Layer(surface)
        if surface.optics[0] == "Clear" and surface.position:
            # A pane that opens or moves must not show wallpaper over an app.
            layer, now = surface.optical_layer, monotonic()
            if surface.position != layer.checked and (not surface.visible or now - layer.checked_at > .1):
                layer.checked, layer.checked_at = surface.position, now
                surface.covered = is_covered(surface, desktop_windows())
        surface.optical_layer.render(point)
        legibility(surface, surface.optics[0] == "Clear")
    except Exception:
        remove(surface)
        surface.failed_optics = surface.optics
        logging.getLogger(n.__name__).exception("Using original material after liquid rendering failed")


def configure(surface, cfg, level):
    mode = cfg.get(surface.role+"_glass","Original")
    if level == 1 and mode == "Wallpaper":
        mode = "Lighting"
    enabled = level and mode in MODES[1:]
    # Match the lab's tint while respecting independent dock transparency.
    opacity = 100 - cfg.get("dock_transparency",61) if surface.role=="dock" else cfg.get("opacity",62)
    if mode == "Clear" and surface.role != "dock":
        opacity = min(opacity, 100) * .82
    tint = min(.82, opacity * cfg.get("intensity",76) / 11000)
    opts = (mode, cfg.get("lens_bend",16), cfg.get("lens_width",13), cfg.get("lens_light",84),
            cfg.get("lens_frost",32)/10, tint) if enabled else None
    if getattr(surface,"optics",None) != opts:
        surface.failed_optics = None
        surface.optics = opts
        if not opts:
            remove(surface)
    surface.pointer_light = level == 2 and bool(cfg.get("animation_speed",100))
    if opts and getattr(surface,"card_pixels",None):
        sync(surface)
