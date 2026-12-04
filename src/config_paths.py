"""Location of the legacy GlassDesk preferences."""

import os
from pathlib import Path


def config_path():
    base = Path(os.environ.get('LOCALAPPDATA', str(Path.home()/'.config')))
    return base/'GlassDesk'/'settings.json'
