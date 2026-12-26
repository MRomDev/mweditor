"""Rivett Report - Tuning tab.

The limits are taken from the game's own engine logic (PlayMaker FSMs of My Winter Car):
CORRIS/Simulation/Engine (Valves, Combustion, Fuel/Mixture), the parts' Data FSMs (save keys),
REPAIRSHOP/Jobs (what Fleetari sets) and INSPECTION/Functions/InspectionStandard.
"""
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QScrollArea,
    QPushButton, QGridLayout, QInputDialog
)
from PyQt5.QtCore import Qt
from es2reader import Vector3

# Valves FSM: every clearance is compared with 5.0, the tolerance comes from the camshaft.
VALVE_TARGET = 5.0
CAMSHAFTS = (                       # save key prefix, ValveTolerance, name
    ("camtunea", 1.75, "racing camshaft A"),
    ("camtuneb", 1.25, "racing camshaft B"),
    ("camtunec", 1.00, "racing camshaft C"),
    ("camtuned", 0.75, "racing camshaft D"),
    ("vin115", 2.00, "stock camshaft"),
)
# Combustion FSM: power x angle/15; below 5 retarded (x0.3), above 15 advanced (x0.75 + wear).
SPARK_MIN, SPARK_MAX, SPARK_GOOD = 5.0, 15.0, 14.5
# Repair shop settings (REPAIRSHOP/Jobs EngineAdjust / EngineTune).
SHOP = {"afr": (14.9, 14.2), "spark": (14.75, 14.96), "valves": ((5.75, 6.75), (5.0, 5.0))}
CARB_GOOD = (14.0, 15.0)
# Fan belt (alternator SettingRotation): wear = |setting - 1| / 200; above 6 the belt comes off.
BELT_IDEAL, BELT_GOOD, BELT_LOOSE = 1.0, 0.1, 6.0
# Inspection: |tie rod setting| <= 0.1 for each front wheel.
ALIGN_MAX = 0.1

GOOD, WARN, BAD, NONE = "good", "warn", "bad", "none"
STYLE = {
    GOOD: "background-color: green; color: white; padding: 2px;",
    WARN: "background-color: #c77c00; color: white; padding: 2px;",
    BAD: "background-color: red; color: white; padding: 2px;",
    NONE: "background-color: gray; color: white; padding: 2px;",
}

# Order of the valves in VIN1110VLV: the rockers go exhaust, intake, exhaust, intake...
# (Rocker1Exh, Rocker2In, ... and the repair shop writes them in that order).
VALVE_KEYS = [(f"Cylinder {i // 2 + 1} {'exhaust' if i % 2 == 0 else 'intake'}", f"valve{i}")
              for i in range(8)]


class TuningTab(QWidget):
    """Tuning Tab"""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.status_labels = {}
        self.value_buttons = {}
        self.names = {}
        self.init_ui()

    # ---------------------------------------------------------------- UI
    def init_ui(self):
        main_layout = QHBoxLayout()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        self.grid_layout = QGridLayout(scroll_content)
        self.grid_layout.setAlignment(Qt.AlignTop)
        self.grid_layout.setVerticalSpacing(0)
        self.grid_layout.setHorizontalSpacing(10)
        self.populate_list()
        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll, 2)

        info_scroll = QScrollArea()
        info_scroll.setWidgetResizable(True)
        info_label = QLabel(self.info_text())
        info_label.setWordWrap(True)
        info_label.setAlignment(Qt.AlignTop)
        info_label.setTextFormat(Qt.RichText)
        info_label.setMargin(6)
        info_scroll.setWidget(info_label)
        main_layout.addWidget(info_scroll, 1)

        self.setLayout(main_layout)

    def info_text(self):
        tol, cam = self.valve_tolerance()
        cam_line = (f"Installed: <b>{cam}</b>, tolerance &plusmn;{tol:.2f} "
                    f"(good: {VALVE_TARGET - tol:.2f} - {VALVE_TARGET + tol:.2f})."
                    if cam else "No camshaft installed (stock tolerance is &plusmn;2.00).")
        adj, tune = SHOP["valves"]
        return (
            "Click a value to edit it. Limits are taken from the game's engine logic.<br><br>"
            f"<b>Valves</b>: every clearance targets <b>{VALVE_TARGET:.2f}</b>. The tolerance "
            "depends on the camshaft: stock &plusmn;2.00, racing A &plusmn;1.75, B &plusmn;1.25, "
            f"C &plusmn;1.00, D &plusmn;0.75. {cam_line} Inside the tolerance there is no effect "
            "at all. Smaller = <i>loose</i>: spitting and backfires. Bigger = <i>tight</i>: valve "
            f"knock, camshaft wear, more friction. Fleetari sets {adj[0]:.2f}/{adj[1]:.2f} "
            f"(engine adjust) or {tune[0]:.2f}/{tune[1]:.2f} (tune-up).<br><br>"
            f"<b>Distributor (spark timing)</b>: power is multiplied by angle/15, so "
            f"<b>{SPARK_MAX:.1f}</b> is the best. Above {SPARK_MAX:.0f}: advanced, pinging and "
            f"piston wear. Below {SPARK_MIN:.0f}: retarded, only 30% power. Fleetari sets "
            f"{SHOP['spark'][0]} / {SHOP['spark'][1]}. A loose distributor (bolt tightness "
            "below 8) slowly drifts. Turbo boost retard is added to the angle.<br><br>"
            "<b>Carburettor</b>: the save keeps the carb <i>setting</i>, not the AFR. The game "
            "turns it into the AFR with the throttle, engine temperature and choke. On the AFR "
            "gauge: above 16.3 lean (knock, piston wear, heat), below 14.05 rich (more power and "
            "fuel; fails the emissions check of the inspection). Fleetari sets "
            f"{SHOP['afr'][0]} (adjust) or {SHOP['afr'][1]} (tune-up).<br><br>"
            "<b>Cam timing</b> (crank angle - cam angle): must be <b>0</b> (&plusmn;1). "
            "+5 = spitting, -5 = backfires, anything else bends the valves (engine damage). "
            "The pulleys turn in 5&deg; steps.<br><br>"
            f"<b>Fan belt</b> (alternator setting): <b>{BELT_IDEAL:.1f}</b> is ideal. The further "
            "from 1.0, the faster the belt wears; a loose belt squeals. Above "
            f"{BELT_LOOSE:.0f} the belt is off / can be taken off.<br><br>"
            f"<b>Wheel alignment</b> (tie rods): the inspection passes when each front wheel is "
            f"within &plusmn;{ALIGN_MAX}. Best is 0.<br><br>"
            "<b>Damage vectors</b>: 0, 0, 0 = no bent axle / wheel."
        )

    def populate_list(self):
        tuning_keys = [("Distributor spark timing", "sparktiming")] + VALVE_KEYS + [
            ("Carburettor mixture setting", "airfuelratio"),
            ("Cam timing (crank - cam)", "timingalignment"),
            ("Fan belt tension", "fanbeltt"),
            ("Front left wheel alignment", "front_left_alignment"),
            ("Front right wheel alignment", "front_right_alignment"),
            ("Rear axle damage vector", "wheelaxledamagevector"),
            ("Front left wheel damage vector", "wheelfldamagevector"),
            ("Front right wheel damage vector", "wheelfrdamagevector"),
        ]
        for row, (name, key) in enumerate(tuning_keys):
            self.add_tuning_item(row, name, key)

    def add_tuning_item(self, row, name, key):
        self.names[key] = name
        self.grid_layout.addWidget(QLabel(name), row, 0)

        status_lbl = QLabel()
        status_lbl.setAlignment(Qt.AlignCenter)
        self.grid_layout.addWidget(status_lbl, row, 1)
        self.status_labels[key] = status_lbl

        val_btn = QPushButton()
        val_btn.setStyleSheet("text-align: left; padding: 2px;")
        val_btn.clicked.connect(lambda: self.edit_value(key, val_btn, status_lbl))
        self.grid_layout.addWidget(val_btn, row, 2)
        self.value_buttons[key] = val_btn

        current_val = self.get_value(key)
        val_btn.setText(self.format_value(current_val))
        val_btn.setEnabled(current_val is not None)
        if current_val is None:
            val_btn.setToolTip("The part is not installed in this save.")
        self.update_status(key, current_val, status_lbl)

    @staticmethod
    def format_value(value):
        if value is None:
            return "-"
        if isinstance(value, Vector3):
            return f"({round(value.x, 3)}, {round(value.y, 3)}, {round(value.z, 3)})"
        try:
            return str(round(float(value), 3))
        except (TypeError, ValueError):
            return str(value)

    # ------------------------------------------------------------ status
    def evaluate(self, key, value):
        """(text, level, tooltip) for a value, by the game's rules."""
        if value is None:
            return "No part", NONE, "The part is not installed in this save."
        if isinstance(value, Vector3):
            ok = value.x == 0.0 and value.y == 0.0 and value.z == 0.0
            return ("Good", GOOD, "") if ok else ("Bent", BAD, "Not zero: the axle / wheel is damaged.")
        try:
            v = float(value)
        except (TypeError, ValueError):
            return "Unknown", NONE, ""

        if key.startswith("valve"):
            tol, cam = self.valve_tolerance()
            lo, hi = VALVE_TARGET - tol, VALVE_TARGET + tol
            tip = f"Good: {lo:.2f} - {hi:.2f} ({cam or 'stock camshaft'})"
            if v < lo:
                return "Loose", BAD, tip + ". Too loose: spitting / backfires."
            if v > hi:
                return "Tight", BAD, tip + ". Too tight: valve knock, camshaft wear."
            return "Good", GOOD, tip
        if key == "sparktiming":
            tip = f"Best {SPARK_MAX:.1f}; power x angle/15."
            if v < SPARK_MIN:
                return "Retarded", BAD, tip + f" Below {SPARK_MIN:.0f}: only 30% power."
            if v > SPARK_MAX:
                return "Advanced", BAD, tip + f" Above {SPARK_MAX:.0f}: pinging, piston wear."
            if v < SPARK_GOOD:
                return "Low power", WARN, tip + f" Now {v / SPARK_MAX:.0%} power."
            return "Good", GOOD, tip
        if key == "airfuelratio":
            lo, hi = CARB_GOOD
            tip = (f"Fleetari sets {SHOP['afr'][0]} (adjust) / {SHOP['afr'][1]} (tune-up). "
                   "The real AFR also depends on throttle, temperature and choke.")
            if lo <= v <= hi:
                return "Good", GOOD, tip
            return ("Rich?" if v < lo else "Lean?"), WARN, tip
        if key == "timingalignment":
            if abs(v) <= 1.0:
                return "Good", GOOD, "Crank and cam are aligned."
            if abs(v - 5.0) <= 1.0:
                return "Spits", BAD, "One step (+5) off: the engine spits."
            if abs(v + 5.0) <= 1.0:
                return "Backfires", BAD, "One step (-5) off: the engine backfires."
            return "Damage", BAD, "Off by more than one step: the valves hit the pistons."
        if key == "fanbeltt":
            tip = f"Ideal {BELT_IDEAL:.1f}; the belt wears faster the further from it."
            if v > BELT_LOOSE:
                return "Off", BAD, tip + f" Above {BELT_LOOSE:.0f} the belt is loose / off."
            if abs(v - BELT_IDEAL) <= BELT_GOOD:
                return "Good", GOOD, tip
            return ("Loose" if v > BELT_IDEAL else "Tight"), WARN, tip
        if key in ("front_left_alignment", "front_right_alignment"):
            tip = f"Inspection passes within +-{ALIGN_MAX}."
            return ("Good", GOOD, tip) if abs(v) <= ALIGN_MAX else ("Bad", BAD, tip)
        return "Unknown", NONE, ""

    def update_status(self, key, value, label):
        text, level, tip = self.evaluate(key, value)
        label.setText(text)
        label.setStyleSheet(STYLE[level])
        label.setToolTip(tip)

    # ------------------------------------------------------------ helpers
    def _installed(self, prefix):
        """Save key bases (without the 3-letter suffix) of installed parts with this prefix."""
        out = []
        for key in self.data.keys():
            low = key.lower()
            if low.endswith("aid") and low.startswith(prefix):
                try:
                    if int(self.data[key]["value"]) > 0:
                        out.append(key[:-3])
                except (TypeError, ValueError, KeyError):
                    pass
        return out

    def valve_tolerance(self):
        """(tolerance, camshaft name) of the installed camshaft; (2.0, None) if none."""
        for prefix, tol, name in CAMSHAFTS:
            if self._installed(prefix):
                return tol, name
        return 2.0, None

    @staticmethod
    def _float(val):
        if isinstance(val, (int, float)):
            return float(val)
        try:
            return float(str(val).replace("float(", "").replace(")", ""))
        except ValueError:
            return 0.0

    # ------------------------------------------------------------ getters
    def get_sparktiming(self):
        for key in self._installed("vin131"):
            if f"{key}DT1" in self.data:
                return self.data[f"{key}DT1"]["value"]
        return None

    def get_cam(self, num):
        vlv = self.data.get("VIN1110VLV")
        if not vlv or num >= len(vlv["value"]):
            return None
        return self._float(vlv["value"][num])

    def get_airfuelratio(self):
        for key in self._installed("vin113") + self._installed("carb2brl"):
            if f"{key}DT1" in self.data:
                return self.data[f"{key}DT1"]["value"]
        for key in self._installed("carb4brl"):
            vals = [self.data[f"{key}DT{i}"]["value"] for i in range(1, 5) if f"{key}DT{i}" in self.data]
            if vals:
                return sum(vals) / len(vals)
        return None

    def get_timingalignment(self):
        """Crank angle - cam angle, in -180..180 (the game's AngleTiming)."""
        if "TimingCam" not in self.data or "TimingCrank" not in self.data:
            return None
        diff = float(self.data["TimingCrank"]["value"]) - float(self.data["TimingCam"]["value"])
        return (diff + 180.0) % 360.0 - 180.0

    def get_fanbeltt(self):
        for key in self._installed("vin133") + self._installed("alternator0"):
            if f"{key}DAT" in self.data:
                return self.data[f"{key}DAT"]["value"]
        return None

    def get_alignment(self, num):
        suffix = "TLS" if num == 0 else "TRS"
        for key in self._installed("vin209"):
            if f"{key}{suffix}" in self.data:
                return self.data[f"{key}{suffix}"]["value"]
        return None

    def get_vector_value(self, num):
        name = ("WheelAxleDamageVector", "WheelFLDamageVector", "WheelFRDamageVector")[num]
        return self.data[name]["value"] if name in self.data else None

    def get_value(self, key):
        if key.startswith("valve"):
            return self.get_cam(int(key[5:]))
        getters = {
            "sparktiming": self.get_sparktiming,
            "airfuelratio": self.get_airfuelratio,
            "timingalignment": self.get_timingalignment,
            "fanbeltt": self.get_fanbeltt,
            "front_left_alignment": lambda: self.get_alignment(0),
            "front_right_alignment": lambda: self.get_alignment(1),
            "wheelaxledamagevector": lambda: self.get_vector_value(0),
            "wheelfldamagevector": lambda: self.get_vector_value(1),
            "wheelfrdamagevector": lambda: self.get_vector_value(2),
        }
        return getters[key]() if key in getters else None

    # ------------------------------------------------------------ setters
    def set_value(self, key, value):
        if key.startswith("valve"):
            self.set_cam(int(key[5:]), value)
            return
        setters = {
            "sparktiming": self.set_sparktiming,
            "airfuelratio": self.set_airfuelratio,
            "timingalignment": self.set_timingalignment,
            "fanbeltt": self.set_fanbeltt,
            "front_left_alignment": lambda v: self.set_alignment(0, v),
            "front_right_alignment": lambda v: self.set_alignment(1, v),
            "wheelaxledamagevector": lambda v: self.set_vector_value(0, v),
            "wheelfldamagevector": lambda v: self.set_vector_value(1, v),
            "wheelfrdamagevector": lambda v: self.set_vector_value(2, v),
        }
        if key in setters:
            setters[key](value)

    def set_sparktiming(self, value):
        for key in self._installed("vin131"):
            if f"{key}DT1" in self.data:
                self.data[f"{key}DT1"]["value"] = value

    def set_cam(self, num, value):
        self.data["VIN1110VLV"]["value"][num] = f"float({value})"

    def set_airfuelratio(self, value):
        for key in self._installed("vin113") + self._installed("carb2brl"):
            if f"{key}DT1" in self.data:
                self.data[f"{key}DT1"]["value"] = value
        for key in self._installed("carb4brl"):
            for i in range(1, 5):
                if f"{key}DT{i}" in self.data:
                    self.data[f"{key}DT{i}"]["value"] = value

    def set_timingalignment(self, value):
        """Keep the cam where it is and turn the crank so that crank - cam = value."""
        cam = float(self.data["TimingCam"]["value"])
        self.data["TimingCrank"]["value"] = (cam + value) % 360.0

    def set_fanbeltt(self, value):
        for key in self._installed("vin133") + self._installed("alternator0"):
            if f"{key}DAT" in self.data:
                self.data[f"{key}DAT"]["value"] = value

    def set_alignment(self, num, value):
        suffix = "TLS" if num == 0 else "TRS"
        for key in self._installed("vin209"):
            if f"{key}{suffix}" in self.data:
                self.data[f"{key}{suffix}"]["value"] = value

    def set_vector_value(self, num, vec3):
        name = ("WheelAxleDamageVector", "WheelFLDamageVector", "WheelFRDamageVector")[num]
        if name in self.data:
            self.data[name]["value"] = vec3

    # ------------------------------------------------------------ editing
    def edit_value(self, key, button, status_label):
        current_val = self.get_value(key)
        if current_val is None:
            return

        if isinstance(current_val, Vector3):
            from ui.dialogs.edit_vector_dialog import EditVectorDialog
            dialog = EditVectorDialog(current_val, self)
            if dialog.exec_():
                new_vec = dialog.get_data()
                self.set_value(key, new_vec)
                button.setText(self.format_value(new_vec))
                self.update_status(key, new_vec, status_label)
            return

        new_val, ok = QInputDialog.getDouble(self, "Edit Value", f"New value for {self.names.get(key, key)}:",
                                             float(current_val), -10000, 10000, 3)
        if ok:
            self.set_value(key, new_val)
            shown = self.get_value(key)
            button.setText(self.format_value(shown))
            self.update_status(key, shown, status_label)
