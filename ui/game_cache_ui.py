"""Game cache in the editor: builds it in the background, shows its state (Options > Game Cache...).

The cache itself (game_cache.manager) has no Qt; this module runs its builds in a worker thread
and reports progress in the status bar. Plugins use PluginAPI.game_cache / game_cache_ensure().
"""
import os
import threading

from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QMessageBox,
                             QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from game_cache.manager import CacheError, cache, crosscheck_wanted

PRODUCT_TITLES = {"corris": "Corris model (body, parts, materials, VIN tables)",
                  "parts": "Part data (bolts, install points, spawners, wiring)"}


def folder_size(path):
    """Bytes of all files under path (0 if it is not there)."""
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0


class _Signals(QObject):
    progress = pyqtSignal(float, str)
    finished = pyqtSignal(object, object)        # (folders or None, error text or None)


class CacheBuilder(QObject):
    """One background build at a time; callbacks run in the GUI thread."""

    def __init__(self, main_window):
        super().__init__(main_window)
        self.mw = main_window
        self._busy = False
        self._waiting = []
        self._sig = _Signals()
        self._sig.progress.connect(self._on_progress)
        self._sig.finished.connect(self._on_finished)

    def manager(self):
        from ui import game_path
        return cache(data_dir=game_path.data_dir(self.mw.data_group.config_manager))

    @property
    def busy(self):
        return self._busy

    def ensure(self, names=None, callback=None, force=False, quiet=False):
        """Build what is stale (all of names if force); callback(folders | None, error | None).
        names None: everything, without the Corris model while 3D is off (Options > 3D)."""
        if names is None:
            from ui import three_d
            names = ("corris", "parts") if three_d.enabled(self.mw.data_group.config_manager) else ("parts",)
        m = self.manager()
        if not m.data_dir:
            if callback:
                callback(None, "The game folder is not known (Options > Game Folder...).")
            return
        names = list(names)
        if not force and all(m.status(n) == "fresh" for n in names):
            if callback:
                callback({n: m.path(n) for n in names}, None)
            return
        if callback:
            self._waiting.append(callback)
        if self._busy:
            return
        self._busy, self._quiet = True, quiet

        def work():
            try:
                out = m.ensure(names, progress=lambda f, t: self._sig.progress.emit(f, t), force=force)
                self._sig.finished.emit(out, None)
            except (CacheError, OSError, Exception) as e:   # shown, the editor goes on
                self._sig.finished.emit(None, f"{type(e).__name__}: {e}")
        threading.Thread(target=work, name="mwe-game-cache", daemon=True).start()

    def _on_progress(self, f, text):
        if not self._quiet:
            self.mw.statusBar().showMessage(f"Reading game files for the 3D views: {int(f * 100)}% ({text})")

    def _on_finished(self, folders, error):
        self._busy = False
        cbs, self._waiting = self._waiting, []
        if error:
            self.mw.statusBar().showMessage(f"Game cache: {error}", 10000)
        elif not self._quiet:
            self.mw.statusBar().showMessage("Game files read - 3D views are ready", 5000)
        for cb in cbs:
            try:
                cb(folders, error)
            except Exception:
                import traceback
                traceback.print_exc()


class GameCacheDialog(QDialog):
    """Options > Game Cache...: what is cached, from which game files, cross-check result."""

    def __init__(self, main_window, builder):
        super().__init__(main_window)
        self.setWindowTitle("Game Cache")
        self.builder = builder
        self.resize(720, 360)
        lay = QVBoxLayout(self)
        m = builder.manager()
        lay.addWidget(QLabel(
            "Data MWE reads once from your own copy of My Winter Car for the 3D views and the bolt "
            "positions. It is rebuilt by itself when the game is updated, and never shared.\n"
            f"Folder: {m.root}"))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Data", "State", "Size", "Built", "Time", "Reader check"])
        self.tree.setRootIsDecorated(False)
        lay.addWidget(self.tree, 1)
        self.note = QLabel()
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        row = QHBoxLayout()
        self.rebuild_btn = QPushButton("Rebuild")
        self.rebuild_btn.clicked.connect(self.rebuild)
        clear = QPushButton("Delete Cache")
        clear.clicked.connect(self.clear)
        folder = QPushButton("Open Folder")
        folder.clicked.connect(lambda: os.path.isdir(m.root) and os.startfile(m.root))
        for b in (self.rebuild_btn, clear, folder):
            row.addWidget(b)
        row.addStretch(1)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        box.rejected.connect(self.reject)
        row.addWidget(box)
        lay.addLayout(row)
        self._sizes = {}                          # product -> (built, bytes): walked once per build
        self._timer = QTimer(self, interval=500)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()

    def refresh(self):
        m = self.builder.manager()
        man = m.manifest()
        self.tree.clear()
        total = 0
        for name in m.products:
            e = man.get(name, {})
            try:
                st = m.status(name)
            except CacheError as err:
                st = str(err)
            cc = e.get("crosscheck")
            ccs = "-" if not cc else (f"{cc['checked']:,} checked, {cc['differences']} differences"
                                      + (f", {cc['unitypy_failures']} UnityPy failures" if cc["unitypy_failures"] else ""))
            size = self._size(m, name, e.get("built"))
            total += size
            it = QTreeWidgetItem([PRODUCT_TITLES.get(name, name), st, human_size(size) if size else "-",
                                  e.get("built", "-"), f"{e['seconds']} s" if "seconds" in e else "-", ccs])
            it.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
            if cc and cc["differences"]:
                it.setForeground(5, Qt.red)
            self.tree.addTopLevelItem(it)
        tot = QTreeWidgetItem(["Total (with logs)", "", human_size(total + self._logs(m)), "", "", ""])
        tot.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
        f = tot.font(0)
        f.setBold(True)
        for i in (0, 2):
            tot.setFont(i, f)
        self.tree.addTopLevelItem(tot)
        for i in range(6):
            self.tree.resizeColumnToContents(i)
        busy = self.builder.busy
        self.rebuild_btn.setEnabled(not busy and bool(m.data_dir))
        check = ("Cross-check on (test build or run from source): every object is read a second time by UnityPy and compared "
                 "(crosscheck.log in the folder)." if crosscheck_wanted() else "")
        self.note.setText(("Building..." if busy else "") + (" " if busy and check else "") + check)

    def _size(self, m, name, built):
        cached = self._sizes.get(name)
        if cached is None or cached[0] != built:
            cached = self._sizes[name] = (built, folder_size(m.path(name)))
        return cached[1]

    @staticmethod
    def _logs(m):
        total = 0
        for f in ("manifest.json", "game_cache.log", "game_cache.log.old", "crosscheck.log"):
            try:
                total += os.path.getsize(os.path.join(m.root, f))
            except OSError:
                pass
        return total

    def rebuild(self):
        self.builder.ensure(force=True, callback=lambda f, e: e and QMessageBox.warning(self, "Game Cache", e))
        self.refresh()

    def clear(self):
        if self.builder.busy:
            return
        if QMessageBox.question(self, "Game Cache", "Delete the cached game data? It is read again "
                                "from the game files when a 3D view needs it.") == QMessageBox.Yes:
            self.builder.manager().clear()
            self.refresh()
