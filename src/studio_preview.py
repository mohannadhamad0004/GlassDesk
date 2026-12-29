"""Preview only. All pixels originate here, including the background."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QImage, QPainter, QPainterPath, QColor, QLinearGradient,
                           QPen, QPixmap)
from PySide6.QtWidgets import QWidget
from pathlib import Path
import studio_art as art


def scene(w,h):
    # Generated once from the supplied Glass Lab silk.frag, with no foreground.
    silk=QImage(str(Path(__file__).with_name("studio-silk.jpg")))
    if not silk.isNull():
        silk=silk.scaled(w,h,Qt.KeepAspectRatioByExpanding,Qt.SmoothTransformation)
        return silk.copy((silk.width()-w)//2,(silk.height()-h)//2,w,h).convertToFormat(
            QImage.Format_ARGB32_Premultiplied)
    im=QImage(w,h,QImage.Format_ARGB32_Premultiplied)
    im.fill(QColor("#1d2542"))
    p=QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(w/820,h/245)
    for i,(a,b,c) in enumerate([("#ffac73","#fe9482","#833e8e"),("#ffc398","#db638c","#592b76"),
                               ("#ffb9bb","#9449aa","#302679"),("#f399de","#633ca4","#121c53"),
                               ("#a795ff","#404eb9","#061334"),("#a2efff","#137db3","#101e49"),
                               ("#88ffda","#188690","#102459"),("#5cdccf","#143956","#0d1d35")]):
        x=i*105-30
        path=QPainterPath()
        path.moveTo(x-360,274)
        path.cubicTo(x+160,260,x-80,-60,x+480,-48)
        path.lineTo(1300,-48)
        path.lineTo(1300,275)
        path.closeSubpath()
        g=QLinearGradient(x-15,45,x+160,224)
        g.setColorAt(0,QColor(a))
        g.setColorAt(.34,QColor(b))
        g.setColorAt(1,QColor(c))
        p.fillPath(path,g)
        p.setPen(QPen(QColor(255,255,255,78),1.4))
        p.drawPath(path)
    p.end()
    return im


class Preview(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.cfg=cfg
        self.setMinimumHeight(206)
        self.setMaximumHeight(274)
        self.setMouseTracking(True)
        self.setCursor(Qt.OpenHandCursor)
        self.gpu=self.device=self.image=self.bg=None
        self.failed=""
        self.xy=(.5,.66)
        self.point=(-999,-999)
        self.drag=None
        self.ink={}
        self.setToolTip("Drag the dock. This scene is generated locally.")

    def update_cfg(self, cfg):
        self.cfg=cfg
        self.update()

    def mousePressEvent(self,event):
        if self.dock.contains(event.position()):
            self.drag=self.dock.center()-event.position()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseReleaseEvent(self,event):
        self.drag=None
        self.setCursor(Qt.OpenHandCursor)

    def mouseMoveEvent(self,event):
        pos=event.position()
        if self.drag is not None:
            center=pos+self.drag
            self.xy=center.x()/self.width(),center.y()/self.height()
        self.point=pos.x(),pos.y()
        self.update()

    def leaveEvent(self,event):
        self.point=(-999,-999)
        self.update()

    def close_gpu(self):
        if self.gpu:
            self.gpu.close()
            self.gpu=None
        if self.device:
            self.device.close()
            self.device=None

    def paintEvent(self,event):
        w,h=self.width(),self.height()
        ratio=self.devicePixelRatioF()
        W,H=round(w*ratio),round(h*ratio)
        if self.bg is None or self.bg.width()!=W or self.bg.height()!=H:
            self.bg=scene(W,H)
            self.image=(W,H,bytes(self.bg.constBits()))
        s=min(1,(w-28)/649)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip=QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()),15,15)
        p.setClipPath(clip)
        p.drawImage(QRectF(self.rect()),self.bg)
        for island in (True,False):
            a,b=(234*s,38*s) if island else (649*s,59*s)
            x=(w-a)/2 if island else min(w-a-8,max(8,w*self.xy[0]-a/2))
            y=20 if island else min(h-b-8,max(8,h*self.xy[1]-b/2))
            bounds=QRectF(x,y,a,b)
            if not island:
                self.dock=bounds
            rad=(19 if island else 18)*s
            mode=self.cfg.get("island_glass" if island else "dock_glass","Original")
            alpha=150 if island else max(26,round((100-self.cfg.get("dock_transparency",61))*2.55))
            if self.cfg.get("graphics_policy")=="Economy" or self.cfg.get("material")=="Solid":
                mode="Original"
            if self.cfg.get("material")=="Solid":
                alpha=255
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(4,12,29,42))
            p.drawRoundedRect(bounds.translated(0,4),rad,rad)
            p.setBrush(QColor(16,24,44,alpha))
            p.setPen(QPen(QColor(255,255,255,76),1))
            p.drawRoundedRect(bounds,rad,rad)
            size=(round(a*ratio),round(b*ratio))
            if mode!="Original" and not self.failed:
                try:
                    if not self.gpu:
                        import liquid_gpu
                        self.device=liquid_gpu.n._CompositionDevice()
                        self.gpu=liquid_gpu.Pass(self.device)
                    light=((self.point[0]-x)*ratio,(self.point[1]-y)*ratio)
                    opts=tuple(self.cfg[k] for k in ("lens_bend","lens_width","lens_light"))
                    opacity=self.cfg.get("opacity",62) if island else 100-self.cfg.get("dock_transparency",61)
                    self.gpu.draw(size,s*ratio,rad*ratio,light,opts,
                                  self.image if mode in ("Wallpaper","Liquid","Silk","Clear") else None,
                                  (x/w,y/h,1/W,1/H),liquid=mode in ("Liquid","Silk"),pill=island,clear=mode=="Clear",
                                  frost=self.cfg.get("lens_frost",32)/10,preview=True,
                                  tint=min(.82,opacity*self.cfg.get("intensity",76)/11000))
                    pixels=self.gpu.preview_pixels()
                    p.drawImage(bounds,QImage(pixels,*size,size[0]*4,QImage.Format_ARGB32_Premultiplied))
                except Exception as exc:
                    self.failed=str(exc)
                    self.close_gpu()
            key=(island,size)
            if key not in self.ink:
                if len(self.ink)>6:
                    self.ink.clear()
                self.ink[key]=art.layer(size,s*ratio,island,"9:41 PM",False,-1)
            p.drawImage(bounds,self.ink[key])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(6,16,31,180))
        p.setFont(art.font(11,600))
        caption = ("GPU unavailable  /  original material" if self.failed else
                    "GENERATED SCENE     /     "+("DIRECT3D 11" if self.gpu else "ORIGINAL"))
        label=QRectF(10,h-33,p.fontMetrics().horizontalAdvance(caption)+20,23)
        p.drawRoundedRect(label,11,11)
        p.setPen(Qt.white)
        p.drawText(label,Qt.AlignCenter,caption)
        p.end()
