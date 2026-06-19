"""Where bundled files live at runtime.

PyInstaller --onefile unpacks bundled data to a throwaway _MEIPASS folder
that changes every launch, so resolve resource paths lazily rather than
caching them anywhere.
"""

import os
import sys


def bundle_dir():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource_path(name):
    return os.path.join(bundle_dir(), "assets", name)
