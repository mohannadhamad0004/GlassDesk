"""GlassDesk's standalone Qt Quick settings application."""

import sys

# The overlay imports the Settings package for its Windows message bridge.
if sys.platform == "win32":
    import dock_stacks

    dock_stacks.register()
