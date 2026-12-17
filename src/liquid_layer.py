"""Opt-in visual for GlassDesk. No windows are captured by this module."""
import ctypes as C
from ctypes import wintypes as W
import logging
from time import monotonic
from pathlib import Path

import v08_native as n
from liquid_gpu import Pass

MODES = ("Original", "Lighting", "Wallpaper", "Liquid", "Silk")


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


class Layer:
    def __init__(self, surface):
        self.parent = surface
        self.last = None
        self.stamp = 0
        self.image = None
        self.gpu = self.texture = self.visual = None
        try:
            self.gpu = Pass(n.Surface._device)
            brush = surface.compositor.create_surface_brush()
            self.texture = n._ContentTexture(n.Surface._device, brush)
            self.visual = surface.compositor.create_sprite_visual()
            self.visual.brush = brush
            surface.card.children.insert_below(self.visual, surface.face)
        except Exception:
            self.close()
            raise

    def render(self, point=None):
        s = self.parent
        size, scale = s.card_pixels
        options = s.optics
        bright = bool(s.appearance and s.appearance[-1] == "light")
        key = size,scale,s.radius,options,s.position,getattr(s,"optics_generation",0),bright
        if self.last == key:
            if point is None or monotonic()-self.stamp < .016:
                return
        else:
            if options[0] == "Silk":
                self.image,self.mapping,self.tile = silk_source(size, s.role == "island")
            else:
                self.image,self.mapping,self.tile = source(s.position if options[0] in ("Wallpaper", "Liquid") else None)
            self.last = key
        self.stamp = monotonic()
        radius = min(s.radius*scale,min(size)/2)
        self.gpu.draw(size,scale,radius,point or (-999,-999),options[1:4],
                      self.image,self.mapping,self.tile,liquid=options[0] in ("Liquid","Silk"),
                      frost=options[4],tint=options[5],bright=bright,pill=s.role=="island")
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


def sync(surface, point=None):
    if not (surface.target and surface.glass and surface.card_pixels and surface.optics
            and not surface.card_shape and surface.optics != getattr(surface,"failed_optics",None)):
        remove(surface)
        return
    try:
        if not getattr(surface,"optical_layer",None):
            surface.optical_layer = Layer(surface)
        surface.optical_layer.render(point)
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
