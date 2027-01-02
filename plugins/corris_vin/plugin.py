r"""Corris VIN Viewer plugin: the Corris in 3D, as the save's VIN describes it or as the save has it.

Folder layout:
  plugin.json, plugin.py
  corris_vin/     vin.py (the VIN plate: decoding, the car it describes, the museum checklist)
                  widget.py (the window's contents)

Everything else comes from the editor: its 3D engine (mwe3d), its game cache (the Corris model
and the part data read from the user's own game files; nothing of the game is shipped) and the
open save with its Car Diagnostics.
"""
import os
import re
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))

_api = None
_window = None


def register(api):
    global _api
    _api = api
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    api.add_menu_action("VIN Viewer (3D)", open_viewer, menu="Tools/Corris")
    api.on_files_changed(_files_changed)
    api.on_theme_changed(_theme_changed)


def _viewer_theme():
    return "light" if str(_api.theme).lower() == "light" else "dark"


def _theme_changed(_name):
    if _window is not None:
        _window.viewer.set_theme(_viewer_theme())


# ------------------------------------------------------------------ VIN from the open save

def vin_from_editor():
    """{field: code} of the carparts.txt open in MWE, or None."""
    data = _api.loaded_file("carparts") if _api else None
    if not data or "VINGen4" not in data:
        return None
    raw = data["VINGen4"].get("value") or {}
    vin = {}
    for k, v in raw.items():
        m = re.fullmatch(r"string\((.*)\)", str(v), re.S)
        vin[str(k)] = m.group(1) if m else str(v)
    return vin


def _vin_source():
    from corris_vin import vin as V
    vin = vin_from_editor()
    if vin is not None:
        missing = [f for f in V.FIELDS if f not in vin]
        if missing:
            raise V.VinError("The VIN in the open carparts.txt is incomplete, missing: "
                             + ", ".join(missing))
        return {f: vin[f] for f in V.FIELDS}
    return V.read_vin_from_save()      # nothing open in the editor: the game's own save


def _files_changed():
    if _window is None or not _window.isVisible():
        return          # a hidden viewer catches up when it is shown again
    viewer = _window.viewer
    vin = vin_from_editor()
    if vin and (viewer.fields is None or any(viewer.fields.get(k) != v for k, v in vin.items())):
        viewer.load_from_save()
    else:
        viewer.refresh()                 # same car, other state (parts, bolts, wires)


# ------------------------------------------------------------------ window

def open_viewer():
    from PyQt5 import QtWidgets
    mw = _api.main_window
    if not getattr(_api, "three_d_enabled", True):
        QtWidgets.QMessageBox.information(mw, "Corris VIN Viewer",
                                          "3D views are turned off (Options > 3D > Enable 3D Views).")
        return
    if _window is not None:          # closed earlier in this session: just show it again
        _window.showNormal()
        _window.raise_()
        _window.activateWindow()
        _files_changed()
        return
    # the model comes from the editor's game cache, built in the background if needed
    _api.game_cache_ensure(["corris", "parts"], _open_with)


def _open_with(folders, error):
    global _window
    from PyQt5 import QtCore, QtWidgets
    mw = _api.main_window
    if error:
        QtWidgets.QMessageBox.warning(mw, "Corris VIN Viewer", f"Could not read the game files:\n\n{error}")
        return
    QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
    try:
        from corris_vin import vin as V
        V.set_language("en")
        from corris_vin.widget import CorrisViewerWidget
        win = _make_window_class()(mw)
        win.setWindowTitle("Corris VIN Viewer")
        win.viewer = CorrisViewerWidget(_api, folders["corris"], folders["parts"], win, theme=_viewer_theme())
        win.viewer.vin_source = _vin_source
        win.setCentralWidget(win.viewer)
        win.resize(1400, 850)
        win.destroyed.connect(_forget_window)
        QtWidgets.QApplication.instance().aboutToQuit.connect(win.shut_down)
        _window = win
        win.show()
        if not win.viewer.load_from_save():
            win.viewer.set_vin("UABBELK12345 1NABBAB-K -118A-A-")   # an example plate
    except Exception:
        _window = None
        QtWidgets.QMessageBox.critical(mw, "Corris VIN Viewer",
                                       "Could not open the viewer:\n\n" + traceback.format_exc(limit=4))
    finally:
        QtWidgets.QApplication.restoreOverrideCursor()


def _make_window_class():
    from PyQt5 import QtWidgets

    class ViewerWindow(QtWidgets.QMainWindow):
        """Closing only hides the window: reopening in the same session is instant.
        It is really closed (3D view released) when the editor quits."""
        _quitting = False

        def closeEvent(self, e):
            if self._quitting:
                self.viewer.view.close()
                e.accept()
                return
            self.viewer.chk_spin.setChecked(False)
            e.ignore()
            self.hide()

        def shut_down(self):
            self._quitting = True
            self.close()
            self.deleteLater()

    return ViewerWindow


def _forget_window(*_):
    global _window
    _window = None
