"""Discover launchable shortcuts without modifying Windows or starting apps."""
import os
import json
import re
import subprocess
import platform
from urllib.parse import urlsplit
from pathlib import Path

MAX_PINS = 24

def path_key(path):
    return os.path.normcase(os.path.normpath(path)).casefold()

APP_PREFIX = 'shell:AppsFolder\\'

def is_app_id(path):
    return path.casefold().startswith(APP_PREFIX.casefold()) and bool(re.fullmatch(r'[A-Za-z0-9_.!+{}-]+',path[len(APP_PREFIX):]))

def is_web_link(path):
    try:
        url=urlsplit(path)
        return (url.scheme in ('https','http') and bool(url.hostname) and not any(ord(c)<32 or c.isspace() for c in path)) or (url.scheme=='ms-windows-store' and url.netloc in ('pdp','search') and not any(ord(c)<32 or c.isspace() for c in path))
    except ValueError: return False

def start_apps_from_json(data):
    try: rows=json.loads(data)
    except (ValueError,TypeError): return []
    if isinstance(rows,dict): rows=[rows]
    if not isinstance(rows,list): return []
    items=[]
    for row in rows:
        if not isinstance(row,dict): continue
        name,appid=row.get('Name'),row.get('AppID')
        if isinstance(name,str) and name.strip() and isinstance(appid,str):
            path=APP_PREFIX+appid
            if is_app_id(path): items.append({'name':name.strip(),'path':path})
    return items

def start_apps():
    if platform.system()!='Windows': return []
    script="[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    try:
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,timeout=12,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
        return start_apps_from_json(result.stdout.decode('utf-8-sig'))
    except (OSError,ValueError,subprocess.SubprocessError): return []

def discover(roots=None):
    include_start=roots is None
    if roots is None:
        roots = [Path(os.environ[k]) / 'Microsoft/Windows/Start Menu/Programs'
                 for k in ('APPDATA', 'PROGRAMDATA') if os.environ.get(k)]
        roots += [Path.home() / 'Desktop']
        if os.environ.get('PUBLIC'): roots.append(Path(os.environ['PUBLIC']) / 'Desktop')
    items = {}
    for root in roots:
        try:
            for p in (p for p in Path(root).rglob('*') if p.suffix.casefold() in ('.lnk','.url')):
                if p.is_file() and not p.stem.lower().startswith(('uninstall','readme')):
                    items.setdefault(path_key(str(p)), {'name':p.stem, 'path':str(p)})
        except OSError:
            continue
    if include_start:
        existing={i['name'].casefold() for i in items.values()}
        for item in start_apps():
            # Retain packaged app IDs even if a traditional shortcut shares its name.
            if '!' in item['path'] or item['name'].casefold() not in existing:
                items.setdefault(path_key(item['path']),item)
    return sorted(items.values(), key=lambda x:(x['name'].casefold(),x['path'].casefold()))

def search(items, query):
    words=query.casefold().split()
    return [i for i in items if all(w in i['name'].casefold() for w in words)]

def add_pin(pins, item):
    if any(path_key(i['path']) == path_key(item['path']) for i in pins): return False
    if len(pins) >= MAX_PINS: raise ValueError(f'You can pin up to {MAX_PINS} apps.')
    pins.append({'name':item['name'].strip()[:60], 'path':item['path']}); return True

def move_pin(pins, index, delta):
    new=index+delta
    if 0<=index<len(pins) and 0<=new<len(pins):
        pins[index],pins[new]=pins[new],pins[index]; return new
    return index
