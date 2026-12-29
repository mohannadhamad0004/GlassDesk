"""Install this checkout beside the published GlassDesk and switch to it, or switch back.

    python tools/try_build.py            install 3.5.0 from this checkout and start it
    python tools/try_build.py --check    only run the checks
    python tools/try_build.py --back     return to 3.4.0 with the settings it had

The published copy is never changed. Its runtime is copied, so nothing is downloaded.
Progress is written to try-build.log in this checkout.
"""

import argparse
import ctypes
from ctypes import wintypes as W
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
LOCAL = Path(os.environ["LOCALAPPDATA"])
PROGRAMS, PROFILE = LOCAL / "Programs", LOCAL / "GlassDesk"
OLD, NEW = PROGRAMS / "GlassDesk-v3.4.0", PROGRAMS / "GlassDesk-v3.5.0"
BACKUP = LOCAL / "GlassDesk-before-3.5"
SETTINGS = "settings-v09.json"
CHECKS = ("test_media_scrub", "test_v35", "test_open_apps", "test_desktop_polish", "test_liquid_optics", "test_studio_review", "test_toggles", "test_island",
          "test_island_host", "test_island_edge", "test_dock", "test_dock_items", "test_dock_stacks",
          "test_dock_stacks_icon", "test_dock_on_glass", "test_icons", "test_icon_alpha", "test_search",
          "test_search_memory", "test_media", "test_glass_core", "test_v08_settings", "test_v09", "test_theme",
          "test_theme_widgets", "test_theme_surfaces", "test_widget_battery", "test_widget_calendar",
          "test_widget_clock", "test_widget_controls", "test_widget_date", "test_widget_drag", "test_widget_music",
          "test_widget_network", "test_widget_performance", "test_wifi", "test_bluetooth_panel",
          "test_shelf", "test_clock_open_motion", "test_open_warm")
LOG = ROOT / "try-build.log"


def say(message):
    line = f"{datetime.now():%H:%M:%S}  {message}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(line + "\n")


def overlay():
    user = ctypes.WinDLL("user32")
    user.FindWindowW.restype, user.FindWindowW.argtypes = W.HWND, (W.LPCWSTR, W.LPCWSTR)
    return user, user.FindWindowW(None, "GlassDesk Recovery")


def close_running():
    """Use GlassDesk's own exit action, so it restores the Windows taskbar first."""
    user, hwnd = overlay()
    if not hwnd:
        say("GlassDesk is not running")
        return
    user.RegisterWindowMessageW.restype, user.RegisterWindowMessageW.argtypes = W.UINT, (W.LPCWSTR,)
    user.PostMessageW.argtypes = (W.HWND, W.UINT, W.WPARAM, W.LPARAM)
    user.PostMessageW(hwnd, user.RegisterWindowMessageW("GlassDesk.SettingsAction"), 2, 0)
    for _ in range(100):
        time.sleep(.15)
        if not overlay()[1]:
            say("Closed the running GlassDesk")
            time.sleep(1.5)
            return
    raise SystemExit("GlassDesk did not close. Exit it from its tray icon and run this again.")


def start(folder):
    subprocess.Popen([str(folder / "GlassDesk.exe")], cwd=str(Path.home()),
                     creationflags=0x00000008 | 0x00000200, close_fds=True)
    for _ in range(80):
        time.sleep(.25)
        if overlay()[1]:
            say(f"Started {folder.name}")
            return True
    say(f"{folder.name} did not show its window within 20 seconds")
    return False


def compile_launcher(output):
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                    "/reference:System.Windows.Forms.dll", f"/win32icon:{ROOT / 'src/assets/glassdesk.ico'}",
                    "/define:GLASSDESK350", f"/out:{output}", str(ROOT / "tools/PortableLauncher.cs")],
                   check=True, creationflags=0x08000000)


def install():
    if not (OLD / "runtime/pythonw.exe").is_file():
        raise SystemExit(f"The published copy was not found in {OLD}")
    NEW.mkdir(parents=True, exist_ok=True)
    if not (NEW / "runtime/pythonw.exe").is_file():
        say("Copying the runtime from 3.4.0")
        shutil.copytree(OLD / "runtime", NEW / "runtime", dirs_exist_ok=True)
    for name in ("src", "contracts"):
        shutil.rmtree(NEW / name, ignore_errors=True)
        shutil.copytree(ROOT / name, NEW / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in ("Restore-GlassDesk-Taskbar.cmd", "Restore-Taskbar-Settings.cmd", "Start-GlassDesk-v11-Safe.cmd"):
        shutil.copy2(ROOT / name, NEW / name)
    compile_launcher(NEW / "GlassDesk.exe")
    say(f"Installed in {NEW}")


def check():
    """Run the desktop checks with the installed runtime. They use hidden windows."""
    python = [str((NEW if (NEW / "runtime/python.exe").is_file() else OLD) / "runtime/python.exe")]
    try:
        # A development Python also has Pillow, which some of the checks need.
        subprocess.run(["py", "-3", "-c", "import PIL, PySide6, winrt.windows.ui.composition"], check=True,
                       capture_output=True, timeout=30, creationflags=0x08000000)
        python = ["py", "-3"]
    except (OSError, subprocess.SubprocessError):
        pass
    environment = {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, (ROOT / "src", ROOT / "tests")))}
    failed = []
    report = ROOT / "try-build-checks.txt"
    with report.open("w", encoding="utf-8") as output:
        for name in CHECKS:
            code = ("import sys, unittest; sys.path[:0] = [r'%s', r'%s', r'%s']; "
                    "unittest.main(module='%s', argv=['x'], verbosity=1)" % (ROOT / "src", ROOT / "tests", ROOT, name))
            try:
                result = subprocess.run([*python, "-B", "-c", code], cwd=ROOT, env=environment, capture_output=True, text=True,
                                        encoding="utf-8", errors="replace", timeout=180, creationflags=0x08000000)
                text, bad = result.stderr[-9000:], result.returncode != 0
            except subprocess.TimeoutExpired:
                text, bad = "timed out", True
            output.write(f"\n===== {name} {'FAILED' if bad else 'ok'}\n{text}\n")
            output.flush()
            if bad:
                failed.append(name)
    say(f"Checks ran with {python[0]}")
    for log in (PROFILE / "settings-v09.render.log",):
        if log.is_file():
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()[-160:]
            (ROOT / "try-build-render.txt").write_text("\n".join(lines), encoding="utf-8")
    say(f"Checks: {len(CHECKS) - len(failed)} of {len(CHECKS)} groups passed"
        + (f". Look at: {', '.join(failed)}" if failed else ""))


def build_zip():
    """Package the working tree as the portable ZIP and record its size and hash."""
    import hashlib
    from zipfile import ZipFile
    target = ROOT / "dist/GlassDesk-v3.5.0-portable.zip"
    target.unlink(missing_ok=True)
    result = subprocess.run(["py", "-3", str(ROOT / "tools/build_portable.py"), "--version", "3.5.0"], cwd=ROOT,
                            capture_output=True, text=True, encoding="utf-8", errors="replace",
                            creationflags=0x08000000)
    if result.returncode:
        say(f"ZIP failed: {(result.stderr or result.stdout)[-1500:]}")
        return
    with ZipFile(target) as bundle:
        damaged = bundle.testzip()
    with target.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    say(f"ZIP ready: {target.stat().st_size} bytes, SHA-256 {digest}, damaged files: {damaged}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--back", action="store_true")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    if options.check:
        check()
        return
    if options.back:
        close_running()
        saved = BACKUP / SETTINGS
        if saved.is_file():
            shutil.copy2(PROFILE / SETTINGS, BACKUP / "settings-from-3.5.json")
            shutil.copy2(saved, PROFILE / SETTINGS)
            say("Restored the settings from before 3.5")
        start(OLD)
        return
    if BACKUP.is_dir():
        say("Keeping the settings backup made earlier")
    elif PROFILE.is_dir():
        BACKUP.mkdir()
        for item in PROFILE.glob("*.json"):
            shutil.copy2(item, BACKUP / item.name)
        say(f"Backed up the settings to {BACKUP}")
    close_running()
    later = BACKUP / "settings-from-3.5.json"
    if later.is_file():
        # Coming back from 3.4: continue with the settings 3.5 had.
        shutil.copy2(later, PROFILE / SETTINGS)
        later.replace(BACKUP / "settings-from-3.5-restored.json")
        say("Restored the settings 3.5 had before going back")
    install()
    if not start(NEW):
        say("Returning to 3.4.0")
        shutil.copy2(BACKUP / SETTINGS, PROFILE / SETTINGS)
        start(OLD)
        return
    check()
    steps = ROOT / "try-build-steps.txt"
    if steps.is_file():
        look = subprocess.run([str(NEW / "runtime/python.exe"), "-B", "-X", "faulthandler",
                               str(ROOT / "tools/look.py")], cwd=ROOT, capture_output=True, text=True)
        if look.returncode:
            say(f"The desktop steps stopped with {look.returncode}: {look.stderr[-1500:]}")
    say("GlassDesk is running" if overlay()[1] else "GlassDesk stopped by itself")
    if steps.is_file():
        if "zip" in steps.read_text(encoding="utf-8").split():
            build_zip()


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError) as error:
        say(f"Stopped: {error}")
        sys.exit(1)
