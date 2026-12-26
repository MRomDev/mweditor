"""The editor's icon (assets/mweditor.ico), from the source folder or inside the built exe."""

import os
import sys


def icon_path():
    roots = [getattr(sys, "_MEIPASS", None),
             os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    for root in roots:
        if root:
            p = os.path.join(root, "assets", "mweditor.ico")
            if os.path.isfile(p):
                return p
    return None


def app_icon():
    """QIcon or None when there is no icon file."""
    p = icon_path()
    if not p:
        return None
    from PyQt5.QtGui import QIcon
    return QIcon(p)
