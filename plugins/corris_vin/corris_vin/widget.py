"""
CorrisViewerWidget: the Corris in 3D next to its decoded VIN plate, the museum checklist and
the car diagnostics of the open save.

Drawn by MWE's own engine (mwe3d) from MWE's game cache (products "corris" and "parts"): no
libraries of its own. Two ways to build the car:
  - As the VIN says: the car the plate describes (what the museum inspection compares against);
  - As the save has it: the parts installed in the open carparts.txt, missing ones as red
    outlines, loose bolts and unconnected wires in colour, the diagnostics findings marked.
"""
from __future__ import annotations

import html
import math
import traceback
from typing import List, Optional

from PyQt5 import QtCore, QtWidgets

from . import vin as V
from .vin import T

THEMES = {
    "dark": dict(accent="#3b82f6", accent_hover="#2563eb", accent_text="#ffffff", title="#f4f4f5",
                 text="#f4f4f5", muted="#a1a1aa", group="#93c5fd", warn="#fbbf24", error="#f87171",
                 ok="#4ade80", info_bg="#202024", info_border="#3f3f46"),
    "light": dict(accent="#3b82f6", accent_hover="#2563eb", accent_text="#ffffff", title="#18181b",
                  text="#18181b", muted="#71717a", group="#1d4ed8", warn="#b45309", error="#dc2626",
                  ok="#15803d", info_bg="#ffffff", info_border="#d4d4d8"),
}

_QSS = """
QLineEdit#plate { font-family: Consolas, monospace; font-size: 15px; letter-spacing: 2px; }
QPushButton#primary { background: %(accent)s; color: %(accent_text)s; border: none; font-weight: bold; }
QPushButton#primary:hover { background: %(accent_hover)s; }
QPushButton#preset { padding: 5px 6px; }
QTextBrowser { background: %(info_bg)s; color: %(text)s; border: 1px solid %(info_border)s;
               border-radius: 6px; }
"""

# camera presets: direction from the car to the camera in the car's frame (+Z forward, +Y up)
PRESETS = {"front34": (-0.75, 0.32, 0.95), "rear34": (0.75, 0.38, -0.95), "side": (-1, 0.08, 0.0),
           "front": (0, 0.12, 1), "rear": (0, 0.15, -1), "top": (0, 1, 0.02),
           "under": (-0.5, -0.8, 0.6), "engine": (-0.35, 0.9, 0.75)}
GLASS_OPACITY, CLEAR_GLASS = 0.28, 0.08


def theme_colors(theme) -> dict:
    return dict(THEMES.get(str(theme).lower(), THEMES["dark"]))


class CorrisViewerWidget(QtWidgets.QWidget):
    """3D view + VIN input + decoded plate + museum checklist + diagnostics of the save."""

    vin_changed = QtCore.pyqtSignal(dict)
    error = QtCore.pyqtSignal(str)

    def __init__(self, api, corris_dir, parts_dir, parent=None, theme="dark"):
        super().__init__(parent)
        import mwe3d
        from mwe3d.corris import CorrisModel
        self.api = api
        self.colors = theme_colors(theme)
        self.car = CorrisModel(corris_dir, parts_dir)
        self.spec: Optional[V.VinSpec] = None
        self.fields = None
        self.vin_source = None              # callable -> {field: code} of the open save
        self._finding_lines = []
        self._states, self._bolt_info = {}, {}
        self.scene = mwe3d.Scene()
        self.scene.theme = str(theme).lower()
        try:                                # Options > 3D > Frame Rate Limit
            from ui import three_d
            three_d.apply_fps(api.main_window.data_group.config_manager)
        except Exception:
            pass
        self.view = mwe3d.View(self.scene)
        self.view.free_orbit = True         # over the top and underneath
        self.view.clicked.connect(self._clicked)
        self._framed = False

        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal, self)
        split.addWidget(self.view)
        self.panel = self._build_panel()
        split.addWidget(self.panel)
        split.setStretchFactor(0, 1)
        split.setSizes([900, 420])
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)

    # ------------------------------------------------------------------ panel
    def _build_panel(self) -> QtWidgets.QWidget:
        w = QtWidgets.QWidget()
        w.setObjectName("CorrisPanel")
        w.setMinimumWidth(380)
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(8)

        self.lbl_plate = QtWidgets.QLabel(T("VIN-табличка Corris", "Corris VIN plate"))
        v.addWidget(self.lbl_plate)
        self.lines: List[QtWidgets.QLineEdit] = []
        for ph, n in (("UKBBGMK86313", 12), ("1NABSARAF", 9), ("JG18AB4B", 8)):
            e = QtWidgets.QLineEdit()
            e.setObjectName("plate")
            e.setPlaceholderText(ph)
            e.setMaxLength(n + 6)
            e.returnPressed.connect(self.apply_inputs)
            self.lines.append(e)
            v.addWidget(e)
        row = QtWidgets.QHBoxLayout()
        b = QtWidgets.QPushButton(T("Показати", "Show"))
        b.setObjectName("primary")
        b.clicked.connect(self.apply_inputs)
        row.addWidget(b)
        b2 = QtWidgets.QPushButton(T("З сейву", "From save"))
        b2.setToolTip("The VIN and the car of the carparts.txt open in the editor")
        b2.clicked.connect(self.load_from_save)
        row.addWidget(b2)
        v.addLayout(row)

        mode = QtWidgets.QHBoxLayout()
        mode.addWidget(QtWidgets.QLabel("Car:"))
        self.rb_vin = QtWidgets.QRadioButton("As the VIN says")
        self.rb_vin.setToolTip("The car the plate describes: what the museum inspection compares against")
        self.rb_save = QtWidgets.QRadioButton("As the save has it")
        self.rb_save.setToolTip("The parts installed in the open save; missing ones as red outlines,\n"
                                "loose bolts and unconnected wires in colour, diagnostics marked")
        self.rb_save.setChecked(True)
        for r in (self.rb_vin, self.rb_save):
            r.toggled.connect(lambda on: on and self._rebuild())
            mode.addWidget(r)
        mode.addStretch(1)
        v.addLayout(mode)

        self.lbl_title = QtWidgets.QLabel("")
        v.addWidget(self.lbl_title)

        cams = QtWidgets.QGridLayout()
        for i, (key, uk, en) in enumerate((("front34", "3/4 спереду", "Front 3/4"),
                                           ("rear34", "3/4 ззаду", "Rear 3/4"),
                                           ("side", "Збоку", "Side"), ("front", "Спереду", "Front"),
                                           ("top", "Згори", "Top"), ("interior", "Салон", "Interior"),
                                           ("engine", "Двигун", "Engine"), ("under", "Знизу", "Under"),
                                           ("rear", "Ззаду", "Rear"))):
            bt = QtWidgets.QPushButton(T(uk, en))
            bt.setObjectName("preset")
            bt.clicked.connect(lambda _=False, k=key: self.view_preset(k))
            cams.addWidget(bt, i // 3, i % 3)
        v.addLayout(cams)

        tog = QtWidgets.QGridLayout()
        self.chk_glass = QtWidgets.QCheckBox(T("Прозоре скло", "Clear glass"))
        self.chk_glass.toggled.connect(self._glass)
        self.chk_spin = QtWidgets.QCheckBox(T("Автообертання", "Auto-rotate"))
        self.chk_spin.toggled.connect(lambda on: self.view.set_continuous(on, spin=20))
        self.chk_fade = QtWidgets.QCheckBox("See-through body")
        self.chk_fade.setToolTip("Body and interior faded, so the marked parts inside show")
        self.chk_fade.toggled.connect(self._fade)
        self.chk_bolts = QtWidgets.QCheckBox("All bolts")
        self.chk_bolts.setToolTip("Every bolt where its tightness puts it; red: 0 of 8, yellow: not fully tight")
        self.chk_bolts.toggled.connect(self._bolts)
        tog.addWidget(self.chk_glass, 0, 0)
        tog.addWidget(self.chk_spin, 0, 1)
        tog.addWidget(self.chk_fade, 1, 0)
        tog.addWidget(self.chk_bolts, 1, 1)
        v.addLayout(tog)

        grp = QtWidgets.QHBoxLayout()
        grp.addWidget(QtWidgets.QLabel(T("Показати:", "Show:")))
        self.group_checks = {}
        for key, uk, en, groups in (("body", "Кузов", "Body", ("shell", "body")),
                                    ("interior", "Салон", "Interior", ("interior",)),
                                    ("engine", "Двигун", "Engine", ("engine",)),
                                    ("chassis", "Ходова", "Chassis", ("chassis",)),
                                    ("wheels", "Колеса", "Wheels", ("wheels",)),
                                    ("wiring", "Дроти", "Wiring", ("wiring",))):
            c = QtWidgets.QCheckBox(T(uk, en))
            c.setChecked(True)
            c.toggled.connect(lambda on, gs=groups: self._set_groups(gs, on))
            grp.addWidget(c)
            self.group_checks[key] = c
        grp.addStretch(1)
        v.addLayout(grp)

        self.info = QtWidgets.QTextBrowser()
        self.info.setOpenLinks(False)
        v.addWidget(self.info, 1)
        self.hint = QtWidgets.QLabel("Drag: turn, right drag / wheel: zoom, middle drag: move. "
                                     "Click a part: why it is marked. Double-click: centre on it.")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color: gray; font-size: 8pt;")
        v.addWidget(self.hint)
        self._panel_widget = w
        self._apply_panel_style()
        return w

    def _apply_panel_style(self):
        c = self.colors
        self._panel_widget.setStyleSheet(_QSS % c)
        self.lbl_plate.setStyleSheet(f"font-size:17px; font-weight:bold; color:{c['accent']};")
        self.lbl_title.setStyleSheet(f"font-size:20px; font-weight:bold; color:{c['title']};")

    def set_theme(self, theme):
        self.colors = theme_colors(theme)
        self.scene.theme = str(theme).lower()
        self._apply_panel_style()
        self.view.update()
        if self.spec is not None:
            self._render_info()

    # ------------------------------------------------------------------ view
    def _set_groups(self, groups, on: bool):
        for g in groups:
            (self.scene.hidden_groups.discard if on else self.scene.hidden_groups.add)(g)
        self.view.update()

    def _glass(self, clear):
        for o in self.scene.objs:
            if o.material.glass:
                o.material.opacity = CLEAR_GLASS if clear else GLASS_OPACITY
                o.material = o.material          # tells the renderer to rebuild its draw lists
        self.view.update()

    def _fade(self, on):
        self.scene.fade = 0.18 if on else 1.0
        self.view.update()

    def _bolts(self, on):
        if self.rb_save.isChecked() and self._states:
            self.car.show_bolts(self.scene, self._states, on, self._bolt_info)
            self.view.update()

    def view_preset(self, name: str):
        cam = self.view.camera
        lo, hi = self.scene.bounds()
        centre = tuple((lo[i] + hi[i]) / 2 for i in range(3))
        radius = max(0.5, 0.5 * math.dist(lo, hi))
        if name == "interior":
            cam.target, cam.dist, cam.yaw, cam.pitch = (centre[0], centre[1] + 0.25, centre[2] + 0.4), 0.9, 180.0, 5.0
            self.view.update()
            return
        d = PRESETS[name]
        n = math.sqrt(sum(x * x for x in d))
        d = tuple(x / n for x in d)
        cam.yaw = math.degrees(math.atan2(d[0], d[2]))
        cam.pitch = math.degrees(math.asin(max(-1.0, min(1.0, d[1]))))
        cam.target = centre
        cam.dist = radius / math.sin(math.radians(cam.fov) / 2) * (0.75 if name in ("front34", "rear34") else 0.85)
        if name == "engine":                     # into the engine bay, closer
            cam.target = (centre[0], centre[1] + 0.1, hi[2] - 0.9)
            cam.dist = 3.4
        self.view.update()

    def _clicked(self, o, pos):
        if o is None:
            return
        t = o.tags
        part = t.get("part")
        name = self.car.part_name(part) if part in self.car.scene["prefabs"] else part
        text = t.get("why") or f"{name or t.get('node')}" + (f"\n{t['slot']}" if t.get("slot") else "")
        QtWidgets.QToolTip.showText(pos, text, self.view)

    # ------------------------------------------------------------------ API
    def set_vin(self, vin) -> bool:
        """Show a VIN: plate text (str) or {field: code}. Returns False on error."""
        try:
            fields = V.parse(vin) if isinstance(vin, str) else dict(vin)
            V.build_spec(fields, self.car.tables)          # checks the VIN
        except V.VinError as e:
            self._show_error(str(e))
            return False
        except Exception as e:  # pragma: no cover - unexpected
            self._show_error(f"{e}\n{traceback.format_exc()}")
            return False
        self.fields = fields
        for e, txt in zip(self.lines, V.format_plate(fields)):
            e.setText(txt)
        self._rebuild()
        self.vin_changed.emit(fields)
        return True

    def load_from_save(self) -> bool:
        try:
            vin = self.vin_source() if self.vin_source else V.read_vin_from_save()
            return self.set_vin(vin)
        except (OSError, V.VinError) as e:
            self._show_error(str(e))
            return False

    def apply_inputs(self):
        self.set_vin(" ".join(e.text() for e in self.lines))

    def refresh(self):
        """The open save changed: build again (the camera stays)."""
        if self.fields is not None:
            self._rebuild()

    # ------------------------------------------------------------------ building
    def _rebuild(self):
        if self.fields is None:
            return
        try:
            self._build()
        except Exception as e:
            self._show_error(f"{e}\n{traceback.format_exc(limit=4)}")
            return
        if not self._framed:
            self.view_preset("front34")
            self._framed = True
        self._glass(self.chk_glass.isChecked())
        self._render_info()

    def _build(self):
        from mwe3d.corris import RED, YELLOW, load_points, parts_from_save
        car, scene = self.car, self.scene
        spec = V.build_spec(self.fields, car.tables)
        save = self.api.loaded_file("carparts") if self.api else None
        self.rb_save.setEnabled(bool(save))
        use_save = self.rb_save.isChecked() and bool(save)
        self.chk_bolts.setEnabled(use_save)
        self._finding_lines, self._states, self._bolt_info = [], {}, {}
        bases, missing = {}, {}
        if use_save:
            prefab_point, assembly = load_points(car.parts_data)
            spec.parts, bases, self._states, missing = parts_from_save(
                save, spec.parts, prefab_point, assembly, set(car.scene["prefabs"]))
        self.spec = spec
        scene.objs, scene.markers = [], []
        for o in car.build(spec, V.slot_group):
            scene.add(o)
        scene.floor_y = -0.40
        scene.fade_groups = {"shell", "body", "interior"}
        if not use_save:
            self._fade(self.chk_fade.isChecked())
            return
        from ui import bolt_data
        for slot, base in bases.items():
            _kind, entry = bolt_data.lookup(base)
            if entry is not None:
                self._bolt_info[slot] = (entry[0], list(entry[2]))
        car.show_bolts(scene, self._states, self.chk_bolts.isChecked(), self._bolt_info)
        wire_info = {}
        for k in save:
            if k.startswith("Wiring") and not k.endswith(("BLT", "TGH")):
                _kind, entry = bolt_data.lookup(k)
                wire_info[k] = (entry[0] if entry else k, list(entry[2]) if entry else [])
        connected = car.show_wiring(scene, save, wire_info)
        lines = []
        for slot, prefab in sorted(missing.items()):
            name = car.part_name(prefab)
            for o in car.ghost_part(scene, slot, prefab, RED):
                o.tags["why"] = f"{name}: not installed\nThe VIN car has it here; the save has none fitted."
            lines.append(("warn", f"{name}: not installed", "red outline"))
        D = self.api.diagnostics
        slot_of_base = {b: s for s, b in bases.items()}
        try:
            findings = self.api.diagnose()
        except Exception as e:
            findings = []
            lines.append(("error", "Diagnostics failed", str(e)))
        for f in findings:
            where = ""
            if f.id.startswith("wire."):         # a wire not connected / not bolted: the wire in colour
                key = f.id[5:].split(".")[0]
                col = RED if f.severity in (D.BLOCKER, D.WARNING) else YELLOW
                for o in scene.objs:
                    if o.tags.get("wire") == key and o.tags.get("bolt") is None:
                        o.visible, o.highlight = True, col
                        o.ghost = key not in connected
                        o.tags["why"] = f.title + "\n" + f.detail
                        where = "in 3D"
            elif f.id.startswith("bolts."):
                s = slot_of_base.get(f.id[6:])
                if s is None:                    # placed from the VIN: find it by its prefab
                    kind, _e = bolt_data.lookup(f.id[6:])
                    s = next((x for x, p in spec.parts.items() if p == kind), None)
                if s:
                    car.mark_slot(scene, s, RED if f.severity == D.WARNING else YELLOW, f.title + "\n" + f.detail)
                    where = "in 3D"
            sev = "error" if f.severity == D.BLOCKER else "warn" if f.severity == D.WARNING else "muted"
            lines.append((sev, f.title, where))
        self._finding_lines = lines
        if lines and not self.chk_fade.isChecked():
            self.chk_fade.setChecked(True)
        else:
            self._fade(self.chk_fade.isChecked())

    # ------------------------------------------------------------------ text
    def _show_error(self, msg: str):
        self.info.setHtml(f"<p style='color:{self.colors['error']}; font-size:14px'><b>{T('Помилка', 'Error')}:</b> "
                          f"{html.escape(msg)}</p>")
        self.error.emit(msg)

    def _render_info(self):
        s = self.spec
        self.lbl_title.setText(s.title)
        v = s.vin
        facelift = T(" — рестайлінг", " (facelift)") if s.facelift else ""
        month = T(f" (≈{s.month}-й міс.)", f" (month ≈{s.month})") if s.month else ""
        rows = [
            (T("Комплектація", "Trim"), f"{s.trim} ({T('версія', 'version')} {v['Version']})"),
            (T("Рік / місяць", "Year / month"), f"{v['Year']}{facelift} / {v['Month']}{month}"),
            (T("Завод / серійний", "Plant / serial"), f"{v['AssemblyPlant']} / {v['Serial']}"),
            (T("Колір", "Paint"), s.paint_name),
            (T("Вініловий дах", "Vinyl roof"), V.VINYL_NAMES.get(v["VinylRoof"], v["VinylRoof"])),
            (T("Салон", "Interior"), f"{V.INTERIOR_NAMES.get(v['InteriorTrim'], '?')} ({v['InteriorTrim']})"),
            (T("Двигун", "Engine"), v["Engine"]),
            (T("КПП", "Gearbox"), T("автомат", "automatic") if v["Gearbox"] == "7" else T("механіка", "manual")),
            (T("Міст", "Axle"), v["AxleRatio"] + v["AxleLock"]),
            (T("Диски", "Rims"), s.wheels_text),
            (T("Підвіска", "Suspension"), v["Suspension"]),
        ]
        c = self.colors
        css = ("td{padding:2px 8px 2px 0;} .k{color:%s;} h3{color:%s; margin:10px 0 4px 0;}"
               % (c["muted"], c["accent"]))
        out = [f"<style>{css}</style>"]
        if s.warnings:
            out.append(f"<p style='color:{c['warn']}'><b>{T('Увага', 'Warning')}:</b><br>" +
                       "<br>".join(html.escape(w) for w in s.warnings) + "</p>")
        if self.rb_save.isChecked() and self.rb_save.isEnabled():
            out.append("<h3>Car Diagnostics (the open save)</h3>")
            if not self._finding_lines:
                out.append(f"<div style='color:{c['ok']}'>Nothing found: the car should start.</div>")
            for sev, title, where in self._finding_lines:
                col = c.get(sev, c["text"])
                out.append(f"<div style='color:{col}'>&#8226; {html.escape(title)}"
                           + (f" <span style='color:{c['muted']}'>({html.escape(where)})</span>" if where else "")
                           + "</div>")
        out.append("<table>" + "".join(
            f"<tr><td class='k'>{html.escape(k)}</td><td>{html.escape(val)}</td></tr>"
            for k, val in rows) + "</table>")
        out.append(f"<h3>{T('Що перевіряє музей', 'What the museum checks')}</h3>")
        group = None
        for r in s.requirements:
            if r.group != group:
                group = r.group
                out.append(f"<div style='color:{c['group']}; margin-top:6px'><b>{html.escape(group)}</b></div>")
            out.append(f"<div style='margin-left:8px'>&#9744; {html.escape(r.text)}</div>")
        self.info.setHtml("".join(out))
