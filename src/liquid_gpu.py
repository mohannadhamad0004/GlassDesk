"""Small D3D11 pass on GlassDesk's existing, UI-thread-only composition device."""
import ctypes as C
from ctypes import wintypes as W
from functools import lru_cache
from pathlib import Path
import v08_native as n
from v08_native import P, I, U, _release_com, _check, com_call

PP = C.POINTER(P)
F = C.c_float


def call(ptr, index, types, *args, result=None):
    return com_call(ptr, index, result, *types)(ptr, *args)


@lru_cache(maxsize=2)
def compile_shader(entry, profile):
    code = Path(__file__).with_name("liquid.hlsl").read_bytes()
    compiler = n.bind(C.WinDLL("d3dcompiler_47.dll"), "D3DCompile", I, P, C.c_size_t, P,
                      P, P, P, P, U, U, PP, PP)
    blob, errors = P(), P()
    try:
        hr = compiler(code, len(code), None, None, None, entry, profile, 0, 0,
                      C.byref(blob), C.byref(errors))
        if hr < 0 and errors:
            raise OSError(C.string_at(call(errors, 3, (), result=P)).decode(errors="replace"))
        _check(hr)
        return C.string_at(call(blob, 3, (), result=P), call(blob, 4, (), result=C.c_size_t))
    finally:
        _release_com(blob)
        _release_com(errors)


class Pass:
    def __init__(self, device):
        self.device = device
        self.d, self.ctx = device.device, device.context
        self.refs = {}
        self.shared = self.view = None
        self.size = self.image = None
        try:
            for key, slot, entry, profile in (("vs", 12, b"vertex", b"vs_4_0"),
                                                ("ps", 15, b"pixel", b"ps_4_0")):
                code = compile_shader(entry, profile)
                self.make(key, slot, (P, C.c_size_t, P), code, len(code), None)
            self.make("constants", 3, (P, P), (U*6)(112, 0, 4, 0, 0, 0), None)
            # Linear filtering, clamp at the edges. BGRA8 input has one mip.
            # The last value is FLT_MAX, so Clear glass can read the smaller mips.
            self.make("sampler", 23, (P,), (U*13)(21, 3, 3, 3, 0, 1, 1, 0, 0, 0, 0, 0, 0x7f7fffff))
        except Exception:
            self.close()
            raise

    def make(self, name, slot, types, *args):
        obj = P()
        _check(call(self.d, slot, (*types, PP), *args, C.byref(obj), result=I))
        _release_com(self.refs.get(name))
        self.refs[name] = obj

    def load_image(self, image):
        """Share one mipped copy of a wallpaper between every pane that shows it."""
        iw,ih,pixels = image
        if len(pixels) != iw*ih*4:
            raise ValueError("Invalid BGRA source")
        if not hasattr(self.device, "glass_images"):
            self.device.glass_images = {}
        cache = self.device.glass_images
        key = id(pixels), iw, ih
        entry = cache.get(key)
        if entry is None:
            self.make("upload", 5, (P,P), (U*11)(iw,ih,0,1,87,1,0,0,40,0,1), None)
            self.make("mipped", 7, (P,P), self.refs["upload"], None)
            call(self.ctx,48,(P,U,P,P,U,U),self.refs["upload"],0,None,C.cast(pixels,P),iw*4,0)
            call(self.ctx,54,(P,),self.refs["mipped"])
            # The entry keeps the pixels alive, so their id cannot be reused.
            entry = cache[key] = [self.refs.pop("upload"), self.refs.pop("mipped"), pixels, 0]
        entry[3] += 1
        self.release_image()
        self.shared = cache, key
        return entry[1]

    def release_image(self):
        if self.shared:
            cache, key = self.shared
            self.shared = None
            entry = cache[key]
            entry[3] -= 1
            if not entry[3]:
                del cache[key]
                _release_com(entry[1])
                _release_com(entry[0])

    def draw(self, size, scale, radius, pointer, options, image=None, mapping=(0,0,0,0), tile=False,
             *, liquid=False, frost=3.2, tint=.27, bright=False, pill=False, preview=False,
             clear=False, covered=0, dye=(.060,.085,.130)):
        w,h = size
        ctx, r = self.ctx, self.refs
        if self.size != size:
            self.make("rt", 5, (P,P), (U*11)(w,h,1,1,87,1,0,0,32,0,0), None)
            self.make("view", 9, (P,P), r["rt"], None)
            self.size = size
        if image is not self.image:
            if image:
                self.view = self.load_image(image)
            else:
                self.release_image()
                self.view = None
            self.image = image
        bend, edge, gloss = options
        params = (F*28)(w,h,scale,radius,*pointer,bend,edge,*mapping,
                        float(bool(image)),gloss/100,1,int(tile),int(liquid),frost,tint,
                        int(bright),int(pill),int(preview),int(clear),covered,*dye,1)
        call(ctx,48,(P,U,P,P,U,U),r["constants"],0,None,params,0,0)
        call(ctx,44,(U,P),1,(F*6)(0,0,w,h,0,1))
        call(ctx,24,(U,),4)
        call(ctx,11,(P,P,U),r["vs"],None,0)
        call(ctx,9,(P,P,U),r["ps"],None,0)
        call(ctx,16,(U,U,PP),0,1,C.byref(r["constants"]))
        call(ctx,10,(U,U,PP),0,1,C.byref(r["sampler"]))
        call(ctx,8,(U,U,PP),0,1,C.byref(self.view or P()))
        call(ctx,33,(U,PP,P),1,C.byref(r["view"]),None)
        call(ctx,13,(U,U),3,0)
        call(ctx,33,(U,PP,P),0,None,None)
        call(ctx,8,(U,U,PP),0,1,C.byref(P()))

    def publish(self, texture):
        w,h = self.size
        texture.resize(w,h,in_place=True)
        target, offset = P(), W.POINT()
        _check(call(texture.drawing,3,(P,P,PP,P),None,n._iid("6f15aaf2-d208-4e89-9ab4-489535d34f9c"),
                    C.byref(target),C.byref(offset),result=I))
        try:
            call(self.ctx,46,(P,U,U,U,U,P,U,P),target,0,offset.x,offset.y,0,self.refs["rt"],0,None)
        finally:
            _release_com(target)
            _check(call(texture.drawing,4,(),result=I))
        texture.publish()

    def preview_pixels(self):
        """Read only our own material target, never the host backdrop."""
        w,h = self.size
        self.make("staging",5,(P,P),(U*11)(w,h,1,1,87,1,0,3,0,0x20000,0),None)
        dest = self.refs["staging"]
        call(self.ctx,47,(P,P),dest,self.refs["rt"])
        data = n._MappedSubresource()
        _check(call(self.ctx,14,(P,U,I,U,P),dest,0,1,0,C.byref(data),result=I))
        try:
            return b"".join(C.string_at(data.data+y*data.row_pitch,w*4) for y in range(h))
        finally:
            call(self.ctx,15,(P,U),dest,0)

    def close(self):
        self.release_image()
        self.view = None
        for item in reversed(self.refs.values()):
            _release_com(item)
        self.refs.clear()
        self.image = None
