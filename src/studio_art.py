"""Original vector artwork and synthetic scenes. No file or screen sampling."""
from PySide6.QtCore import Qt, QRectF, QPointF, QByteArray
from PySide6.QtGui import (QImage, QPainter, QFont, QColor, QPen,
                           QFontMetricsF)
from PySide6.QtSvg import QSvgRenderer

def font(px, weight=500):
    f = QFont("Segoe UI")
    f.setPixelSize(round(px))
    f.setWeight(QFont.Weight(weight))
    return f

def icon(i):
    def grad(name, a, b):
        return (f'<linearGradient id="{name}" x1="0" y1="0" x2=".25" y2="1">'
                f'<stop stop-color="#{a}"/><stop offset="1" stop-color="#{b}"/></linearGradient>')
    def tile(r=23):
        return f'<rect x="2" y="2" width="96" height="96" rx="{r}" fill="url(#g)" stroke="white" stroke-opacity=".35"/>'
    def disk():
        return '<circle cx="50" cy="50" r="48" fill="url(#g)" stroke="white" stroke-opacity=".4"/>'
    def path(d,fill="white"):
        return f'<path d="{d}" fill="{fill}"/>'
    if i==0:
        a,b="70f4ff","0052ed"
        s=disk()+'<circle cx="50" cy="50" r="44" stroke="white" stroke-width="4" fill="none"/>'
        s+=''.join(f'<path transform="rotate({n*10} 50 50)" d="M50 11v{8 if n%3==0 else 4}" stroke="white" stroke-width="2"/>' for n in range(36))
        s+=path("M19 82L43 43L57 57Z")+path("M81 18L43 43L57 57Z","#ff3651")+path("M19 82L50 50L81 18L57 57Z","#00000040")
    elif i==1:
        a,b="ffbc14","ec7c02"
        s=path("M1 17Q1 11 8 11H35L46 22H92Q99 22 99 29V83H1Z","url(#g)")
        s+='<rect x="7" y="29" width="86" height="52" rx="5" fill="#fff9cb"/>'
        s+=grad("y","ffe679","ffae00")+path("M1 42Q1 37 7 37H93Q99 37 99 43V84Q99 90 93 90H7Q1 90 1 84Z","url(#y)")
        s+=grad("p","32bbff","0260c4")+'<rect x="23" y="65" width="54" height="25" rx="6" fill="url(#p)"/>'+path("M32 77h36v4H32z","#074b99")
    elif i==2:
        a,b="3e414d","0e1119"
        s='<rect x="2" y="9" width="96" height="82" rx="12" stroke="#a4a6af" stroke-width="2" fill="url(#g)"/>'
        s+=path("M17 30L38 49L17 68L12 62L27 49L12 36Z")+path("M43 62h31v6H43z","#b9f5eb")
    elif i==4:
        a,b="ff7175","e20b49"
        s=tile()+path("M74 18V66C74 80 50 85 50 72C50 64 58 62 67 60V36L39 42V74C39 88 15 92 15 80C15 72 24 69 32 68V27Z")
    elif i==5:
        a,b="ffffff","ebeff7"
        s=tile()+''.join(f'<ellipse transform="rotate({j*45} 50 50)" cx="50" cy="29" rx="13" ry="22" fill="#{c}" opacity=".84"/>' for j,c in enumerate("ffb300 ffea00 62cf25 00c5ac 0084fd 9336ed f2227a ff5321".split()))
    elif i==6:
        a,b="65deff","1262f6"
        s=tile()+path("M13 27H87L50 55Z M12 33L37 53L12 74Z M88 33L63 53L88 74Z M17 75L41 56L50 63L59 56L83 75Z")
    elif i==7:
        a,b="fff","edeff9"
        s=tile(16)+grad("k","ffda43","ffb60a")+path("M2 30V18Q2 2 18 2H82Q98 2 98 18V30Z","url(#k)")
        s+=path("M14 48H84V51H14ZM14 61H84V64H14ZM14 74H61V77H14Z","#a2a7b0")
    elif i==8:
        a,b="75f778","00b844"
        s=disk()+path("M20 80L25 65C5 30 47 9 72 28C102 51 70 85 39 74Z")
        s+=''.join(f'<circle cx="{x}" cy="49" r="4.8" fill="#22c955"/>' for x in (34,50,66))
    else:
        a,b="15cfff","0060c4"
        s=path("M5 33L16 23L70 62V2L94 14V86L70 98V83Z","url(#g)")+path("M5 67L70 2V38L16 77Z","#2cb3ff")+path("M70 2L94 14V86L70 98Z","#0076d4")
    return QByteArray(('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">'+grad('g',a,b)+s+'</svg>').encode())

def paint_icon(p, index, x, y, size):
    if index==3:
        step=round(size*.54)
        for k,i in enumerate((9,4,8,6)):
            paint_icon(p,i,x+step*(k%2),y+step*(k//2),size-step)
        return
    QSvgRenderer(icon(index)).render(p,QRectF(x,y,size,size))

def layer(size, scale, island, clock, long_title, hover, bright=False):
    w,h=size
    image=QImage(w,h,QImage.Format_RGBA8888)
    image.fill(Qt.transparent)
    p=QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    ink=QColor("#111929") if bright else QColor("white")
    def label(x,y,width,height,value,px,weight=600):
        p.setFont(font(px*scale,weight))
        bounds=QRectF(round(x*scale),round(y*scale),round(width*scale),round(height*scale))
        fm=QFontMetricsF(p.font())
        shown=fm.elidedText(value,Qt.ElideRight,bounds.width()-1)
        assert fm.horizontalAdvance(shown)<=bounds.width()+.5
        assert island or shown==value
        p.setPen(QColor(255,255,255,120) if bright else QColor(0,0,0,120))
        p.drawText(bounds.translated(0,1),Qt.AlignCenter,shown)
        p.setPen(ink)
        p.drawText(bounds,Qt.AlignCenter,shown)
    if island:
        title="Afterglow   ·   Luna" if not long_title else "Afterglow in the Midnight Garden — Extended Instrumental Session"
        label(44,0,153,38,title,13)
        p.scale(scale,scale)
        p.setPen(QPen(QColor("#006358" if bright else "#a5ffeb"),2.5,Qt.SolidLine,Qt.RoundCap))
        for i,length in enumerate((5,13,9,17,7)):
            p.drawLine(QPointF(17+4*i,19-length/2),QPointF(17+4*i,19+length/2))
        p.setPen(QPen(ink,1.6,Qt.SolidLine,Qt.RoundCap))
        p.drawLine(207,17,212,22)
        p.drawLine(212,22,217,17)
    else:
        p.setPen(Qt.NoPen)
        for i in range(10):
            x=round((9+47*i)*scale)
            if i==hover:
                p.setBrush(QColor(255,255,255,42))
                p.drawRoundedRect(QRectF(x-3*scale,7*scale,45*scale,45*scale),10*scale,10*scale)
            paint_icon(p,i,x,round(10*scale),round(39*scale))
            if i in (0,1,8):
                p.setBrush(QColor(12,24,35,215) if bright else QColor(255,255,255,235))
                p.drawRoundedRect(QRectF(x+12*scale,round(52*scale),15*scale,max(2,round(2.4*scale))),scale,scale)
        label(565,8,80,22,clock,14)
        label(565,29,80,19,"17 DEC",12)
        p.scale(scale,scale)
        p.setPen(QPen(QColor(12,24,35,100) if bright else QColor(255,255,255,95),1))
        p.drawLine(480,15,480,44)
        p.setPen(QPen(ink,1.65,Qt.SolidLine,Qt.RoundCap))
        p.drawArc(QRectF(494,21,17,17),125*16,290*16)
        p.drawLine(QPointF(502.5,19),QPointF(502.5,28))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(537,20,14,14))
        p.drawLine(549,32,555,38)
    p.end()
    return image

def backdrop(w,h,dpr,index):
    im=QImage(w,h,QImage.Format_RGBA8888)
    p=QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(dpr,dpr)
    w,h=w/dpr,h/dpr
    def rect(x,y,width,height,col,r=0):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(x,y,width,height),r,r)
    def text(x,y,s,col,size=13,bold=500):
        p.setPen(QColor(col))
        p.setFont(font(size,bold))
        p.drawText(QPointF(x,y),s)
    if index==3:
        rect(0,0,w,h,"#f2f4ed")
        rect(.48*w,0,w,h,"#172039")
        p.translate(w/2,h/2)
        p.rotate(-24)
        for j in range(-36,37):
            x=j*36
            rect(x,-1400,1,2800,"#75889c")
            rect(-1400,x,2800,1,"#75889c")
            if j%4==0:
                rect(x-2,-1400,5,2800,("#ff6848" if j%8 else "#19b89d"))
                for i in range(-6,7):
                    text(x+10,i*144+27,"Aa 09",("#ff6536" if j%8 else "#14b89d"),23,700)
    else:
        dark=index==1
        bg,fg,muted,line,nav,accent=("#18191c","#eeeff2","#a3a5ad","#303136","#111214","#82dec7") if dark else ("#fafafa","#1b2331","#606978","#e1e4ea","#f0f2f6","#00866b")
        rect(0,0,w,h,bg)
        rect(0,0,176,h,nav)
        for j,name in enumerate(("Collection","All files","Recent","Favorites","Shared","Archive")):
            if j==1:rect(12,64,152,36,line,8)
            text(26,42+j*43,name,fg if j<2 else muted,16 if not j else 14,600)
        text(211,55,"All files",fg,30,600)
        text(212,87,"NAME",muted,11,600)
        text(w-269,87,"MODIFIED",muted,11,600)
        text(w-109,87,"SIZE",muted,11,600)
        for j in range(int(h//55)+1):
            y=103+55*j
            rect(210,y,w-241,1,line)
            paint_icon(p,(1,7,4,5,2,6)[j%6],211,y+13,29)
            name=("Studio assets","Field notes","Afterglow.wav","Morning light","Build tools","Correspondence")[j%6]
            text(255,y+33,name,fg,14)
            text(w-269,y+33,str(17-j%12)+" Dec, 2026",muted)
            text(w-109,y+33,str(7+j*2)+" MB",muted)
        rect(176,0,1,h,line)
        text(w-117,49,"+  New",accent,15,600)
    p.end()
    return im
