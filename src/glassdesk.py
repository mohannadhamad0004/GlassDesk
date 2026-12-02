"""GlassDesk v0.7 - desktop overlay prototype, Python standard library only."""
import argparse
import atexit
import calendar
import datetime as dt
import queue
import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path

import config
import clock_model
import app_catalog
import windows_icons
import platform_api as osapi
import native_glass
import window_tracker as tracker
import hotkeys

KEY = '#ff00fe'
FONT = 'Segoe UI' if osapi.WINDOWS else 'DejaVu Sans'

class Panel:
    def __init__(self, app):
        self.app=app; self.win=tk.Toplevel(app.root); self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg=KEY if osapi.WINDOWS else '#111820')
        self.canvas=tk.Canvas(self.win, highlightthickness=0, bd=0, bg=KEY if osapi.WINDOWS else '#111820')
        self.canvas.pack(fill='both', expand=True)
        self.color_key=False
        if osapi.WINDOWS:
            try: self.win.wm_attributes('-transparentcolor',KEY); self.color_key=True
            except tk.TclError: pass
        self.canvas.bind('<Motion>',self.motion); self.canvas.bind('<Leave>',self.leave)
        self.canvas.bind('<Button-1>',self.click); self.win.bind('<Escape>',lambda e:self.app.hide_overlay())
        self.targets=[]; self.hover=None; self.bounds=None; self.context=[]
        self.acrylic=native_glass.Acrylic(); self.glass=False; self.mags={}; self.anim_id=None; self.icon_refs=[]
        self.canvas.bind('<Button-3>',self.right_click)
    @property
    def t(self): return self.app.theme
    def place(self,w,h,x,y,visible=True):
        if not visible:
            self.acrylic.hide(); self.glass=False; self.win.withdraw(); self.bounds=None; self.hover=None; self.mags={}; return
        bounds=(w,h,x,y)
        if self.bounds != bounds:
            self.win.geometry(f'{w}x{h}{x:+d}{y:+d}'); self.bounds=bounds
        self.win.attributes('-topmost',True if self is self.app.handle else (self.app.cfg['clock_topmost'] if self is self.app.widget else self.app.cfg['topmost']))
        try: self.win.attributes('-alpha', self.app.cfg['opacity']/100)
        except tk.TclError: pass
        if self.win.state()=='withdrawn': self.win.deiconify()
        # Single opaque drawing surface. v0.4's independent DWM window and
        # color-keyed text layer could become misaligned or show magenta text.
        self.glass=False
        self.acrylic.hide()
    def rounded(self,x,y,w,h,r,fill,outline='',width=1):
        r=min(r,w/2,h/2)
        pts=[x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y]
        return self.canvas.create_polygon(pts,smooth=True,splinesteps=24,fill=fill,outline=outline,width=width)
    def start(self,w,h):
        self.canvas.delete('all'); self.targets=[]; self.context=[]; self.icon_refs=[]; self.button_fills={}
        self.rounded(1,1,w-2,h-2,min(25,h/2),self.t['panel'],self.t['edge'])
        self.canvas.create_line(25,3,w-25,3,fill=self.t['edge'])
    def text(self,x,y,text,size=11,color=None,bold=False,anchor='center'):
        return self.canvas.create_text(x,y,text=text,fill=color or self.t['text'],font=(FONT,-round(size*1.25),'bold' if bold else 'normal'),anchor=anchor)
    def button(self,x,y,w,h,label,action,sub=None,selected=False,size=11):
        key=(x,y,w,h)
        base=self.t['selected'] if selected else self.t['tile']
        tile=self.rounded(x,y,w,h,10,self.t['edge'] if self.hover==key else base,self.t['edge'])
        self.button_fills[tile]=base
        self.text(x+w/2,y+h/2-(5 if sub else 0),label,size,bold=True)
        if sub: self.text(x+w/2,y+h-10,sub,8,self.t['muted'])
        self.targets.append((key,action,tile))
    def icon_button(self,x,y,w,h,icon,label,action,image=None,context=None,running=0):
        key=(x,y,w,h)
        tile=self.rounded(x,y,w,h,15,self.t['tile'] if self.hover==key else self.t['panel'])
        mag=self.mags.get(key,1.0) if self.app.cfg['magnification'] else 1.0
        cx=x+w/2; cy=y+26-(mag-1)*7; c=self.canvas; ink=self.t['text']; before=set(c.find_all())
        def line(*pts): c.create_line(*pts,fill=ink,width=2,capstyle='round',joinstyle='round')
        if image is not None:
            size=max(32,min(48,4*round(32*mag/4)))
            scaled=self.app.scaled_icon(image,size); self.icon_refs.append(scaled)
            c.create_image(cx,cy,image=scaled)
        elif icon=='add':
            line(cx-8,cy,cx+8,cy); line(cx,cy-8,cx,cy+8)
        elif icon=='web':
            c.create_oval(cx-10,cy-10,cx+10,cy+10,outline=ink,width=2)
            c.create_oval(cx-4,cy-10,cx+4,cy+10,outline=ink,width=1)
            line(cx-9,cy,cx+9,cy)
        elif icon=='files':
            line(cx-11,cy+8,cx-11,cy-7,cx-3,cy-7,cx,cy-3,cx+11,cy-3,cx+11,cy+8,cx-11,cy+8)
        elif icon=='term':
            line(cx-9,cy-6,cx-2,cy,cx-9,cy+6); line(cx+1,cy+6,cx+9,cy+6)
        elif icon=='win':
            for dx in (-10,2):
                for dy in (-10,2): c.create_rectangle(cx+dx,cy+dy,cx+dx+8,cy+dy+8,fill=ink,outline='')
        elif icon=='panel':
            self.rounded(cx-11,cy-9,22,18,4,self.t['tile'],ink)
            line(cx-7,cy-4,cx+7,cy-4); line(cx-7,cy,cx+3,cy); line(cx-7,cy+4,cx+7,cy+4)
        elif icon=='setup':
            c.create_oval(cx-8,cy-8,cx+8,cy+8,outline=ink,width=2); c.create_oval(cx-3,cy-3,cx+3,cy+3,outline=ink,width=2)
            for dx,dy in [(0,10),(0,-10),(10,0),(-10,0)]: line(cx+dx*.7,cy+dy*.7,cx+dx,cy+dy)
        elif icon=='exit':
            c.create_arc(cx-9,cy-9,cx+9,cy+9,start=125,extent=290,style='arc',outline=ink,width=2); line(cx,cy-11,cx,cy)
        elif icon in ('up','down'):
            sign=1 if icon=='up' else -1
            line(cx-7,cy+sign*3,cx,cy-sign*4,cx+7,cy+sign*3); line(cx,cy-sign*4,cx,cy+sign*9)
        else:
            self.rounded(cx-16,cy-16,32,32,9,self.t['tile'],self.t['edge'])
            self.text(cx,cy,label[:1].upper(),round(14*mag),self.t['accent'],True)
        if image is None and mag!=1:
            for obj in set(c.find_all())-before: c.scale(obj,cx,cy,mag,mag)
        self.text(cx,y+h-10,label[:10],8,self.t['muted'])
        if running:
            for j in range(min(3,running)):
                dotx=cx+(j-(min(3,running)-1)/2)*7
                c.create_oval(dotx-2,y+h-3,dotx+2,y+h+1,fill=self.t['accent'],outline='')
        self.targets.append((key,action,tile))
        if context is not None: self.context.append((key,context))
    def hit(self,x,y):
        return next(((key,action,tile) for key,action,tile in self.targets if key[0]<=x<=key[0]+key[2] and key[1]<=y<=key[1]+key[3]),None)
    def motion(self,e):
        target=self.hit(e.x,e.y); new=target[0] if target else None
        if new!=self.hover:
            self.hover=new
            if self is self.app.dock:
                self.animate(); self.canvas.configure(cursor='hand2' if target else ''); return
            for key,_,tile in self.targets: self.canvas.itemconfigure(tile,fill=self.t['edge'] if key==new else self.button_fills.get(tile,self.t['tile']))
        self.canvas.configure(cursor='hand2' if target else '')
    def leave(self,e):
        self.hover=None
        if self is self.app.dock: self.animate(); return
        for _,_,tile in self.targets: self.canvas.itemconfigure(tile,fill=self.button_fills.get(tile,self.t['tile']))
    def animate(self):
        if self.anim_id is None and self.app.running: self.anim_id=self.win.after(16,self.animation_frame)
    def animation_frame(self):
        self.anim_id=None
        if not self.app.running or not self.bounds: self.mags={}; return
        pending=False
        for key,_,_ in self.targets:
            target=1.45 if key==self.hover and self.app.cfg['magnification'] else 1.0
            current=self.mags.get(key,1.0); diff=target-current
            if abs(diff)>.012: self.mags[key]=current+diff*.28; pending=True
            else: self.mags[key]=target
        self.app.render_dock()
        if pending: self.animate()
    def click(self,e):
        hit=self.hit(e.x,e.y)
        if hit: hit[1]()
    def right_click(self,e):
        target=self.hit(e.x,e.y)
        if not target: return
        for key, callback in self.context:
            if key == target[0]: callback(e); return
    def bar(self,x,y,w,label,value):
        self.text(x,y,label,9,self.t['muted'],anchor='w')
        self.text(x+w,y,'--' if value is None else f'{value}%',10,bold=True,anchor='e')
        self.rounded(x,y+14,w,8,4,self.t['track'])
        if value: self.rounded(x,y+14,max(4,w*value/100),8,4,self.t['memory'] if label=='Memory' else self.t['accent'])

class GlassDesk:
    def __init__(self,root,settings_path=None,allow_win_key=True):
        self.root=root; self.root.withdraw(); self.settings_path=settings_path
        self.cfg=config.load(settings_path); self.summoned=not self.cfg['on_demand']; self.expanded=self.summoned; self.last_foreground=None; self.settings_win=None; self.clock_settings_win=None
        self.clock_month=None; self.clock_options=True
        self.cpu=None; self.ram=None; self.agents=[]; self.agent_ready=False; self.status=''; self.status_until=0
        self.taskbar_original=None; self.taskbar_error=''; atexit.register(self.restore_taskbar)
        self.icon_cache={}; self.icon_pending=set(); self.icon_results=queue.Queue(); self.dock_page=0; self.library_win=None
        self.window_list=[]; self.resolved={}; self.window_queue=queue.Queue(); self.window_pending=False; self.scaled_cache={}; self.metrics=osapi.Metrics(); self.results=queue.Queue(); self.running=True; self.scan_pending=False
        self.dock=Panel(self); self.notch=Panel(self); self.widget=Panel(self); self.handle=Panel(self)
        self.allow_win_key=allow_win_key; self.hotkeys=hotkeys.Hotkeys(); self.hotkeys.start(self.cfg['win_tap'] and self.allow_win_key); self.hotkey_timer=None
        self.root.protocol('WM_DELETE_WINDOW',self.exit)
        self.render(); self.tick(); self.scan(); self.scan_windows(); self.poll_hotkeys()
    @property
    def theme(self): return config.THEMES[self.cfg['theme']]
    def inform(self,message):
        self.status=message[:80]; self.status_until=dt.datetime.now().timestamp()+7
        self.summoned=True; self.expanded=True; self.render()
    def show_overlay(self):
        self.summoned=True; self.expanded=True; self.last_foreground=osapi.foreground_pid(); self.render()
        for panel in (self.dock,self.notch,self.widget):
            if panel.bounds: panel.win.lift()
    def hide_overlay(self):
        self.summoned=False; self.render()
        for name in ('settings_win','library_win','clock_settings_win'):
            win=getattr(self,name,None)
            if win and win.winfo_exists(): win.destroy()
    def toggle_overlay(self):
        if self.summoned: self.hide_overlay()
        else: self.show_overlay()
    def poll_hotkeys(self):
        if not self.running: return
        try:
            while True:
                event=self.hotkeys.events.get_nowait()
                if event=='toggle': self.toggle_overlay()
                elif event=='win_unavailable': self.status='Win key unavailable; use Ctrl+Alt+G or the mouse tab'; self.status_until=dt.datetime.now().timestamp()+60
                elif event=='fallback_unavailable': self.status='Ctrl+Alt+G unavailable; use the mouse tab'; self.status_until=dt.datetime.now().timestamp()+60
        except queue.Empty: pass
        pid=osapi.foreground_pid()
        if self.cfg['on_demand'] and self.summoned and pid and pid!=os.getpid() and self.last_foreground and pid!=self.last_foreground:
            self.hide_overlay()
        if pid: self.last_foreground=pid
        self.hotkey_timer=self.root.after(100,self.poll_hotkeys)
    def act(self,action,target=None):
        try:
            if self.cfg['on_demand'] and self.cfg['dismiss_on_launch']: self.hide_overlay()
            osapi.launch(action,target)
        except (OSError,ValueError) as e: self.inform(str(e))
    def media(self,action):
        try: osapi.media(action)
        except (OSError,ValueError) as e: self.inform(str(e))
    def toggle(self):
        # Panel visibility is independent from the dock and clock. No floating header.
        if not self.cfg['notch']: return
        self.expanded=not self.expanded; self.render()
    def persist(self):
        try: config.save(self.cfg,self.settings_path)
        except OSError as e: self.inform('Could not save: '+str(e))
    def flip_dock(self):
        self.cfg['dock_position']='bottom' if self.cfg['dock_position']=='top' else 'top'
        if self.settings_win and self.settings_win.winfo_exists(): self.position_var.set(self.cfg['dock_position'])
        self.render(); self.persist()
    def restore_taskbar(self):
        if self.taskbar_original is None: return True
        try:
            osapi.taskbar_autohide(self.taskbar_original)
            self.taskbar_original=None; self.taskbar_error=''; return True
        except OSError as e:
            self.taskbar_error=str(e); return False
    def set_taskbar_hidden(self, enabled):
        if not enabled: return self.restore_taskbar()
        try:
            if self.taskbar_original is None: self.taskbar_original=osapi.taskbar_autohide()
            osapi.taskbar_autohide(True); self.taskbar_error=''; return True
        except OSError as e:
            msg=str(e); self.restore_taskbar(); self.taskbar_error=msg; return False
    def render_dock(self):
        a,b,c,d=osapi.work_area(self.root); sw=c-a
        # Dock is a launcher, not a shell replacement. Top and bottom are reversible.
        top=self.cfg['dock_position']=='top'
        actions=[]
        if self.cfg['builtins']:
            actions=[('Web','web',lambda:self.act('browser'),None),('Files','files',lambda:self.act('files'),None),('Terminal','term',lambda:self.act('terminal'),None)]
        for i,item in enumerate(self.cfg['shortcuts']):
            actions.append((item['name'],'custom',lambda path=item['path']:self.click_app(path),i))
        # Page rather than squeezing icons into unreadable sizes on smaller screens.
        capacity=max(1,min(12,(sw-38)//62-6))
        pages=max(1,(len(actions)+capacity-1)//capacity); self.dock_page=min(self.dock_page,pages-1)
        actions=actions[self.dock_page*capacity:(self.dock_page+1)*capacity]
        if pages>1:
            actions.append((f'{self.dock_page+1}/{pages}','custom',lambda:self.next_page(pages),None))
        if self.cfg['notch']:
            actions.append(('GlassDesk','panel',self.toggle,None))
        actions += [('Pin app','add',self.open_library,None),('Bottom' if top else 'Top','down' if top else 'up',self.flip_dock,None),('Settings','setup',self.open_settings,None),('Hide','exit',self.hide_overlay,None)]
        step=62; w=16+step*len(actions); h=82
        p=self.dock; p.place(w,h,a+(sw-w)//2,b+8 if top else d-h-12,self.cfg['dock'] and self.summoned); p.start(w,h)
        for i,(label,icon,callback,index) in enumerate(actions):
            image=None; context=None
            if index is not None:
                item=self.cfg['shortcuts'][index]; image=self.app_icon(item['path']); context=lambda e,index=index:self.pin_menu(e,index)
            p.icon_button(8+i*step,7,step-4,66,icon,label,callback,image,context,len(self.app_windows(item['path'])) if index is not None else 0)
        p.mags={k:v for k,v in p.mags.items() if any(k==t[0] for t in p.targets)}
    def clock_change(self,key,value):
        self.cfg[key]=value; self.persist(); self.render()
    def toggle_clock(self):
        self.clock_change('widget',not self.cfg['widget'])
    def move_month(self,delta):
        now=dt.datetime.now()
        self.clock_month=clock_model.month_shift(*(self.clock_month or (now.year,now.month)),delta)
        self.render()
    def today(self):
        self.clock_month=None; self.render()
    def toggle_clock_options(self):
        self.clock_options=not self.clock_options; self.render()
    def render(self):
        if self.summoned: self.render_dock()
        a,b,c,d=osapi.work_area(self.root); sw=c-a; sh=d-b; now=dt.datetime.now(); top=self.cfg['dock_position']=='top'
        w=min(510,sw-16); h=310
        dock_bounds=self.dock.bounds if self.cfg['dock'] else None
        panel_visible=self.cfg['notch'] and self.expanded
        gap=98 if top and dock_bounds else 102 if dock_bounds else 12
        start=(dock_bounds[3]+dock_bounds[1]+8 if top else max(b+4,dock_bounds[3]-h-8)) if dock_bounds else (b+12 if top else max(b+4,d-h-12))
        handle=self.handle
        handle_visible=not self.summoned or (not self.cfg['dock'] and not panel_visible)
        handle.place(100,30,c-114,b+4 if top else d-34,handle_visible)
        if handle_visible:
            handle.start(100,30); handle.button(3,3,94,24,'GlassDesk',self.show_overlay if not self.summoned else self.toggle,size=9)
        if not self.summoned:
            for panel in (self.dock,self.notch,self.widget): panel.place(1,1,0,0,False)
            return
        cw=min(318,sw-16); side=self.cfg['clock_side']; wx=c-cw-14 if side=='right' else a+14
        nx=a+(sw-w)//2; wy=b+gap if top else b+8
        if self.cfg['widget'] and panel_visible and nx<wx+cw+12 and nx+w+12>wx:
            candidate=wx-w-16 if side=='right' else wx+cw+16
            if a+8<=candidate and candidate+w<=c-8: nx=candidate
            else: wy=start+h+12 if top else b+4
        p=self.notch; p.place(w,h,nx,start,panel_visible)
        if panel_visible:
            p.start(w,h)
            p.rounded(14,15,13,13,5,self.theme['accent']); p.text(35,22,'GlassDesk',12,bold=True,anchor='w')
            clock=clock_model.time_text(now,self.cfg['clock_format'],False)
            p.button(w-151,8,80,30,clock,self.toggle_clock,size=10)
            p.button(w-65,8,57,30,'Hide',self.toggle,size=10)
            p.text(18,65,clock_model.date_text(now,self.cfg['date_format']),17,bold=True,anchor='w')
            p.bar(18,100,(w-54)//2,'CPU',self.cpu); p.bar(w//2+8,100,(w-54)//2,'Memory',self.ram)
            p.canvas.create_line(18,135,w-18,135,fill=self.theme['edge'])
            p.text(18,150,'MEDIA CONTROLS',10,self.theme['muted'],anchor='w')
            labels=[('Prev','previous'),('Play','play'),('Next','next'),('Vol -','down'),('Vol +','up')]
            bw=(w-68)//5
            for i,(label,key) in enumerate(labels): p.button(18+i*(bw+8),166,bw,40,label,lambda k=key:self.media(k),selected=key=='play')
            p.canvas.create_line(18,220,w-18,220,fill=self.theme['edge'])
            agent_text=', '.join(self.agents) if self.agents else ('None detected' if self.agent_ready else 'Checking...')
            p.text(18,237,'AGENT PROCESSES',9,self.theme['muted'],anchor='w'); p.text(18,260,agent_text[:25],13,bold=True,anchor='w')
            p.button(w-147,239,65,35,'Setup',self.open_settings); p.button(w-76,239,58,35,'Exit',self.exit)
            status=self.status if now.timestamp()<self.status_until else 'Process detection only  |  Local desktop overlay'
            p.text(18,291,status[:65],9,self.theme['muted'],anchor='w')
        compact=self.cfg['clock_mode']=='compact'
        ch=135 if compact else (441 if self.clock_options else 330)
        # On small displays prefer compact over obscuring the dock or clipping controls.
        bottom=d-(94 if not top and self.cfg['dock'] else 8)
        if wy+ch>bottom and not compact:
            compact=True; ch=135
        wy=max(b+4,min(wy,bottom-ch))
        p=self.widget; p.place(cw,ch,wx,wy,self.cfg['widget']); p.start(cw,ch)
        p.text(16,22,'Date & time',12,bold=True,anchor='w')
        p.button(cw-91,8,49,28,'Full' if compact else 'Mini',lambda:self.clock_change('clock_mode','expanded' if compact else 'compact'),size=9)
        p.button(cw-37,8,28,28,'x',self.toggle_clock,size=10)
        clock=clock_model.time_text(now,self.cfg['clock_format'],self.cfg['clock_seconds'])
        p.text(16,65,clock,29 if len(clock)<=8 else 25,bold=True,anchor='w')
        p.text(16,100,clock_model.date_text(now,self.cfg['date_format']),11,self.theme['muted'],anchor='w')
        if compact: return
        year,month=self.clock_month or (now.year,now.month)
        p.canvas.create_line(16,119,cw-16,119,fill=self.theme['edge'])
        p.button(16,129,30,28,'<',lambda:self.move_month(-1))
        p.button(cw-46,129,30,28,'>',lambda:self.move_month(1))
        p.text(cw/2,143,dt.date(year,month,1).strftime('%B %Y'),12,bold=True)
        days=['S','M','T','W','T','F','S'] if self.cfg['week_sunday'] else ['M','T','W','T','F','S','S']
        step=(cw-32)/7
        for i,day in enumerate(days): p.text(16+(i+.5)*step,173,day,10,self.theme['muted'])
        for r,week in enumerate(clock_model.month_rows(year,month,self.cfg['week_sunday'])):
            for i,day in enumerate(week):
                if not day: continue
                x=16+(i+.5)*step; y=195+r*19; active=(year,month,day)==(now.year,now.month,now.day)
                if active: p.rounded(x-13,y-9,26,18,7,self.theme['selected'])
                p.text(x,y,str(day),10,bold=active)
        p.button(16,309,60,20,'Today',self.today,size=9)
        p.button(cw-101,309,85,20,'Options' if not self.clock_options else 'Hide options',self.toggle_clock_options,size=8)
        if not self.clock_options: return
        p.canvas.create_line(16,339,cw-16,339,fill=self.theme['edge'])
        p.text(16,355,'Time format',10,anchor='w')
        for i,value in enumerate(('12','24')): p.button(cw-123+i*54,343,52,25,value+'h',lambda v=value:self.clock_change('clock_format',v),selected=self.cfg['clock_format']==value,size=10)
        p.text(16,387,'Show seconds',10,anchor='w')
        p.button(cw-69,375,53,25,'On' if self.cfg['clock_seconds'] else 'Off',lambda:self.clock_change('clock_seconds',not self.cfg['clock_seconds']),selected=self.cfg['clock_seconds'],size=10)
        p.text(16,419,'Date & placement',10,anchor='w'); p.button(cw-106,407,90,25,'Settings',self.open_clock_settings,size=10)
    def scaled_icon(self,image,size):
        if size==image.width(): return image
        k=(str(image),size)
        if k not in self.scaled_cache:
            import math
            divisor=math.gcd(size,image.width())
            self.scaled_cache[k]=image.zoom(size//divisor).subsample(image.width()//divisor)
        return self.scaled_cache[k]
    def app_windows(self,path):
        return tracker.matches(self.resolved.get(path,path if path.lower().endswith('.exe') else ''),self.window_list)
    def scan_windows(self):
        if not self.running: return
        if osapi.WINDOWS and not self.window_pending:
            self.window_pending=True
            paths=[i['path'] for i in self.cfg['shortcuts']]; old=dict(self.resolved)
            def work():
                try:
                    missing=[p for p in paths if p not in old]
                    found=tracker.resolve_shortcuts(missing)
                    old.update({p:found.get(p,'') for p in missing})
                    self.window_queue.put(({p:old[p] for p in paths},tracker.enumerate_windows()))
                except Exception: self.window_queue.put((old,[]))
            threading.Thread(target=work,daemon=True).start()
        self.window_timer=self.root.after(1500,self.scan_windows)
    def focus_window(self,window):
        if self.cfg['on_demand'] and self.cfg['dismiss_on_launch']: self.hide_overlay()
        if not tracker.activate(window): self.inform('Windows could not focus this window; check the native taskbar.')
    def click_app(self,path):
        windows=self.app_windows(path)
        if not windows: self.act('custom',path)
        elif len(windows)==1: self.focus_window(windows[0])
        else:
            menu=tk.Menu(self.root,tearoff=False,bg='#20242d',fg='#f6f7fa',activebackground='#42516b',activeforeground='white',font=(FONT,10))
            for w in windows: menu.add_command(label=w.title[:85],command=lambda w=w:self.focus_window(w))
            menu.add_separator(); menu.add_command(label='Open new instance',command=lambda:self.act('custom',path))
            try: menu.tk_popup(self.root.winfo_pointerx(),self.root.winfo_pointery())
            finally: menu.grab_release()
    def tick(self):
        if not self.running: return
        self.cpu,self.ram=self.metrics.read()
        try:
            self.resolved,self.window_list=self.window_queue.get_nowait(); self.window_pending=False
        except queue.Empty: pass
        try:
            while True: self.agents=self.results.get_nowait(); self.agent_ready=True; self.scan_pending=False
        except queue.Empty: pass
        try:
            while True:
                path,data=self.icon_results.get_nowait()
                self.icon_pending.discard(path)
                try: self.icon_cache[path]=tk.PhotoImage(data=data) if data else None
                except tk.TclError: self.icon_cache[path]=None
        except queue.Empty: pass
        self.render(); self.tick_timer=self.root.after(max(50,1000-dt.datetime.now().microsecond//1000),self.tick)
    def scan(self):
        if not self.running: return
        if not self.scan_pending:
            self.scan_pending=True
            threading.Thread(target=lambda:self.results.put(osapi.agent_processes()),daemon=True).start()
        self.scan_timer=self.root.after(6000,self.scan)
    def next_page(self,pages):
        self.dock_page=(self.dock_page+1)%pages; self.render()
    def app_icon(self,path):
        if path not in self.icon_cache and path not in self.icon_pending:
            self.icon_pending.add(path)
            def work():
                try: data=windows_icons.icon_data(path)
                except Exception: data=None
                self.icon_results.put((path,data))
            threading.Thread(target=work,daemon=True).start()
        return self.icon_cache.get(path)
    def pin_menu(self,e,index):
        menu=tk.Menu(self.root,tearoff=False,bg='#20242d',fg='#f6f7fa',activebackground='#42516b',activeforeground='white',font=(FONT,10))
        path=self.cfg['shortcuts'][index]['path']
        for w in self.app_windows(path): menu.add_command(label=w.title[:85],command=lambda w=w:self.focus_window(w))
        menu.add_command(label='Open new instance',command=lambda:self.act('custom',path)); menu.add_separator()
        menu.add_command(label='Move left',command=lambda:self.reorder(index,-1))
        menu.add_command(label='Move right',command=lambda:self.reorder(index,1))
        menu.add_separator(); menu.add_command(label='Unpin from dock',command=lambda:self.unpin(index))
        try: menu.tk_popup(e.x_root,e.y_root)
        finally: menu.grab_release()
    def reorder(self,index,delta):
        app_catalog.move_pin(self.cfg['shortcuts'],index,delta); self.persist(); self.render()
        if self.library_win and self.library_win.winfo_exists(): self.refresh_library()
    def unpin(self,index):
        if 0<=index<len(self.cfg['shortcuts']): del self.cfg['shortcuts'][index]; self.persist(); self.render()
        if self.library_win and self.library_win.winfo_exists(): self.refresh_library()
    def pin(self,item):
        if app_catalog.add_pin(self.cfg['shortcuts'],item):
            self.persist(); self.render(); return True
        return False
    def style(self):
        style=ttk.Style(self.root); style.theme_use('clam')
        style.configure('TFrame',background='#171a21')
        style.configure('TLabel',background='#171a21',foreground='#f3f5fa',font=(FONT,10))
        style.configure('Muted.TLabel',foreground='#a4aebe')
        style.configure('TButton',background='#2b313d',foreground='#f3f5fa',borderwidth=0,padding=(12,8),font=(FONT,10))
        style.map('TButton',background=[('active','#465469'),('disabled','#252932')],foreground=[('disabled','#788394')])
        style.configure('TCheckbutton',background='#171a21',foreground='#edf1f8',padding=3)
        style.map('TCheckbutton',background=[('active','#222832')],foreground=[('disabled','#788394')])
        style.configure('TCombobox',fieldbackground='#2b313d',background='#2b313d',foreground='#f3f5fa',padding=6)
        style.map('TCombobox',fieldbackground=[('readonly','#2b313d')],foreground=[('readonly','#f3f5fa')])
        style.configure('TEntry',fieldbackground='#2b313d',foreground='#f3f5fa',insertcolor='#ffffff',padding=7)
        style.configure('TScale',background='#171a21',troughcolor='#384253')
    def window(self,title):
        self.style(); win=tk.Toplevel(self.root); win.title(title); win.configure(bg='#171a21'); win.attributes('-topmost',False)
        win.resizable(False,False); win.lift(); return win
    def open_library(self):
        if self.library_win and self.library_win.winfo_exists(): self.library_win.lift(); return
        win=self.window('GlassDesk | App library'); self.library_win=win
        frame=ttk.Frame(win,padding=22); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Make it yours',font=(FONT,23,'bold')).pack(anchor='w')
        ttk.Label(frame,text='Pin your favorite apps for one-click access.',style='Muted.TLabel').pack(anchor='w',pady=(2,15))
        query=tk.StringVar(); entry=ttk.Entry(frame,textvariable=query,width=46); entry.pack(fill='x',pady=(0,8))
        columns=ttk.Frame(frame); columns.pack(fill='both')
        left=ttk.Frame(columns); left.pack(side='left',fill='both',padx=(0,12))
        right=ttk.Frame(columns); right.pack(side='left',fill='both')
        ttk.Label(left,text='Installed apps & Store apps').pack(anchor='w',pady=(0,5))
        ttk.Label(right,text='Pinned to your dock').pack(anchor='w',pady=(0,5))
        def make_list(parent):
            box=tk.Listbox(parent,height=10,width=30,bg='#252a34',fg='#f3f5fa',selectbackground='#516988',selectforeground='white',highlightthickness=0,bd=0,exportselection=False,font=(FONT,10))
            box.pack(fill='both'); return box
        available=make_list(left); pinned=make_list(right)
        self.catalog=[]; filtered=[]
        status=tk.StringVar(value='Scanning Start menu, Store apps and desktop shortcuts...')
        def refresh(*_):
            filtered[:]=app_catalog.search(self.catalog,query.get()); available.delete(0,'end'); pinned.delete(0,'end')
            for item in filtered: available.insert('end',item['name'])
            for item in self.cfg['shortcuts']: pinned.insert('end',item['name'])
        self.refresh_library=refresh; query.trace_add('write',refresh)
        def add_item(item):
            try: status.set('Pinned '+item['name'] if self.pin(item) else 'Already pinned'); refresh()
            except ValueError as exc: status.set(str(exc))
        def add_selected():
            if available.curselection(): add_item(filtered[available.curselection()[0]])
        def browse():
            path=filedialog.askopenfilename(parent=win,title='Choose an app or shortcut',filetypes=[('Programs and shortcuts','*.exe *.lnk *.url'),('All files','*.*')])
            if path: add_item({'name':Path(path).stem,'path':path})
        def add_link():
            path=simpledialog.askstring('Pin a link','Paste a website or Microsoft Store listing URL:',parent=win)
            if not path: return
            path=path.strip()
            if not app_catalog.is_web_link(path): status.set('Use an http/https link or a Microsoft Store listing link.'); return
            name=simpledialog.askstring('Pin a link','Name for this shortcut:',parent=win)
            if name and name.strip(): add_item({'name':name.strip(),'path':path})
        def remove():
            if pinned.curselection(): self.unpin(pinned.curselection()[0])
        def move(delta):
            if pinned.curselection():
                index=pinned.curselection()[0]; self.reorder(index,delta); pinned.selection_set(max(0,min(len(self.cfg['shortcuts'])-1,index+delta)))
        ttk.Button(left,text='Pin selected',command=add_selected).pack(fill='x',pady=(9,3)); ttk.Button(left,text='Browse for app...',command=browse).pack(fill='x'); ttk.Button(left,text='Pin website / Store link...',command=add_link).pack(fill='x',pady=(3,0))
        buttons=ttk.Frame(right); buttons.pack(fill='x',pady=(9,3))
        ttk.Button(buttons,text='Up',command=lambda:move(-1)).pack(side='left',expand=True,fill='x'); ttk.Button(buttons,text='Down',command=lambda:move(1)).pack(side='left',expand=True,fill='x')
        ttk.Button(right,text='Unpin selected',command=remove).pack(fill='x')
        available.bind('<Double-Button-1>',lambda e:add_selected()); ttk.Label(frame,textvariable=status,style='Muted.TLabel',wraplength=510).pack(anchor='w',pady=(12,4))
        ttk.Button(frame,text='Done',command=win.destroy).pack(anchor='e'); refresh(); entry.focus_set()
        result=queue.Queue()
        threading.Thread(target=lambda:result.put(app_catalog.discover()),daemon=True).start()
        def poll():
            if not win.winfo_exists(): return
            try: self.catalog=result.get_nowait()
            except queue.Empty: self.library_timer=self.root.after(150,poll); return
            refresh(); status.set(f'{len(self.catalog)} apps and shortcuts found. Browse or pin a link if missing.')
        self.library_timer=self.root.after(150,poll)
    def open_settings(self):
        if self.settings_win and self.settings_win.winfo_exists(): self.settings_win.lift(); return
        win=self.window('GlassDesk | Settings'); self.settings_win=win
        frame=ttk.Frame(win,padding=24); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='GlassDesk',font=(FONT,24,'bold')).pack(anchor='w')
        ttk.Label(frame,text='Your desktop, your rules.   /   v0.7',style='Muted.TLabel').pack(anchor='w',pady=(0,18))
        ttk.Label(frame,text='APPEARANCE',style='Muted.TLabel').pack(anchor='w')
        theme=tk.StringVar(value=self.cfg['theme']); combo=ttk.Combobox(frame,textvariable=theme,values=list(config.THEMES),state='readonly'); combo.pack(fill='x',pady=5)
        def change_theme(e=None): self.cfg['theme']=theme.get(); self.render(); self.persist()
        combo.bind('<<ComboboxSelected>>',change_theme)
        opacity=tk.IntVar(value=self.cfg['opacity'])
        ttk.Label(frame,text='Glass transparency (whole window)').pack(anchor='w',pady=(8,0))
        def alpha(v): self.cfg['opacity']=round(float(v)); self.render()
        scale=ttk.Scale(frame,from_=80,to=100,variable=opacity,command=alpha); scale.pack(fill='x'); scale.bind('<ButtonRelease-1>',lambda e:self.persist())
        ttk.Separator(frame).pack(fill='x',pady=12)
        ttk.Label(frame,text='DOCK & WIDGETS',style='Muted.TLabel').pack(anchor='w')
        position=tk.StringVar(value=self.cfg['dock_position']); self.position_var=position
        position_box=ttk.Combobox(frame,textvariable=position,values=['top','bottom'],state='readonly'); position_box.pack(fill='x',pady=5)
        def move(e=None): self.cfg['dock_position']=position.get(); self.render(); self.persist()
        position_box.bind('<<ComboboxSelected>>',move)
        vars={k:tk.BooleanVar(value=self.cfg[k]) for k in ('dock','notch','widget','topmost','builtins','magnification','on_demand','win_tap','dismiss_on_launch')}
        def changed(key):
            self.cfg[key]=vars[key].get()
            if key=='win_tap': self.hotkeys.enabled=self.cfg[key] and self.allow_win_key
            if not self.cfg['dock'] and not self.cfg['notch']:
                other='notch' if key=='dock' else 'dock'; self.cfg[other]=True; vars[other].set(True)
            self.render(); self.persist()
        for k,label in [('dock','Floating dock'),('notch','GlassDesk control panel'),('widget','Desktop calendar'),('topmost','Keep dock and notch above apps'),('builtins','Show default Web, Files and Terminal'),('magnification','Animate dock icons on hover'),('on_demand','On-demand mode (hide over other apps)'),('win_tap','Windows key tap toggles GlassDesk (experimental)'),('dismiss_on_launch','Hide after opening an app')]:
            ttk.Checkbutton(frame,text=label,variable=vars[k],command=lambda k=k:changed(k),state='disabled' if k=='win_tap' and not self.allow_win_key else 'normal').pack(anchor='w')
        hide=tk.BooleanVar(value=self.taskbar_original is not None)
        def change_hide():
            if not self.set_taskbar_hidden(hide.get()):
                hide.set(self.taskbar_original is not None); messagebox.showwarning('GlassDesk',self.taskbar_error,parent=win)
            self.render()
        ttk.Checkbutton(frame,text='Auto-hide Windows taskbar (this session)',variable=hide,command=change_hide,state='normal' if osapi.WINDOWS else 'disabled').pack(anchor='w')
        ttk.Label(frame,text='Clear glass style: single surface; native blur disabled to avoid rendering artifacts.',style='Muted.TLabel',wraplength=360).pack(anchor='w',pady=(6,0))
        ttk.Separator(frame).pack(fill='x',pady=8)
        ttk.Button(frame,text='Date & time preferences',command=self.open_clock_settings).pack(fill='x',pady=(0,6))
        ttk.Button(frame,text='Manage pinned apps  +',command=self.open_library).pack(fill='x')
        ttk.Label(frame,text='GlassDesk dock icon toggles only the control panel. Win tap, Ctrl+Alt+G or dock Hide dismisses the overlay. Taskbar auto-hide is restored on normal exit.',style='Muted.TLabel',wraplength=340).pack(anchor='w',pady=(12,8))
        row=ttk.Frame(frame); row.pack(fill='x'); ttk.Button(row,text='Done',command=lambda:(self.persist(),win.destroy())).pack(side='left'); ttk.Button(row,text='Exit GlassDesk',command=self.exit).pack(side='right')
        win.protocol('WM_DELETE_WINDOW',lambda:(self.persist(),win.destroy()))
    def open_clock_settings(self):
        if self.clock_settings_win and self.clock_settings_win.winfo_exists(): self.clock_settings_win.lift(); return
        win=self.window('GlassDesk | Date & time'); self.clock_settings_win=win
        frame=ttk.Frame(win,padding=22); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Date & time',font=(FONT,22,'bold')).pack(anchor='w')
        ttk.Label(frame,text='Uses your Windows local time. Display changes only.',style='Muted.TLabel').pack(anchor='w',pady=(2,12))
        for key,label,values in [('clock_format','Time format',('12','24')),('date_format','Date format',('full','short','iso')),('clock_mode','Widget size',('compact','expanded')),('clock_side','Widget position',('left','right'))]:
            row=ttk.Frame(frame); row.pack(fill='x',pady=4)
            ttk.Label(row,text=label).pack(side='left')
            var=tk.StringVar(value=self.cfg[key]); box=ttk.Combobox(row,textvariable=var,values=values,state='readonly',width=14); box.pack(side='right')
            box.bind('<<ComboboxSelected>>',lambda e,k=key,v=var:self.clock_change(k,v.get()))
        for key,label in [('clock_seconds','Show seconds'),('week_sunday','Start week on Sunday'),('clock_topmost','Keep clock above apps'),('widget','Show date & time widget')]:
            var=tk.BooleanVar(value=self.cfg[key]); ttk.Checkbutton(frame,text=label,variable=var,command=lambda k=key,v=var:self.clock_change(k,v.get())).pack(anchor='w')
        ttk.Button(frame,text='Done',command=win.destroy).pack(fill='x',pady=(14,0))
    def exit(self):
        if not self.running: return
        if not self.restore_taskbar():
            messagebox.showwarning('GlassDesk', 'Taskbar restoration failed. Open Windows Taskbar settings to restore it manually. '+self.taskbar_error,parent=self.root)
        self.running=False; self.hotkeys.close()
        for name in ('tick_timer','scan_timer','window_timer','library_timer','hotkey_timer'):
            token=getattr(self,name,None)
            if token:
                try: self.root.after_cancel(token)
                except tk.TclError: pass
        for panel in (self.dock,self.notch,self.widget,self.handle):
            if panel.anim_id:
                try: panel.win.after_cancel(panel.anim_id)
                except tk.TclError: pass
            panel.acrylic.close()
        self.root.destroy()

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--config',type=Path); parser.add_argument('--no-win-key',action='store_true'); args=parser.parse_args()
    osapi.enable_dpi_awareness(); root=tk.Tk(); app=GlassDesk(root,args.config,allow_win_key=not args.no_win_key)
    try: root.mainloop()
    finally: app.restore_taskbar()

if __name__=='__main__': main()
