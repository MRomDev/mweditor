r"""Quick Parts Preview plugin: a picture of the selected car part in a side panel.

Only a quick look (one fixed picture per part); the full 3D part viewer with paint and
variants is a separate, bigger plugin.

The pictures are rendered on the user's PC from the game files and stored in
%LOCALAPPDATA%\MyWinterEditor\quick_parts_preview (never shipped: they are made from game assets).
presets.json holds the angle of every part (side + roll/tilt/turn), picked by hand.

Needs the Corris VIN Viewer plugin next to this one: its lib/ (moderngl, numpy, Pillow,
UnityPy) and its model cache, which it extracts from the game on first use.
"""
import json
import os
import shutil
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
CORRIS = os.path.join(os.path.dirname(HERE), "corris_vin")
LOCAL = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
CORRIS_CACHE = os.path.join(LOCAL, "MyWinterEditor", "corris_vin")
OUT_DIR = os.path.join(LOCAL, "MyWinterEditor", "quick_parts_preview")
ASKED_KEY = "plugin_quick_parts_preview_asked"
PANEL_KEY = "plugin_quick_parts_preview_panel"
MENU = "Tools/Quick Parts Preview"
# suffixes of the save keys of one part (vin204DAT, vin204AID, ...)
SUFFIXES = ("wea", "blt", "pos", "tgh", "dat", "ts", "tt", "aid", "dt1", "dt2", "rgb", "pt")

_api = None
_dock = None
_panel_action = None
_gen_action = None
_del_action = None
_index = {}             # lower-case part name -> picture path


# ------------------------------------------------------------------ setup

def register(api):
    global _api, _panel_action, _gen_action, _del_action
    _api = api
    _load_index()
    _gen_action = api.add_menu_action("Generate Previews...", generate, menu=MENU)
    _panel_action = api.add_menu_action("Show Preview Panel", _toggle_panel, checkable=True,
                                        checked=_panel_wanted() and bool(_index), menu=MENU)
    api.add_menu_action("Open Previews Folder", _open_folder, menu=MENU)
    _del_action = api.add_menu_action("Delete Previews...", delete_previews, menu=MENU)
    _update_menu()
    from PyQt5 import QtCore
    mw = api.main_window
    mw.object_list.currentItemChanged.connect(lambda *_: _show_selected())
    api.on_files_changed(_show_selected)
    api.on_theme_changed(lambda _name: _style_panel())
    # after the main window is on screen
    QtCore.QTimer.singleShot(0, _start)


def _start():
    if _panel_wanted() and _index:
        _toggle_panel(True)
    if _api.config.get_setting(ASKED_KEY, "0") != "1":
        from PyQt5 import QtCore
        QtCore.QTimer.singleShot(800, _first_run)


def _first_run():
    from PyQt5 import QtWidgets
    _api.config.set_setting(ASKED_KEY, "1")
    if _index:                       # pictures already there (copied by hand, older install)
        return
    box = QtWidgets.QMessageBox(_api.main_window)
    box.setWindowTitle("Quick Parts Preview")
    box.setIcon(QtWidgets.QMessageBox.Question)
    box.setText("Generate preview pictures of the car parts now?")
    box.setInformativeText(
        "The pictures are rendered from your own game files and kept on this PC only. "
        "It takes less than a minute.\n\n"
        "You can do it any time later: Tools > Quick Parts Preview > Generate Previews...")
    now = box.addButton("Generate Now", QtWidgets.QMessageBox.AcceptRole)
    box.addButton("Later", QtWidgets.QMessageBox.RejectRole)
    box.exec_()
    if box.clickedButton() is now:
        generate()


def _setup_paths():
    """Use the Corris VIN Viewer's libraries. False if that plugin is not installed."""
    lib, pkg = os.path.join(CORRIS, "lib"), os.path.join(CORRIS, "corris_vin")
    if not (os.path.isdir(lib) and os.path.isdir(pkg)):
        return False
    for p in (lib, CORRIS, HERE):
        if p not in sys.path:
            sys.path.insert(0, p)
    if getattr(sys, "frozen", False):
        for p in (os.path.join(CORRIS, "stdlib.zip"), os.path.join(CORRIS, "stdlib_dlls")):
            if os.path.exists(p) and p not in sys.path:
                sys.path.append(p)
    os.environ.setdefault("CORRIS_VIN_CACHE", CORRIS_CACHE)
    return True


def _load_index():
    _index.clear()
    if os.path.isdir(OUT_DIR):
        for f in os.listdir(OUT_DIR):
            if f.lower().endswith(".png"):
                _index[f[:-4].lower()] = os.path.join(OUT_DIR, f)
    _update_menu()


def _update_menu():
    """Generate / Regenerate by whether pictures exist; Delete only when there is something."""
    have = bool(_index)
    if _gen_action is not None:
        _gen_action.setText("Regenerate Previews..." if have else "Generate Previews...")
    if _del_action is not None:
        _del_action.setEnabled(have or os.path.isdir(OUT_DIR))


def _folder_size():
    total = 0
    for root, _dirs, files in os.walk(OUT_DIR):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def delete_previews():
    from PyQt5 import QtWidgets
    mw = _api.main_window
    if not os.path.isdir(OUT_DIR):
        _load_index()
        return
    mb = _folder_size() / 1048576
    if QtWidgets.QMessageBox.question(
            mw, "Quick Parts Preview",
            f"Delete the {len(_index)} preview pictures ({mb:.1f} MB)?\n\n{OUT_DIR}\n\n"
            "You can make them again any time: Tools > Quick Parts Preview > Generate Previews...",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No) != QtWidgets.QMessageBox.Yes:
        return
    shutil.rmtree(OUT_DIR, ignore_errors=True)
    shutil.rmtree(OUT_DIR + ".new", ignore_errors=True)
    _load_index()
    _show_selected()
    if os.path.isdir(OUT_DIR):
        QtWidgets.QMessageBox.warning(mw, "Quick Parts Preview",
                                      f"Some files could not be deleted (in use?):\n{OUT_DIR}")


def _manifest():
    try:
        with open(os.path.join(OUT_DIR, "manifest.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


# ------------------------------------------------------------------ generation

def generate():
    from PyQt5 import QtCore, QtWidgets
    mw = _api.main_window
    if not _setup_paths():
        QtWidgets.QMessageBox.warning(
            mw, "Quick Parts Preview",
            "The Corris VIN Viewer plugin is needed: Quick Parts Preview uses its 3D libraries and "
            "its model of the parts.\n\nInstall it into the plugins folder (next to "
            "quick_parts_preview) and restart the editor.")
        return
    if not os.path.isfile(os.path.join(CORRIS_CACHE, "scene.json")) and not _extract_model(mw):
        return
    try:
        with open(os.path.join(HERE, "presets.json"), encoding="utf-8") as f:
            presets = json.load(f).get("parts", {})
    except (OSError, ValueError):
        presets = {}

    dlg = QtWidgets.QProgressDialog("Preparing...", "Cancel", 0, 1, mw)
    dlg.setWindowTitle("Quick Parts Preview - generating")
    dlg.setWindowModality(QtCore.Qt.ApplicationModal)
    dlg.setMinimumDuration(0)
    dlg.setMinimumWidth(420)
    dlg.setAutoClose(False)
    dlg.setAutoReset(False)
    dlg.show()
    QtWidgets.QApplication.processEvents()
    tmp = OUT_DIR + ".new"
    try:
        import pp_render as render
        from PIL import Image
        r = render.Renderer()
        dlg.setLabelText("Reading the parts...")
        QtWidgets.QApplication.processEvents()
        parts = r.parts()
        dlg.setMaximum(len(parts))
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        t0 = time.time()
        for i, (name, readable) in enumerate(parts):
            if dlg.wasCanceled():
                shutil.rmtree(tmp, ignore_errors=True)
                return
            dlg.setLabelText(f"Rendering part {i + 1} of {len(parts)}:\n{readable or name}")
            dlg.setValue(i)
            QtWidgets.QApplication.processEvents()
            arr = r.render(name, dict(render.DEFAULT, **presets.get(name, {})))
            Image.fromarray(arr, "RGBA").save(os.path.join(tmp, f"{name}.png"), compress_level=6)
        dlg.setValue(len(parts))
        scene = r.cache.scene
        with open(os.path.join(tmp, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump({"count": len(parts), "game_version": scene.get("game_version", ""),
                       "model_extracted": scene.get("extracted", ""),
                       "made": time.strftime("%Y-%m-%d %H:%M"),
                       "plugin_version": "0.1 Alpha"}, f, indent=1)
        # swap in only when complete: a cancelled or failed run keeps the old pictures
        shutil.rmtree(OUT_DIR, ignore_errors=True)
        os.replace(tmp, OUT_DIR)
        secs = time.time() - t0
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        dlg.close()
        QtWidgets.QMessageBox.critical(mw, "Quick Parts Preview",
                                       "Could not generate the previews:\n\n" + traceback.format_exc(limit=4))
        return
    finally:
        dlg.close()
    _load_index()
    size = sum(os.path.getsize(p) for p in _index.values()) / 1048576
    _toggle_panel(True)
    QtWidgets.QMessageBox.information(
        mw, "Quick Parts Preview",
        f"{len(_index)} previews made in {secs:.0f} s ({size:.1f} MB).\n\n"
        "Select a car part in the list to see its picture in the preview panel.")


def _extract_model(mw):
    """The Corris VIN Viewer's model cache is missing: extract it from the game (once)."""
    from pathlib import Path
    from PyQt5 import QtCore, QtWidgets
    data = _api.game_data_dir
    data = Path(data) if data else None
    if data is None or not (data / "level2").exists():
        QtWidgets.QMessageBox.warning(
            mw, "Quick Parts Preview",
            "The game folder is needed to read the parts: set it in Options > Game Folder...")
        return False
    dlg = QtWidgets.QProgressDialog("Reading the car parts from the game files...", None, 0, 0, mw)
    dlg.setWindowTitle("Quick Parts Preview - step 1 of 2")
    dlg.setWindowModality(QtCore.Qt.ApplicationModal)
    dlg.setMinimumDuration(0)
    dlg.setMinimumWidth(420)
    dlg.show()
    QtWidgets.QApplication.processEvents()
    try:
        from corris_vin.extract import extract
        extract(data, Path(CORRIS_CACHE),
                log=lambda m: (dlg.setLabelText("Reading the car parts from the game files...\n"
                                                + str(m).strip()[:90]),
                               QtWidgets.QApplication.processEvents()))
        return True
    except Exception as e:
        QtWidgets.QMessageBox.critical(mw, "Quick Parts Preview", f"Could not read the game files in\n{data}\n\n{e}")
        return False
    finally:
        dlg.close()


# ------------------------------------------------------------------ panel

def _panel_wanted():
    return _api.config.get_setting(PANEL_KEY, "1") == "1"


def _make_dock():
    global _dock
    from PyQt5 import QtCore, QtWidgets
    mw = _api.main_window
    class Dock(QtWidgets.QDockWidget):
        def closeEvent(self, e):          # its own X button: keep the menu tick in step
            super().closeEvent(e)
            _toggle_panel(False)

    _dock = Dock("Quick Parts Preview", mw)
    _dock.setObjectName("PartPreviewDock")
    w = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(w)
    lay.setContentsMargins(6, 6, 6, 6)
    _dock.pic = QtWidgets.QLabel()
    _dock.pic.setFixedSize(256, 256)
    _dock.pic.setAlignment(QtCore.Qt.AlignCenter)
    _dock.caption = QtWidgets.QLabel()
    _dock.caption.setAlignment(QtCore.Qt.AlignCenter)
    _dock.caption.setWordWrap(True)
    lay.addWidget(_dock.pic, 0, QtCore.Qt.AlignHCenter)
    lay.addWidget(_dock.caption)
    lay.addStretch(1)
    _dock.setWidget(w)
    mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, _dock)
    _style_panel()


def _style_panel():
    if _dock is None:
        return
    light = str(_api.theme).lower() == "light"
    top, bottom = ("#f4f5f7", "#d9dce1") if light else ("#3a3d44", "#24262b")
    _dock.pic.setStyleSheet(f"background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {top}, "
                            f"stop:1 {bottom}); border-radius: 6px;")


def _toggle_panel(on=None):
    if on is None:
        on = _panel_action.isChecked()
    if _panel_action is not None and _panel_action.isChecked() != bool(on):
        _panel_action.setChecked(bool(on))
    if _api.config.get_setting(PANEL_KEY, "1") != ("1" if on else "0"):
        _api.config.set_setting(PANEL_KEY, "1" if on else "0")
    if on:
        if _dock is None:
            _make_dock()
        _dock.show()
        _show_selected()
    elif _dock is not None:
        _dock.hide()


def _candidates(key):
    """Part names a save key may stand for: vin204DAT -> vin204, VIN1021 -> VIN102 (2nd part)."""
    out = [key]
    low = key.lower()
    for s in SUFFIXES:
        if low.endswith(s) and len(key) > len(s):
            out.append(key[:-len(s)])
            out.append(key[:-3])
            break
    more = []
    for k in out:
        while k and k[-1].isdigit() and len(k) > 1:
            k = k[:-1]
            more.append(k)
    return out + more


def find_picture(key):
    for k in _candidates(key):
        p = _index.get(k.lower())
        if p:
            return k, p
    return None, None


def _show_selected():
    if _dock is None or not _dock.isVisible():
        return
    from PyQt5 import QtCore, QtGui
    mw = _api.main_window
    it = mw.object_list.currentItem()
    _dock.pic.clear()
    if not _index:
        _dock.caption.setText("No previews yet.\nTools > Quick Parts Preview > Generate Previews...")
        return
    if it is None:
        _dock.caption.setText("Select a car part in the list.")
        return
    text = it.text()
    key = (getattr(mw, "dataNavigator", {}).get(text) or {}).get("key", text)
    part, path = find_picture(str(key))
    if path is None:
        _dock.caption.setText(f"{text}\n\nNo preview for this entry.")
        return
    pm = QtGui.QPixmap(path)
    _dock.pic.setPixmap(pm.scaled(256, 256, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
    _dock.caption.setText(text)


def _open_folder():
    from PyQt5 import QtCore, QtGui, QtWidgets
    if not os.path.isdir(OUT_DIR):
        QtWidgets.QMessageBox.information(_api.main_window, "Quick Parts Preview",
                                          "No previews yet: Tools > Quick Parts Preview > Generate Previews...")
        return
    QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(OUT_DIR))
