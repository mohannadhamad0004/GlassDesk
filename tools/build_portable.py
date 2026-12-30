"""Build a local x64 Windows ZIP using the current CPython installation."""

import argparse
import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VERSION = "1.1"
V3_VERSIONS = ("3.0", "3.2", "3.2.1", "3.2.2", "3.3.0", "3.4.0", "3.5.0", "3.5.1")
VERSIONS = ("0.8", "0.9", "1.0", "1.1", *V3_VERSIONS)
EXCLUDED = {"site-packages", "__pycache__", "test", "tests", "idlelib", "turtledemo", "ensurepip"}
RUNTIME_PATHS = ".\nDLLs\nLib\nLib/site-packages\n../src\n"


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
               "1.1": ["/define:GLASSDESK11"], "3.0": ["/define:GLASSDESK30"],
               "3.2": ["/define:GLASSDESK32"], "3.2.1": ["/define:GLASSDESK321"],
               "3.2.2": ["/define:GLASSDESK322"], "3.3.0": ["/define:GLASSDESK330"],
               "3.4.0": ["/define:GLASSDESK340"], "3.5.0": ["/define:GLASSDESK350"],
               "3.5.1": ["/define:GLASSDESK351"]}
    subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                    "/reference:System.Windows.Forms.dll", f"/win32icon:{ROOT / 'src/assets/glassdesk.ico'}", *defines.get(version, []), f"/out:{output}",
                    str(ROOT / "tools/PortableLauncher.cs")], check=True)


def install_dependencies(target):
    subprocess.run([
        sys.executable, "-m", "pip", "--isolated", "install", "--disable-pip-version-check",
        "--ignore-installed", "--only-binary=:all:", "--no-compile", "--target", str(target),
        "-r", str(ROOT / "requirements.txt"),
    ], check=True)


def scan_imports(source):
    """Run each import statement in the staged Python, including deferred imports."""
    failures = []
    for path in sorted(source.rglob("*.py")):
        relative = path.relative_to(source)
        package = ".".join(relative.parent.parts)
        for node in ast.walk(ast.parse(path.read_bytes(), filename=str(relative))):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            statement = ast.Module(body=[node], type_ignores=[])
            try:
                exec(compile(statement, str(relative), "exec"), {"__package__": package})
            except Exception as error:
                failures.append(f"{relative}:{node.lineno}: {type(error).__name__}: {error}")
    if failures:
        raise SystemExit("Unresolved portable imports:\n" + "\n".join(failures))


def stage_file(item, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(item, target)


def default_output(version):
    if version in V3_VERSIONS:
        return ROOT / "dist" / f"GlassDesk-v{version}-portable.zip"
    return Path(f"GlassDesk-v{version}-Portable-x64.zip")


def package(out, source, version=DEFAULT_VERSION):
    tag = f"GlassDesk-v{version}"
    runtime = Path(sys.base_prefix)
    if sysconfig.get_platform() != "win-amd64":
        raise SystemExit("Build on Windows x64 with full CPython and Tcl/Tk.")
    if not (runtime / "tcl").is_dir() or not (runtime / "DLLs/_tkinter.pyd").is_file():
        raise SystemExit("CPython's Tcl/Tk component is required for packaging.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode("utf-8").split("\0")
    # Include new sources before their first commit, so a build can be tried first.
    files += subprocess.check_output(["git", "ls-files", "-z", "--others", "--exclude-standard", "--",
                                      "src", "contracts"], cwd=ROOT).decode("utf-8").split("\0")
    files = [file for file in files if file and (ROOT / file).is_file() and "__pycache__" not in file and not file.endswith(".pyc")]
    dirty = subprocess.check_output(["git", "diff", "HEAD", "--name-only"], cwd=ROOT, text=True)
    source_id = f"{commit} (working-tree build)" if dirty.strip() else commit
    docs = ("README-v08.md", "Restore-Taskbar-Settings.cmd")
    if version in ("0.9", "1.0", "1.1", *V3_VERSIONS):
        docs += ("README-v09.md", "Start-GlassDesk-v09-Safe.cmd", "Restore-GlassDesk-Taskbar.cmd")
    if version == "1.0":
        docs += ("README-v10.md", "Start-GlassDesk-v10-Safe.cmd")
    if version in ("1.1", *V3_VERSIONS):
        docs += ("README-v11.md", "Start-GlassDesk-v11-Safe.cmd")
    if version in ("3.4.0", "3.5.0", "3.5.1"):
        docs += (f"docs/release-v{version}.md",)
    with TemporaryDirectory(prefix="GlassDeskBuild-") as temp:
        staging = Path(temp) / tag
        staged_runtime = staging / "runtime"
        staged_runtime.mkdir(parents=True)
        compile_launcher(staging / "GlassDesk.exe", version)
        for item in runtime_files(runtime):
            stage_file(item, staged_runtime / item.relative_to(runtime))
        # Both hosts, including the Settings child, resolve imports only inside the extract.
        for host in ("python", "pythonw"):
            (staged_runtime / f"{host}._pth").write_text(RUNTIME_PATHS, encoding="ascii")
        install_dependencies(staged_runtime / "Lib/site-packages")
        for file in files:
            if file.startswith(("src/", "contracts/")) or file in docs:
                stage_file(ROOT / file, staging / file)
        if version in V3_VERSIONS:
            subprocess.run([
                str(staged_runtime / "python.exe"), "-B", "-c",
                "import runpy, sys; from pathlib import Path; "
                "runpy.run_path(sys.argv[1])['scan_imports'](Path(sys.argv[2]))",
                str(Path(__file__).resolve()), str(staging / "src"),
            ], cwd=temp, check=True)
        (staging / "BUILD.txt").write_text(f"Source: {source_id}\nCPython: {sys.version}\n",
                                           encoding="utf-8")
        if out == default_output(version):
            out.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(out, "x", compression=ZIP_DEFLATED, compresslevel=6) as bundle:
            for item in sorted(staging.rglob("*")):
                if item.is_file() and item.suffix != ".pyc" and "__pycache__" not in item.parts:
                    bundle.write(item, item.relative_to(staging.parent).as_posix())
        if source:
            with ZipFile(source, "x", compression=ZIP_DEFLATED, compresslevel=6) as archive:
                for file in files:
                    archive.write(ROOT / file, f"{tag}-source/{file}")
                archive.writestr(f"{tag}-source/BUILD.txt", f"Source: {source_id}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", help="Override the version's default ZIP path")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--version", choices=VERSIONS, default=DEFAULT_VERSION)
    args = parser.parse_args()
    output = args.output or default_output(args.version)
    package(output, args.source, args.version)
