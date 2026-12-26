r"""Corris VIN Viewer plugin: shows the Corris built to the save's VIN in 3D.

Folder layout (made by corris_vin/make_mwe_plugin.py):
  plugin.json, plugin.py
  corris_vin/     the viewer package (copied from the corris_vin project)
  lib/            its dependencies (vtk, pyvista, numpy, UnityPy, ...) for MWE's Python version
  stdlib.zip, stdlib_dlls/   standard-library modules the frozen mweditor.exe left out

The game model is extracted once from mywintercar_Data (read-only) into
%LOCALAPPDATA%\MyWinterEditor\corris_vin and never shipped with the plugin.
"""
import importlib.util
import os
import re
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                         "MyWinterEditor", "corris_vin")

_api = None
_window = None


def _setup_paths():
    for p in (os.path.join(HERE, "lib"), HERE):
        if os.path.isdir(p) and p not in sys.path:
            sys.path.insert(0, p)
    if getattr(sys, "frozen", False):
        # stdlib modules PyInstaller did not bundle; bundled ones still win (frozen importer first)
        for p in (os.path.join(HERE, "stdlib.zip"), os.path.join(HERE, "stdlib_dlls")):
            if os.path.exists(p) and p not in sys.path:
                sys.path.append(p)
    os.environ.setdefault("QT_API", "pyqt5")
    os.environ.setdefault("CORRIS_VIN_CACHE", CACHE_DIR)


def _missing_deps():
    have = lambda mod: importlib.util.find_spec(mod) is not None
    missing = [m for m in ("numpy", "PIL", "UnityPy") if not have(m)]
    # renderer: OpenGL (moderngl, the default build) or the old VTK one
    if not have("moderngl") and not all(have(m) for m in ("pyvista", "pyvistaqt", "vtkmodules")):
        missing.append("moderngl")
    return missing


def register(api):
    global _api
    _api = api
    _setup_paths()
    api.add_menu_action("VIN Viewer (3D, Alpha)", open_viewer, menu="Tools/Corris")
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
    vin = vin_from_editor()
    if vin is not None:
        from corris_vin import vin as V
        missing = [f for f in V.FIELDS if f not in vin]
        if missing:
            raise V.VinError("The VIN in the open carparts.txt is incomplete, missing: "
                             + ", ".join(missing))
        return {f: vin[f] for f in V.FIELDS}
    from corris_vin import vin as V
    return V.read_vin_from_save()      # nothing open in the editor: the game's own save


def _files_changed():
    if _window is None or not _window.isVisible():
        return          # a hidden viewer catches up when it is shown again
    vin = vin_from_editor()
    viewer = _window.viewer
    if not vin:
        return
    shown = viewer.spec.vin if viewer.spec is not None else {}
    if any(shown.get(k) != v for k, v in vin.items() if k in shown) or not shown:
        viewer.load_from_save()


# ------------------------------------------------------------------ window

def _ensure_cache(parent):
    from PyQt5 import QtCore, QtWidgets
    from corris_vin.paths import find_game_data
    if os.path.isfile(os.path.join(CACHE_DIR, "scene.json")):
        return True
    # the editor's game folder (Options > Game Folder...) first, then the plugin's own search
    from pathlib import Path
    data = Path(_api.game_data_dir) if _api is not None and getattr(_api, "game_data_dir", None) else None
    if data is None or not (data / "level2").exists():
        data = find_game_data()
    if data is None:
        d = QtWidgets.QFileDialog.getExistingDirectory(
            parent, "Select the mywintercar_Data folder of My Winter Car")
        if not d:
            return False
        from pathlib import Path
        data = Path(d)
    dlg = QtWidgets.QProgressDialog("Extracting the Corris model from the game files...",
                                    None, 0, 0, parent)
    dlg.setWindowTitle("Corris VIN Viewer (Alpha) - first start")
    dlg.setWindowModality(QtCore.Qt.ApplicationModal)
    dlg.setMinimumDuration(0)
    dlg.show()
    QtWidgets.QApplication.processEvents()
    try:
        from corris_vin.extract import extract
        from pathlib import Path
        extract(data, Path(CACHE_DIR),
                log=lambda m: (dlg.setLabelText(str(m).strip()[:120]),
                               QtWidgets.QApplication.processEvents()))
    except Exception as e:
        dlg.close()
        QtWidgets.QMessageBox.critical(parent, "Corris VIN Viewer",
                                       f"Could not extract the model from\n{data}\n\n{e}")
        return False
    dlg.close()
    return True


def open_viewer():
    global _window
    from PyQt5 import QtCore, QtWidgets
    mw = _api.main_window
    if _window is not None:          # closed earlier in this session: just show it again
        _window.showNormal()
        _window.raise_()
        _window.activateWindow()
        _files_changed()
        return
    missing = _missing_deps()
    if missing:
        QtWidgets.QMessageBox.warning(
            mw, "Corris VIN Viewer",
            "The plugin's libraries are missing (" + ", ".join(missing) + ").\n\n"
            "Rebuild the plugin folder with corris_vin/make_mwe_plugin.py.")
        return
    QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
    try:
        from corris_vin import vin as V
        V.set_language("en")          # MWE is English; the standalone app stays Ukrainian
        if not _ensure_cache(mw):
            return
        from corris_vin.widget import CorrisViewerWidget
        win = _make_window_class()(mw)
        win.setWindowTitle("Corris VIN Viewer (Alpha)")
        win.viewer = CorrisViewerWidget(win, theme=_viewer_theme())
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
