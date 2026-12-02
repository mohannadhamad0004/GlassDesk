"""Build a local x64 Windows ZIP using the current CPython installation."""

import argparse
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {"site-packages", "__pycache__", "test", "tests", "idlelib", "turtledemo", "ensurepip"}


def runtime_files(runtime):
    for item in sorted(runtime.iterdir()):
        if item.name in ("python.exe", "pythonw.exe", "LICENSE.txt") or item.suffix == ".dll":
            yield item
    for directory in ("Lib", "DLLs", "tcl"):
        for item in sorted((runtime / directory).rglob("*")):
            relative = item.relative_to(runtime)
            if item.is_file() and not EXCLUDED.intersection(relative.parts) and item.suffix not in (".pyc", ".lib"):
                yield item


def compile_launcher(output, version):
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    defines = {"0.9": ["/define:GLASSDESK09"], "1.0": ["/define:GLASSDESK10"],
               "1.1": ["/define:GLASSDESK11"]}
    subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                    "/reference:System.Windows.Forms.dll", *defines.get(version, []), f"/out:{output}",
                    str(ROOT / "tools/PortableLauncher.cs")], check=True)


def package(out, source, version="0.8"):
    tag = f"GlassDesk-v{version}"
    runtime = Path(sys.base_prefix)
    if sys.platform != "win32" or platform.machine().upper() not in ("AMD64", "X86_64"):
        raise SystemExit("Build on Windows x64 with full CPython and Tcl/Tk.")
    if not (runtime / "tcl").is_dir() or not (runtime / "DLLs/_tkinter.pyd").is_file():
        raise SystemExit("CPython's Tcl/Tk component is required for packaging.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf-8").split("\0")
    files = [file for file in files if file and "__pycache__" not in file and not file.endswith(".pyc")]
    dirty = subprocess.check_output(["git", "diff", "HEAD", "--name-only", "--", *files], cwd=ROOT, text=True)
    source_id = f"{commit} (working-tree build)" if dirty.strip() else commit
    docs = ("README-v08.md", "Restore-Taskbar-Settings.cmd")
    if version in ("0.9", "1.0", "1.1"):
        docs += ("README-v09.md", "Start-GlassDesk-v09-Safe.cmd", "Restore-GlassDesk-Taskbar.cmd")
    if version == "1.0":
        docs += ("README-v10.md", "Start-GlassDesk-v10-Safe.cmd")
    if version == "1.1":
        docs += ("README-v11.md", "Start-GlassDesk-v11-Safe.cmd")
    with TemporaryDirectory(prefix="GlassDeskBuild-") as temp:
        launcher = Path(temp) / "GlassDesk.exe"
        compile_launcher(launcher, version)
        with ZipFile(out, "x", compression=ZIP_DEFLATED, compresslevel=6) as bundle:
            bundle.write(launcher, f"{tag}/GlassDesk.exe")
            for item in runtime_files(runtime):
                bundle.write(item, f"{tag}/runtime/{item.relative_to(runtime).as_posix()}")
            for file in files:
                if file.startswith("src/") or file in docs:
                    bundle.write(ROOT / file, f"{tag}/{file}")
            bundle.writestr(f"{tag}/BUILD.txt", f"Source: {source_id}\nCPython: {sys.version}\n")
        if source:
            with ZipFile(source, "x", compression=ZIP_DEFLATED, compresslevel=6) as archive:
                for file in files:
                    archive.write(ROOT / file, f"{tag}-source/{file}")
                archive.writestr(f"{tag}-source/BUILD.txt", f"Source: {source_id}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--version", choices=("0.8", "0.9", "1.0", "1.1"), default="0.8")
    args = parser.parse_args()
    package(args.output, args.source, args.version)
