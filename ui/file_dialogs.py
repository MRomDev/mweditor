"""File dialogs of the editor: the Qt dialog (it follows the editor theme) that also shows
hidden folders - the game saves are in the hidden AppData folder - opens in the save folder,
and has the save folder and the game folder in its sidebar.

Same results as the QFileDialog static functions:
    open_file(parent, caption, start="", filter="")       -> (path, selected_filter)
    save_file(parent, caption, start="", filter="")       -> (path, selected_filter)
    existing_directory(parent, caption, start="")         -> path
"""

import os

from PyQt5.QtCore import QDir, QUrl
from PyQt5.QtWidgets import QFileDialog

_last_dir = None


def save_folder():
    """Where My Winter Car keeps its saves (None if it does not exist)."""
    d = os.path.join(os.path.expanduser("~"), "AppData", "LocalLow", "Amistech", "My Winter Car")
    return d if os.path.isdir(d) else None


def _sidebar():
    places = [save_folder()]
    try:
        from ui import game_path
        from ui.config_manager import ConfigManager
        places.append(game_path.game_dir(ConfigManager()))   # the chosen folder, else Steam
    except Exception:
        pass
    home = os.path.expanduser("~")
    places += [os.path.join(home, "Desktop"), os.path.join(home, "Documents"),
               os.path.join(home, "Downloads"), home]
    urls = [QUrl.fromLocalFile(p) for p in places if p and os.path.isdir(p)]
    urls.append(QUrl("file:"))                        # "My Computer": all drives
    return urls


def _dialog(parent, caption, start, name_filter, mode, accept):
    global _last_dir
    if start and not os.path.isabs(start):            # just a file name (save dialogs)
        start = os.path.join(_last_dir or save_folder() or "", start)
    start = start or _last_dir or save_folder() or ""
    dlg = QFileDialog(parent, caption, start, name_filter)
    dlg.setOption(QFileDialog.DontUseNativeDialog, True)
    dlg.setFilter(dlg.filter() | QDir.Hidden)         # AppData is a hidden folder
    dlg.setFileMode(mode)
    dlg.setAcceptMode(accept)
    if mode == QFileDialog.Directory:
        dlg.setOption(QFileDialog.ShowDirsOnly, True)
    dlg.setSidebarUrls(_sidebar())
    if not dlg.exec_():
        return "", ""
    files = dlg.selectedFiles()
    path = files[0] if files else ""
    if path:
        _last_dir = path if mode == QFileDialog.Directory else os.path.dirname(path)
    return path, dlg.selectedNameFilter()


def open_file(parent, caption, start="", name_filter=""):
    return _dialog(parent, caption, start, name_filter, QFileDialog.ExistingFile, QFileDialog.AcceptOpen)


def save_file(parent, caption, start="", name_filter=""):
    return _dialog(parent, caption, start, name_filter, QFileDialog.AnyFile, QFileDialog.AcceptSave)


def existing_directory(parent, caption, start=""):
    return _dialog(parent, caption, start, "", QFileDialog.Directory, QFileDialog.AcceptOpen)[0]
