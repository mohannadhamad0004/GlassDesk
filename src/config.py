import json
import os
from pathlib import Path
from app_catalog import MAX_PINS, path_key

DEFAULT = {'version':7,'theme':'Midnight','dock':True,'notch':True,'widget':True,'topmost':True,'opacity':100,'dock_position':'top','shortcuts':[], 'builtins':True, 'acrylic':False, 'magnification':True, 'clock_format':'24','clock_seconds':False,'date_format':'full','clock_mode':'expanded','clock_side':'right','clock_topmost':False,'week_sunday':False,'on_demand':True,'win_tap':True,'dismiss_on_launch':True}
THEMES = {
    'Midnight': {'panel':'#14213b','edge':'#526485','tile':'#263654','text':'#f5f7ff','muted':'#bac7df','accent':'#a8b9ff','selected':'#4a55a4','track':'#354563','memory':'#75d8ef'},
    'Ocean': {'panel':'#122a36','edge':'#4b6978','tile':'#25414e','text':'#f0fbff','muted':'#b0c9d4','accent':'#8ce3db','selected':'#28655f','track':'#355463','memory':'#85d9ff'},
    'Violet': {'panel':'#241e39','edge':'#695a86','tile':'#392f50','text':'#faf7ff','muted':'#cbbfdf','accent':'#d2b8ff','selected':'#6548a0','track':'#493c64','memory':'#9bd9f5'},
}

def config_path():
    base = Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'.config')))
    return base/'GlassDesk'/'settings.json'

def normalize(raw):
    raw = raw if isinstance(raw,dict) else {}
    cfg = DEFAULT.copy(); cfg['shortcuts'] = []
    if raw.get('theme') in THEMES: cfg['theme']=raw['theme']
    for key in ('dock','notch','widget','topmost','builtins','magnification','clock_seconds','clock_topmost','week_sunday','on_demand','win_tap','dismiss_on_launch'):
        if isinstance(raw.get(key),bool): cfg[key]=raw[key]
    if raw.get('dock_position') in ('top','bottom'): cfg['dock_position']=raw['dock_position']
    if type(raw.get('opacity')) is int: cfg['opacity']=max(80,min(100,raw['opacity']))
    if raw.get('version') not in (5,6,7): cfg['opacity']=100
    for key, choices in {'clock_format':('12','24'),'date_format':('full','short','iso'),'clock_mode':('compact','expanded'),'clock_side':('left','right')}.items():
        if raw.get(key) in choices: cfg[key]=raw[key]
    if isinstance(raw.get('shortcuts'),list):
        for item in raw['shortcuts']:
            if isinstance(item,dict) and isinstance(item.get('name'),str) and isinstance(item.get('path'),str) and item['name'].strip() and item['path']:
                if len(cfg['shortcuts']) >= MAX_PINS: break
                if not any(path_key(p['path']) == path_key(item['path']) for p in cfg['shortcuts']):
                    cfg['shortcuts'].append({'name':item['name'].strip()[:60],'path':item['path']})
    if not cfg['dock'] and not cfg['notch']: cfg['notch']=True
    return cfg

def load(path=None):
    path = Path(path or config_path())
    try: return normalize(json.loads(path.read_text(encoding='utf-8')))
    except (OSError, ValueError): return normalize({})

def save(cfg,path=None):
    path=Path(path or config_path()); path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(normalize(cfg),indent=2),encoding='utf-8'); temp.replace(path)
