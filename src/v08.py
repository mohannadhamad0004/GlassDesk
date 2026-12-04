"""GlassDesk v0.8 entry point and compatibility exports."""

import argparse
from collections import defaultdict
import ctypes as C
from logging.handlers import RotatingFileHandler
import sys
import threading
from time import perf_counter
import tkinter as tk
import winreg

import app_catalog
import clock_model
import config
from app_startup import main
from desktop_core import *
import platform_api
from settings_qt import windows as settings_windows
import window_tracker


if __name__ == "__main__":
    sys.exit(main())
