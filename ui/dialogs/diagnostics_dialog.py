"""Tools > Car Diagnostics: will the Corris start, and why not.

Reads the open carparts.txt (and savefile.txt for the outside temperature) through
ui.diagnostics, or a state source a plugin registered (for example a live snapshot of the
running game, see PluginAPI.register_diagnostics_source). Findings are grouped by system in
the order the game checks them. A finding with a fix can be applied to the open save data;
nothing is written to disk until the user saves (Options > Make Backup copies the files first).
"""

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSplitter, QTextBrowser,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ui import diagnostics as D

SAVE_SOURCE = "__save__"

SEVERITY_TEXT = {D.BLOCKER: "Won't start", D.CHANCE: "May fail", D.WARNING: "Problem",
                 D.INFO: "Note"}
SEVERITY_COLOR = {D.BLOCKER: "#d9534f", D.CHANCE: "#e0a030", D.WARNING: "#c9a227",
                  D.INFO: "#7f8c99"}
VERDICT = {"no": ("Won't start", D.BLOCKER),
           "maybe": ("May not start", D.CHANCE),
           "yes": ("Will start", None)}


class DiagnosticsDialog(QDialog):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.mw = main_window
        self.setWindowTitle("Car Diagnostics")
        self.resize(860, 620)
        self.findings = []
        self.undo_stack = []        # [(finding title, undo record)]
        self.live = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self._build()
        self.refresh()

    # ------------------------------------------------------------------ UI
    def _build(self):
        lay = QVBoxLayout(self)

        top = QHBoxLayout()
        top.addWidget(QLabel("Car state from:"))
        self.source_box = QComboBox()
        self.source_box.currentIndexChanged.connect(self._source_changed)
        top.addWidget(self.source_box, 1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        top.addWidget(refresh)
        lay.addLayout(top)
        self.actions_row = QHBoxLayout()       # buttons of the selected source (plugins)
        lay.addLayout(self.actions_row)
        self._actions_for = None
        self._action_buttons = []              # [(button, visible(window) or None)]

        self.verdict = QLabel()
        font = QFont(self.verdict.font())
        font.setPointSize(font.pointSize() + 6)
        font.setBold(True)
        self.verdict.setFont(font)
        lay.addWidget(self.verdict)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)

        split = QSplitter(Qt.Vertical)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Finding", "Severity"])
        self.tree.setColumnWidth(0, 620)
        self.tree.currentItemChanged.connect(self._selected)
        split.addWidget(self.tree)
        self.detail = QTextBrowser()
        self.detail.setOpenLinks(False)
        # the themes do not style text views: take the dialog's colours (dark and light)
        self.detail.setStyleSheet("QTextBrowser { background: transparent; }")
        split.addWidget(self.detail)
        split.setSizes([400, 160])
        lay.addWidget(split, 1)

        bottom = QHBoxLayout()
        self.fix_btn = QPushButton("Apply Fix")
        self.fix_btn.clicked.connect(self.apply_selected_fix)
        bottom.addWidget(self.fix_btn)
        self.undo_btn = QPushButton("Undo Fix")
        self.undo_btn.clicked.connect(self.undo_last_fix)
        bottom.addWidget(self.undo_btn)
        self.note = QLabel()
        self.note.setWordWrap(True)
        bottom.addWidget(self.note, 1)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        bottom.addWidget(close)
        lay.addLayout(bottom)
        self._fill_sources()

    def _fill_sources(self):
        self.source_box.blockSignals(True)
        current = self.source_box.currentData()
        self.source_box.clear()
        self.source_box.addItem("Open save files", SAVE_SOURCE)
        for src in D.SOURCES.values():
            self.source_box.addItem(src.title, src.id)
        i = self.source_box.findData(current)
        self.source_box.setCurrentIndex(i if i >= 0 else 0)
        self.source_box.blockSignals(False)

    def _source_changed(self):
        self.refresh()

    def _fill_actions(self, src):
        sid = src.id if src else None
        if sid == self._actions_for:
            return
        self._actions_for = sid
        self._action_buttons = []
        while self.actions_row.count():
            w = self.actions_row.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for action in (src.actions if src else []):
            text, callback = action[0], action[1]
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, cb=callback: self._run_action(cb))
            self.actions_row.addWidget(b)
            self._action_buttons.append((b, action[2] if len(action) > 2 else None))
        if src and src.actions:
            self.actions_row.addStretch(1)

    def _run_action(self, callback):
        try:
            callback(self)
        except Exception as e:      # a plugin's button must never break the window
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Car Diagnostics", str(e))
        self.refresh()

    # ------------------------------------------------------------------ data
    def _carparts(self):
        name = getattr(self.mw, "carpartsfilename", "") or getattr(self.mw, "carpartfilename", "")
        return self.mw.files_data.get(name) if name else None

    def _savefile(self):
        name = getattr(self.mw, "savefilename", "")
        return self.mw.files_data.get(name) if name else None

    def refresh(self):
        self._fill_sources()
        sid = self.source_box.currentData()
        self.timer.stop()
        status = ""
        self._fill_actions(D.SOURCES.get(sid))
        if sid == SAVE_SOURCE:
            self.live = False
            car = self._carparts()
            if car is not getattr(self, "_car", None):     # other files opened: old undo is void
                self.undo_stack.clear()
                self._car = car
            findings = []
            if car is None:
                status = "Open carparts.txt (File > Open Save Folder) to check the car."
            else:
                findings = D.diagnose(car, self._savefile())
            findings += D.save_value_findings(self.mw.files_data)
            self._show(findings, status, car is not None)
            return
        src = D.SOURCES.get(sid)
        result = None
        try:
            result = src.read() if src else None
        except Exception as e:      # a plugin's provider must never break the window
            status = f"{src.title if src else sid}: {e}"
        if src and src.refresh_ms > 0:
            self.timer.start(src.refresh_ms)
        if result is None:
            self.live = True
            self._show([], status or (src.status if src else "")
                       or f"{src.title if src else sid}: no car state right now.", False)
            return
        findings, status, self.live = result
        self._show(findings, status, True)

    def _show(self, findings, status, have_car):
        selected = self._selected_finding()
        sel_id = selected.id if selected else None
        self.findings = findings
        car_findings = [f for f in findings if f.system != "save" or not f.id.startswith("value.")]
        if have_car:
            text, sev = VERDICT[D.will_start(car_findings)]
            color = SEVERITY_COLOR.get(sev, "#3c9a5f")
            self.verdict.setText(text)
            self.verdict.setStyleSheet(f"color: {color};")
        else:
            self.verdict.setText("No car")
            self.verdict.setStyleSheet("")
        counts = {s: sum(1 for f in findings if f.severity == s) for s in D.SEVERITIES}
        parts = [f"{n} {SEVERITY_TEXT[s].lower()}" for s, n in counts.items() if n]
        line = ", ".join(parts) if parts else "Nothing found."
        self.summary.setText((status + "\n" if status else "") + line)

        self.tree.clear()
        groups = {}
        restore = None
        for f in findings:
            g = groups.get(f.system)
            if g is None:
                g = groups[f.system] = QTreeWidgetItem([D.SYSTEMS.get(f.system, f.system), ""])
                bold = QFont(g.font(0))
                bold.setBold(True)
                g.setFont(0, bold)
                self.tree.addTopLevelItem(g)
            it = QTreeWidgetItem([f.title, SEVERITY_TEXT.get(f.severity, f.severity)])
            it.setForeground(1, QColor(SEVERITY_COLOR.get(f.severity, "#888")))
            it.setData(0, Qt.UserRole, f)
            g.addChild(it)
            if f.id == sel_id:
                restore = it
        self.tree.expandAll()
        if restore is not None:
            self.tree.setCurrentItem(restore)
        else:
            self._selected()
        self.undo_btn.setEnabled(bool(self.undo_stack) and not self.live)
        self._update_actions()

    def _update_actions(self):
        for button, visible in self._action_buttons:
            if visible is None:
                continue
            try:
                shown = bool(visible(self))
            except Exception:       # a plugin's check must never break the window
                shown = False
            button.setVisible(shown)

    def _selected_finding(self):
        it = self.tree.currentItem()
        return it.data(0, Qt.UserRole) if it is not None else None

    def _selected(self, *_):
        f = self._selected_finding()
        can_fix = bool(f and f.fix and not self.live and self._carparts() is not None
                       and not f.id.startswith("value."))
        self.fix_btn.setEnabled(can_fix)
        self.fix_btn.setText(f"Apply Fix: {f.fix.label}" if can_fix else "Apply Fix")
        if self.live:
            self.note.setText("Live game state: fix the car in the game.")
        else:
            self.note.setText("Fixes change the open save; File > Save writes them "
                              "(a backup is made first when Options > Make Backup is on).")
        if not f:
            self.detail.setHtml("")
            return
        html = [f"<b>{_esc(f.title)}</b>", f"<p>{_esc(f.detail)}</p>"]
        if f.keys:
            html.append("<p><i>Save keys:</i> " + ", ".join(_esc(k) for k in f.keys) + "</p>")
        if f.fix:
            edits = "<br>".join(f"{_esc(e.key)} = {_esc(str(e.value))}" for e in f.fix.edits[:12])
            more = f"<br>... {len(f.fix.edits) - 12} more" if len(f.fix.edits) > 12 else ""
            html.append(f"<p><i>Fix ({_esc(f.fix.label)}):</i><br>{edits}{more}</p>")
        self.detail.setHtml("".join(html))

    # ------------------------------------------------------------------ fixes
    def apply_selected_fix(self):
        f = self._selected_finding()
        car = self._carparts()
        if not f or not f.fix or car is None or self.live:
            return
        self.undo_stack.append((f.title, D.apply_fix(car, f.fix)))
        self._changed(f"Applied: {f.fix.label}")

    def undo_last_fix(self):
        car = self._carparts()
        if not self.undo_stack or car is None:
            return
        title, undo = self.undo_stack.pop()
        D.undo_fix(car, undo)
        self._changed(f"Undone: {title}")

    def _changed(self, message):
        if hasattr(self.mw, "update_list"):
            self.mw.update_list()
        self.mw.statusBar().showMessage(message + " (not saved yet)")
        self.refresh()

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace("\n", "<br>"))
