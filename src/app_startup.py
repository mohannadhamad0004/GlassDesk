"""Command-line startup for the native desktop."""

import argparse
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import tkinter as tk

from desktop_core import Desktop
import v08_native as native
import v08_settings as settings


def main(edition=settings, version="0.8"):
    parser = argparse.ArgumentParser(description=f"GlassDesk v{version}")
    parser.add_argument("--settings", type=Path, default=edition.path())
    parser.add_argument("--safe", action="store_true")
    parser.add_argument("--show-settings", action="store_true", help="open Settings on launch")
    parser.add_argument("--experimental-backdrop", choices=("desktop", "accent", "solid"),
                        help="diagnostic-only renderer override; does not change saved preferences")
    args = parser.parse_args()
    log = logging.getLogger(native.__name__)
    log.setLevel(logging.INFO)
    try:
        args.settings.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(args.settings.with_suffix(".render.log"), maxBytes=128 * 1024,
                                      backupCount=1, encoding="utf-8")
    except OSError:
        handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    log.addHandler(handler)
    try:
        native.enable_dpi()
        root = tk.Tk()
        root.withdraw()
        Desktop(root, args.settings, args.safe, args.experimental_backdrop, args.show_settings, edition)
        root.mainloop()
    finally:
        log.removeHandler(handler)
        handler.close()
