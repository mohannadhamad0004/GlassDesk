"""Offline review-only repack. Usage: python tools/package_studio_review.py donor.zip NEW_DIRECTORY."""
import hashlib
from pathlib import Path
import sys
from zipfile import ZipFile,ZIP_DEFLATED

BASE="8a14e86319476ce1ac1b661038139488eedf5201e802236fc48132307d745e09"
COMMIT="b4650a910a231e57c5ab2cb2cc31d4f31b86f202"
ROOT=Path(__file__).resolve().parents[1]
TAG="GlassDesk-Review"
PREVIEW=b'@echo off\r\nsetlocal\r\nstart "GlassDesk Studio" "%~dp0runtime\\pythonw.exe" -B "%~dp0src\\studio_hub.py"\r\n'
NOTES="""GlassDesk Studio review

Extract this entire folder. Double-click Open Studio Preview.cmd.
This opens the isolated controls only. Settings are saved inside ReviewProfile here.
Review changes to Windows controls or the clipboard are real if you explicitly invoke them.

GlassDesk.exe is the complete desktop edition, using the standard profile and shell integration.
Do not start it alongside an existing installation. No live replacement has been performed.
Before a later approved swap, back up the profile and shelf, exit Studio from its tray menu,
check taskbar recovery, and launch only one desktop. Keep the old installation for rollback.
Existing profiles keep the Original material until you opt in via Dock & Island.
The old launcher still reports 3.4.0. This is an unpublished working-tree review.
"""
def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def files():
    for directory in ("src","contracts","tools","tests"):
        for path in sorted((ROOT/directory).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix not in (".pyc",".log"):
                yield path
    for pat in ("requirements*.txt","README*.md","*.cmd","AGENTS.md","docs/release-v3.4.0.md"):
        yield from ROOT.glob(pat)

def main(donor,out):
    if digest(donor)!=BASE:
        raise ValueError("Unexpected runtime donor hash")
    out.mkdir(parents=True,exist_ok=False)
    source=out/"GlassDesk-Review-source.zip"
    package=out/"GlassDesk-Review-Windows-x64.zip"
    listing=[]
    with ZipFile(donor) as base, ZipFile(package,"x",ZIP_DEFLATED,compresslevel=2) as dest, ZipFile(source,"x",ZIP_DEFLATED) as src:
        for entry in base.infolist():
            name=entry.filename.split("/",1)[-1]
            if name.startswith("runtime/") or name=="GlassDesk.exe" or name.startswith("Restore-"):
                dest.writestr(TAG+"/"+name,base.read(entry))
        for path in files():
            name=path.relative_to(ROOT).as_posix()
            src.write(path,TAG+"-source/"+name)
            if name.startswith(("src/","contracts/","docs/")) or name.startswith("README-"):
                dest.write(path,TAG+"/"+name)
            if name.startswith("src/"):
                original="GlassDesk-v3.4.0/"+name
                if original not in base.namelist() or base.read(original)!=path.read_bytes():
                    listing.append(digest(path)+"  "+name)
        manifest="Prepared from "+COMMIT+" with uncommitted Studio review changes.\nRuntime donor SHA-256 "+BASE+"\nChanged or added source files\n"+"\n".join(listing)+"\n"
        src.writestr(TAG+"-source/BUILD.txt",manifest)
        dest.writestr(TAG+"/BUILD.txt",manifest)
        dest.writestr(TAG+"/Open Studio Preview.cmd",PREVIEW)
        dest.writestr(TAG+"/READ FIRST.txt",NOTES)
    (out/"SHA256.txt").write_text("".join(digest(p)+"  "+p.name+"\n" for p in (package,source)),encoding="utf-8")
    print(manifest,flush=True)

if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
