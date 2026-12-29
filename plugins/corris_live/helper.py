"""Corris Live: Start Helper and Fixing Guide, two windows on the RUNNING game only.

Start Helper follows the starter in real time and says the next step: turn the key, wait for
the fuel pump, prime with the gas pedal, pull the choke, crank, keep cranking, stop. It reads
the simulation FSMs the game mod streams (starter, fuel, mixture) and the findings of the
Car Diagnostics core on the live car.

Fixing Guide lists what keeps the car from starting, each line with a "?" (what it means and
what to do in the game) and a mark that turns green by itself once the game state is fixed.

The rules come from the PlayMaker FSMs of the Corris simulation (starter, FuelLine, Mixture).
Variable names are the FSM variable names; a value the game does not send stays unknown and
its step is skipped.
"""

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QFont
from PyQt5.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QProgressBar, QPushButton,
    QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

# thresholds from the game's FSMs
AFR_RICH, AFR_LEAN = 10.0, 15.1
CHOKE_OFF, CHOKE_FULL = 1.0, 2.0
CHOKE_STEP = 14.7 / 3.2
CARB_RESERVE_MIN = 0.095
COLD_ENGINE = 3.0
CHAMBER_LOW, CHAMBER_HIGH = 12.0, 20.0
PRIME_MIN = 3.0                 # each press and release of the gas pedal: +3 .. 4.5
STARTER_LIMIT = 91.0            # StarterVoltageLimit
STARTER_DRAIN = 0.5             # charge per second while cranking (0.0094 a frame at 60 FPS)

CRANKING = {"Prepare starting", "Turn key", "Fuel Mixture", "Start or not", "Start engine",
            "Crank up"}
REFRESH_MS = 250

COLORS = {"go": "#3c9a5f", "wait": "#e0a030", "stop": "#d9534f", "fix": "#d9534f",
          "ok": "#3c9a5f", "idle": ""}


def _num(d, *names):
    for n in names:
        v = d.get(n)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(v)
    return None


def _bool(d, name):
    v = d.get(name)
    return v if isinstance(v, bool) else None


def _on(d):
    """The FSM runs now (mod 0.4 sends "_on"; older mods: it has an active state)."""
    if not d:
        return False
    return d["_on"] is True if "_on" in d else bool(d.get("state"))


def _car_value(car, key):
    v = (car or {}).get(key)
    v = v.get("value") if isinstance(v, dict) else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _installed(car, family):
    """Key base of the installed part of a family (e.g. CARBATTERY0 -> CARBATTERY02):
    the one with AID 1 (in the car)."""
    for k, v in (car or {}).items():
        if k.startswith(family) and k.endswith("AID") and isinstance(v, dict) and v.get("value") == 1:
            base = k[:-3]
            if base[len(family):].isdigit():
                return base
    return None


def air_density(temp):
    """FSM Mixture: 0.36 + (EngineTemp + 50) / 200, clamped to 0.9 .. 1.1."""
    if temp is None:
        return 0.9
    return max(0.9, min(1.1, 0.36 + (temp + 50.0) / 200.0))


def afr_formula(setting, choke, ad, r):
    return 14.7 * ((setting + r) / (ad * 11.7) - choke / 3.2)


def read_state(view):
    """The values the advice needs, each from where it is true now.

    The simulation FSMs sleep (no state, old or default values) when they are not needed,
    e.g. with the car far away; then the values the game would save are used (they are
    always live: battery DA1, CarbChamber, SettingChoke, the carburettor's DT1) and the
    mixture comes from the game's own formula."""
    live = view.get("live") or {}
    car = view.get("carparts") or {}
    st, fuel, mix = live.get("starter") or {}, live.get("fuel") or {}, live.get("mixture") or {}
    glob = live.get("globals") or {}
    s = {"state": st.get("state", ""), "fuel_on": _on(fuel), "mix_on": _on(mix)}
    s["cranking"] = s["state"] in CRANKING
    s["temp"] = _num(glob, "EngineTemp")
    if s["temp"] is None and s["fuel_on"]:
        s["temp"] = _num(fuel, "EngineTemp")         # older mods sent it with the fuel FSM
    s["cold"] = s["temp"] is not None and s["temp"] <= COLD_ENGINE
    s["choke"] = _car_value(car, "SettingChoke")
    if s["choke"] is None:
        s["choke"] = _num(mix, "Choke")
    carb = _installed(car, "VIN113")
    s["setting"] = _car_value(car, carb + "DT1") if carb else None
    if s["setting"] is None and s["mix_on"]:
        s["setting"] = _num(mix, "CarbSetting")
    s["ad"] = air_density(s["temp"])
    s["throttle"] = _num(mix, "Throttle") if s["mix_on"] else None
    s["afr"] = s["afr_lo"] = s["afr_hi"] = None
    s["afr_live"] = False
    if s["mix_on"] and _num(mix, "AirFuelMixture") is not None:
        # the game's AFR jumps every 0.2 s (random part): the window passes a 3 s average
        afr = view.get("afr_smooth") or _num(mix, "AirFuelMixture")
        s["afr"] = s["afr_lo"] = s["afr_hi"] = afr
        s["afr_live"] = True
    elif s["setting"] is not None and s["choke"] is not None:
        thr = min(1.1, max(0.0, s["throttle"] or 0.0))
        s["afr_lo"] = afr_formula(s["setting"], s["choke"], s["ad"], thr)
        s["afr_hi"] = afr_formula(s["setting"], s["choke"], s["ad"], 1.1)
        s["afr"] = (s["afr_lo"] + s["afr_hi"]) / 2
    s["chamber"] = _num(fuel, "FuelChamber") if s["fuel_on"] else None
    if s["chamber"] is None:
        s["chamber"] = _car_value(car, "CarbChamber")
    s["reserve"] = _num(fuel, "CarbReserve") if s["fuel_on"] else None
    s["limit"] = _num(st, "StarterVoltageLimit") or STARTER_LIMIT
    # the starter copies the charge only while cranking; otherwise: battery + cold correction
    batt = _installed(car, "CARBATTERY0")
    charge = _car_value(car, batt + "DA1") if batt else None
    if charge is not None and s["temp"] is not None:
        charge += max(-20.0, min(-0.1, s["temp"]))
    if s["cranking"] and _num(st, "Charge") is not None:
        charge = _num(st, "Charge")
    s["charge"] = charge
    s["acc"] = _bool(st, "ACC")
    s["electrics_ok"] = _bool(st, "ElectricsOK") if s["acc"] else None
    s["rpm"] = _num(glob, "RPM")
    if s["rpm"] is None:
        s["rpm"] = _num(st, "RPM")
    # game bug: a save made with the engine running loads with RPM still at its old value;
    # the engine then heats up by itself until the starter is used once
    s["rpm_stuck"] = (s["rpm"] is not None and s["rpm"] > 50 and not s["cranking"]
                      and s["state"] in ("Wait for start", "Wait", "ACC"))
    return s


def carb_setting_range(air_density):
    """Mixture screw values (CarbSetting) that give 10 - 15.1 at full choke for every random
    part r of the formula (0 .. 1.1): AFR = 14.7 * ((S + r) / (AD * 11.7) - Choke / 3.2)."""
    k = air_density * 11.7
    low = (AFR_RICH / 14.7 + CHOKE_FULL / 3.2) * k
    high = (AFR_LEAN / 14.7 + CHOKE_FULL / 3.2) * k - 1.1
    return low, high


RPM_STUCK_NOTE = (" Game bug: the engine speed is stuck at {rpm:.0f} rpm since loading, so the"
                  " engine heats up by itself; turning the key to START once resets it.")


def advice(D, view):
    a = _advice(D, view)
    if view.get("active"):
        s = read_state(view)
        if s["rpm_stuck"]:
            a["detail"] += RPM_STUCK_NOTE.format(rpm=s["rpm"])
    return a


def _advice(D, view):
    """The next step for the driver: dict(level, title, detail, progress, guide).
    level: go / wait / stop / fix / ok / idle. progress: (value, maximum, text) or None.
    guide: True when the Fixing Guide is the way forward."""
    if not view["active"]:
        return dict(level="idle", title="Live View is not active",
                    detail=view["status"] or "Start the game with the MWE Live View mod and load"
                    " your save; this window follows the car by itself.", progress=None, guide=False)
    s = read_state(view)
    state, temp, cold = s["state"], s["temp"], s["cold"]
    afr, choke, chamber, reserve = s["afr"], s["choke"], s["chamber"], s["reserve"]
    charge, limit, rpm = s["charge"], s["limit"], s["rpm"]
    temp_txt = f"Engine {temp:.1f} °C. " if temp is not None else ""
    afr_word = "AFR" if s["afr_live"] else "expected AFR"

    if state == "Running":
        # one steady title; the choke advice is in the text (the AFR swings around the edge)
        choked = choke is not None and choke > CHOKE_OFF + 0.05
        if s["afr_live"] and afr < AFR_RICH + 0.8 and choked:
            detail = (f"{temp_txt}The mixture is getting rich (AFR {afr:.1f}): push the choke in"
                      " a little (right mouse button on the knob).")
        elif choked:
            detail = temp_txt + "Let it warm up; push the choke in gradually as it warms."
        else:
            detail = temp_txt + "All good."
        return dict(level="ok", title="The engine is running", detail=detail, progress=None,
                    guide=False)

    blockers = [f for f in view["findings"]
                if f.severity == D.BLOCKER and not f.id.startswith(("live.", "value."))]
    if state == "Broken starter":
        return dict(level="stop", title="The starter jammed: release the key",
                    detail="A worn starter (wear 25 or less) fails some tries. Release the key"
                    " and turn it again; replace the starter for a sure start.",
                    progress=None, guide=False)
    if state == "No Flywheel":
        return dict(level="fix", title="The starter spins but turns nothing",
                    detail="There is no flywheel. Release the key and install it.",
                    progress=None, guide=True)
    if blockers:
        first = blockers[0]
        more = f" and {len(blockers) - 1} more" if len(blockers) > 1 else ""
        return dict(level="fix", title="The car cannot start in this state",
                    detail=f"{first.title}{more}. Open the Fixing Guide: it shows what to do"
                    " and ticks each point off as you fix it in the game.",
                    progress=None, guide=True)

    cranking = s["cranking"]
    if s["acc"] is False and not cranking:
        return dict(level="go", title="Turn the key to ON",
                    detail="One step, not to START yet: the fuel pump starts filling the"
                    " carburettor." + (" " + temp_txt if temp_txt else ""),
                    progress=None, guide=False)
    if s["electrics_ok"] is False:
        return dict(level="fix", title="No power on the dashboard",
                    detail="The key is on but the electrics are not OK: the battery is flat or"
                    " its wires are not connected and tightened. See the Fixing Guide.",
                    progress=None, guide=True)

    # the battery: the starter lets go at the limit (91; the cold takes up to 20 off the charge)
    if charge is not None and charge <= limit + 0.5:
        return dict(level="stop" if cranking else "fix",
                    title="The battery is too weak to crank",
                    detail=f"Charge {charge:.1f} (cold included), the starter needs over"
                    f" {limit:g}. Charge the battery on a charger or put in a charged one.",
                    progress=None, guide=True)
    crank_left = (charge - limit) / STARTER_DRAIN if charge is not None else None
    crank_txt = (f" The battery lasts about {crank_left:.0f} s of cranking."
                 if crank_left is not None else "")

    # the mixture screw: with full choke every random part must land in 10 - 15.1
    if s["setting"] is not None:
        low, high = carb_setting_range(s["ad"])
        if not low <= s["setting"] <= high:
            richer = s["setting"] > high
            return dict(level="stop" if cranking else "fix",
                        title=f"Turn the mixture screw {'richer' if richer else 'leaner'}",
                        detail=f"Carburettor setting {s['setting']:.2f}; at this temperature it"
                        f" must be {low:.2f} - {high:.2f} to start with full choke (a lower"
                        " setting is richer).", progress=None, guide=True)

    full = None
    if afr is not None and choke is not None:
        full = afr - CHOKE_STEP * (CHOKE_FULL - choke)
    full_txt = f" (about {full:.1f} then)" if full is not None else ""

    if cranking:
        if crank_left is not None and crank_left < 6:
            return dict(level="stop", title="Stop cranking: the battery is nearly flat",
                        detail=f"Charge {charge:.1f}, the starter stops at {limit:g}. Release the"
                        " key and charge the battery.", progress=None, guide=False)
        if afr is not None and afr > AFR_LEAN:
            return dict(level="stop", title="Release the key and pull the choke out",
                        detail=f"The mixture is lean ({afr_word} {afr:.1f}, needs 10 - 15.1)."
                        f" Pull the choke out fully{full_txt}, then crank again.",
                        progress=None, guide=False)
        if afr is not None and afr < AFR_RICH:
            return dict(level="stop", title="Release the key and push the choke in a little",
                        detail=f"The mixture is rich ({afr_word} {afr:.1f}, needs 10 - 15.1).",
                        progress=None, guide=False)
        if reserve is not None and reserve < CARB_RESERVE_MIN:
            return dict(level="go", title="Keep cranking: the fuel pump is filling the carburettor",
                        detail=f"The start needs the reserve full first.{crank_txt}",
                        progress=(reserve, CARB_RESERVE_MIN, "fuel reserve"), guide=False)
        if cold and chamber is not None and chamber > CHAMBER_HIGH:
            thr = s["throttle"]
            pedal = "" if thr is None or thr >= 0.95 else " Push the gas pedal fully down."
            return dict(level="go", title="Keep cranking with the gas fully down",
                        detail=f"Clearing the flooded carburettor (chamber {chamber:.1f}, must"
                        f" fall to 20).{pedal}{crank_txt}", progress=None, guide=False)
        if cold and chamber is not None and chamber < CHAMBER_LOW:
            return dict(level="go", title="Keep cranking: the carburettor is filling",
                        detail=f"Chamber {chamber:.1f} of 12.{crank_txt}",
                        progress=(chamber, CHAMBER_LOW, "carburettor chamber"), guide=False)
        if state == "Start or not":
            return dict(level="go", title="Keep cranking: fuel is OK, waiting for it to fire",
                        detail="If it does not catch within a few seconds, check the ignition"
                        f" and the cylinders in Car Diagnostics.{crank_txt}",
                        progress=None, guide=False)
        rpm_txt = f" ({rpm:.0f} rpm)" if rpm is not None else ""
        return dict(level="go", title="Keep cranking", detail=f"The starter turns{rpm_txt}."
                    f"{crank_txt}", progress=None, guide=False)

    # key on, not cranking: prepare (the fuel pump fills the reserve meanwhile)
    if cold and chamber is not None and chamber < CHAMBER_LOW:
        presses = max(1, int((CHAMBER_LOW - chamber) / PRIME_MIN + 0.999))
        return dict(level="go", title=f"Press and release the gas pedal: {presses} more",
                    detail=f"Chamber {chamber:.1f}, needs 12 - 20 on a cold engine. Each press"
                    " past about 11 % and release adds 3 - 4.5.",
                    progress=(chamber, CHAMBER_LOW, "carburettor chamber"), guide=False)
    if cold and chamber is not None and chamber > CHAMBER_HIGH:
        return dict(level="go", title="Flooded: crank with the gas fully down",
                    detail=f"Chamber {chamber:.1f}, must fall to 20: each try with the pedal at"
                    f" the floor takes 1.6 off. Do not pump the pedal.{crank_txt}",
                    progress=None, guide=False)
    if afr is not None and afr > AFR_LEAN:
        choke_txt = f"Choke {choke:.2f} of 2, " if choke is not None else ""
        return dict(level="go", title="Pull the choke out fully",
                    detail=f"Hold the left mouse button on the choke knob. {choke_txt}"
                    f"{afr_word} {afr:.1f}{full_txt.replace(' then', ' at full choke')};"
                    " needs 10 - 15.1.",
                    progress=(choke - CHOKE_OFF, CHOKE_FULL - CHOKE_OFF, "choke")
                    if choke is not None else None, guide=False)
    if afr is not None and afr < AFR_RICH:
        return dict(level="go", title="Push the choke in a little",
                    detail=f"{afr_word} {afr:.1f}, needs 10 - 15.1 (right mouse button on the"
                    " knob).", progress=None, guide=False)
    if reserve is not None and reserve < CARB_RESERVE_MIN:
        return dict(level="wait", title="Wait: the fuel pump is filling the carburettor",
                    detail="About 8 s with a new pump, up to 16 s with a worn one; cranking"
                    " before that only drains the battery.",
                    progress=(reserve, CARB_RESERVE_MIN, "fuel reserve"), guide=False)
    afr_txt = f"{afr_word} {afr:.1f}. " if afr is not None else ""
    return dict(level="go", title="Ready: turn the key to START and hold it",
                detail=f"{temp_txt}{afr_txt}Do not touch the gas while cranking.{crank_txt}",
                progress=None, guide=False)


# ------------------------------------------------------------------ what to do, per finding

def howto(f):
    """What to do in the game for a finding (the "?" button)."""
    i = f.id
    if i.startswith("part.battery.charger"):
        return ("Take the battery off the charger, put it in the car, connect both battery"
                " wires and tighten their bolts.")
    if i.startswith("part."):
        return ("Install the part in its place and tighten all its bolts. A part that mounts on"
                " another one (for example on the engine block) needs that one installed first.")
    if i.startswith("wire.") and i.endswith(".bolts"):
        return ("Tighten the bolt(s) of this wire with the wrench size in the text (spanner, or a"
                " socket on the ratchet). Only the exact size turns the bolt.")
    if i.startswith("bolts."):
        return ("Take the wrench of the size in the text (spanner, or a socket on the ratchet;"
                " 'screwdriver' means the screwdriver), point at each loose bolt and scroll the"
                " mouse wheel until it stops: 8 turns is fully tight. Only the exact size turns"
                " the bolt. A part with no tight bolt at all is not held and can fall off.")
    if i.startswith("wire."):
        return ("Connect the wire: hold the wiring at its connection point and use it there."
                " Wires with a bolt also need that bolt tightened.")
    if i == "battery.charge":
        return ("Charge the battery on a battery charger (take it out of the car first) or put in"
                " a charged one. A cold engine needs more charge to crank. A battery that keeps"
                " going flat is old: replace it.")
    if i == "starter.wear":
        return ("A worn starter fails some tries: release the key and try again. Replace the"
                " starter for a sure start.")
    if i in ("fuel.empty", "fuel.low"):
        return "Fill the tank with petrol (jerry can or a fuel station)."
    if i in ("fuel.flooded", "live.chamber.flooded"):
        return ("Hold the gas pedal fully down (over 95 %) and crank: each try takes 1.6 off the"
                " chamber (the first press adds one more priming). Do not pump the pedal. Taking"
                " the spark plugs out does not help: without plugs the game stops its checks"
                " before it gets to that step.")
    if i in ("fuel.dry", "live.chamber.dry"):
        return ("Press and release the gas pedal a few times (each adds 3 - 4.5), with the key"
                " on. Cranking fills it too, but drains the battery.")
    if i == "live.mixture.lean":
        return ("Pull the choke out (hold the left mouse button on the knob; the right button"
                " pushes it in). On a cold engine pull it fully. If even full choke is not"
                " enough, turn the carburettor mixture screw richer (lower setting).")
    if i == "live.mixture.rich":
        return ("Push the choke in a little (right mouse button on the knob). If it is rich"
                " with the choke off, turn the mixture screw leaner (higher setting).")
    if i == "live.rpm.stuck":
        return ("Turn the key to START once (a short crank is enough): the game then resets the"
                " engine speed and stops heating the engine.")
    if i == "live.carb.reserve":
        return "Keep the key on and wait a few seconds: the fuel pump fills the carburettor."
    if i == "timing_belt.broken":
        return ("Replace the timing belt. Line up the timing marks of the crankshaft pulley and"
                " the camshaft gear before you fit the new belt.")
    if i == "crankshaft.broken":
        return "Replace the crankshaft (the engine has to come apart)."
    if i == "cylinders.pairs":
        return ("At least one of cylinders 1 / 4 and one of 2 / 3 must fire. Each needs its"
                " piston (wear 10 or more), its spark plug (wear 1 or more) and both its rockers"
                " tightened.")
    if i == "engine.timing":
        return ("Take the timing belt off, line up the marks of the crankshaft pulley and the"
                " camshaft gear, and fit the belt again.")
    if i.startswith("piston."):
        return "Replace the piston (the engine has to come apart)."
    if i.startswith("plug.") and i.endswith(".loose"):
        return "Tighten the spark plug fully."
    if i.startswith("plug."):
        return "Replace the spark plug."
    if i.startswith("rocker."):
        return "Tighten the rocker (valve cover off)."
    if i == "charging":
        return ("Install the alternator and the fan belt and connect the alternator and regulator"
                " wiring; otherwise the engine drains the battery.")
    if i.startswith("part.head_gasket") or i.startswith("head_gasket"):
        return "Install a (new) head gasket."
    if i.startswith(("save.", "value.")):
        return "A problem in the save file: fix it in the editor, not in the game."
    if f.fix is not None:
        return f"{f.fix.label}."
    return ""


# ------------------------------------------------------------------ windows

def _big(label, extra=6):
    font = QFont(label.font())
    font.setPointSize(font.pointSize() + extra)
    font.setBold(True)
    label.setFont(font)


class _LiveWindow(QDialog):
    """Base: refreshes from the plugin's view() while shown; can stay on top of the game."""

    def __init__(self, parent, title, view):
        super().__init__(parent)
        self.view_fn = view
        self.setWindowTitle(title)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.on_top = QCheckBox("Stay on top")
        self.on_top.toggled.connect(self._set_on_top)

    def _set_on_top(self, on):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self.show()

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start(REFRESH_MS)
        self.refresh()

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)


class Recorder:
    """While the Start Helper is open: the game values and the advice, twice a second, one
    JSON line each, so a start can be looked at afterwards (thresholds checked against the
    real game). Kept to about 20 MB (one older file .1)."""

    EVERY = 0.5
    LIMIT = 20 * 1024 * 1024

    def __init__(self, path):
        self.path = path
        self.last = 0.0

    def add(self, view, adv):
        import json, os, time
        if not self.path or not view["active"]:
            return
        now = time.time()
        if now - self.last < self.EVERY:
            return
        self.last = now
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            if os.path.isfile(self.path) and os.path.getsize(self.path) > self.LIMIT:
                os.replace(self.path, self.path + ".1")
            line = {"t": round(now, 2), "advice": adv["title"], "level": adv["level"],
                    "verdict": view["verdict"],
                    "findings": [[f.id, f.severity] for f in view["findings"]],
                    "live": view["live"]}
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        except (OSError, TypeError, ValueError):
            pass            # recording must never disturb the helper


class StartHelper(_LiveWindow):
    def __init__(self, parent, D, view, open_guide, log_path=None):
        super().__init__(parent, "Start Helper (Corris Live)", view)
        self.D = D
        self.open_guide = open_guide
        self.recorder = Recorder(log_path)
        self.resize(520, 260)
        lay = QVBoxLayout(self)
        self.title = QLabel()
        self.title.setWordWrap(True)
        _big(self.title)
        lay.addWidget(self.title)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        self.detail.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        lay.addWidget(self.detail, 1)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        lay.addWidget(self.bar)
        # always shown when known: fuel in the carburettor chamber (0 - 30; start 12 - 20 cold)
        self.chamber_bar = QProgressBar()
        self.chamber_bar.setRange(0, 300)
        self.chamber_bar.setTextVisible(True)
        lay.addWidget(self.chamber_bar)
        self.facts = QLabel()
        self.facts.setWordWrap(True)
        self.facts.setStyleSheet("color: #7f8c99;")
        lay.addWidget(self.facts)
        row = QHBoxLayout()
        self.guide_btn = QPushButton("Fixing Guide")
        self.guide_btn.clicked.connect(lambda: self.open_guide(self))
        row.addWidget(self.guide_btn)
        row.addWidget(self.on_top)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        row.addWidget(close)
        lay.addLayout(row)

    def _show_chamber(self, v):
        info = chamber_text(read_state(v)) if v.get("active") else None
        self.chamber_bar.setVisible(info is not None)
        if info is None:
            return
        text, color = info
        ch = read_state(v)["chamber"]
        self.chamber_bar.setValue(int(max(0.0, min(30.0, ch)) * 10))
        self.chamber_bar.setFormat(text)
        self.chamber_bar.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {color}; }}")

    def _smooth(self, v):
        """3 s average of the live AFR (the game's value jumps every 0.2 s)."""
        import time
        now = time.monotonic()
        mix = (v.get("live") or {}).get("mixture") or {}
        afr = _num(mix, "AirFuelMixture") if v.get("active") and _on(mix) else None
        hist = getattr(self, "_afr_hist", [])
        if afr is None:
            hist = []
        elif not hist or now - hist[-1][0] >= 0.15:
            hist.append((now, afr))
        hist = [h for h in hist if now - h[0] <= 3.0]
        self._afr_hist = hist
        if hist:
            v = dict(v, afr_smooth=sum(h[1] for h in hist) / len(hist))
        return v

    def refresh(self):
        v = self._smooth(self.view_fn())
        a = advice(self.D, v)
        self.recorder.add(v, a)
        self.title.setText(a["title"])
        self.title.setStyleSheet(f"color: {COLORS[a['level']]};" if COLORS[a["level"]] else "")
        self.detail.setText(a["detail"])
        p = a["progress"]
        self.bar.setVisible(p is not None)
        if p is not None:
            value, maximum, text = p
            frac = max(0.0, min(1.0, value / maximum)) if maximum else 0.0
            self.bar.setValue(int(frac * 1000))
            self.bar.setFormat(f"{text}: {frac:.0%}")
        self._show_chamber(v)
        self.guide_btn.setVisible(v["active"] and (a["guide"] or v["verdict"] == "no"))
        self.facts.setText(_facts(v) if v["active"] else "")


def chamber_text(s):
    """(text, colour) for the carburettor chamber gauge, or None when unknown."""
    ch = s["chamber"]
    if ch is None:
        return None
    where = "" if s["fuel_on"] else ", saved value"
    if not s["cold"] and s["temp"] is not None:
        return (f"Carburettor chamber {ch:.1f} of 30 (engine warm: not checked{where})", COLORS["ok"])
    if ch > CHAMBER_HIGH:
        return (f"Carburettor chamber {ch:.1f} of 30: FLOODED, must be 12 - 20{where}", COLORS["stop"])
    if ch < CHAMBER_LOW:
        return (f"Carburettor chamber {ch:.1f} of 30: dry, must be 12 - 20{where}", COLORS["wait"])
    return (f"Carburettor chamber {ch:.1f} of 30: OK (12 - 20){where}", COLORS["ok"])


def _facts(v):
    """One grey line of the values the advice used (saved = from the car's saved state, the
    simulation was asleep; expected = from the game's formula)."""
    s = read_state(v)
    parts = [f"starter {s['state'] or '-'}"]

    def add(label, val, fmt, note=""):
        if val is not None:
            parts.append(f"{label} {fmt.format(val)}{note}")
    add("engine °C", s["temp"], "{:.1f}")
    if s["afr"] is not None:
        parts.append(f"AFR {s['afr']:.1f}" if s["afr_live"] else
                     f"AFR {s['afr_lo']:.1f} - {s['afr_hi']:.1f} expected")
    add("choke", s["choke"], "{:.2f}")
    add("screw", s["setting"], "{:.2f}")
    add("chamber", s["chamber"], "{:.1f}", "" if s["fuel_on"] else " saved")
    add("reserve", s["reserve"], "{:.3f}")
    add("charge", s["charge"], "{:.1f}")
    add("rpm", s["rpm"], "{:.0f}")
    if not s["fuel_on"] or not s["mix_on"]:
        parts.append("simulation asleep")
    return " · ".join(parts)


class FixingGuide(_LiveWindow):
    """Checklist of what keeps the car from starting; marks turn green as the game state
    fixes them. The list keeps every point it has shown; new problems are added."""

    def __init__(self, parent, D, view):
        super().__init__(parent, "Fixing Guide (Corris Live)", view)
        self.D = D
        self.tracked = (D.BLOCKER, D.CHANCE, D.WARNING)
        self.items = {}         # finding id -> [QTreeWidgetItem, finding, done]
        self.resize(720, 480)
        lay = QVBoxLayout(self)
        self.head = QLabel()
        _big(self.head, 4)
        lay.addWidget(self.head)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["", "What is wrong", ""])
        self.tree.setRootIsDecorated(False)
        head = self.tree.header()
        head.setStretchLastSection(False)
        head.setSectionResizeMode(0, QHeaderView.Fixed)
        head.setSectionResizeMode(1, QHeaderView.Stretch)
        head.setSectionResizeMode(2, QHeaderView.Fixed)
        self.tree.setColumnWidth(0, 30)
        self.tree.setColumnWidth(2, 40)
        lay.addWidget(self.tree, 1)
        row = QHBoxLayout()
        restart = QPushButton("Start Over")
        restart.setToolTip("Forget the ticked points and list what is wrong now.")
        restart.clicked.connect(self.start_over)
        row.addWidget(restart)
        row.addWidget(self.on_top)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        row.addWidget(close)
        lay.addLayout(row)

    def start_over(self):
        self.items.clear()
        self.tree.clear()
        self.refresh()

    def refresh(self):
        v = self.view_fn()
        if not v["active"]:
            self.head.setText("Live View is not active")
            self.head.setStyleSheet("")
            self.status.setText((v["status"] or "") + "\nThe marks change only while the game is"
                                " connected.")
            return
        D = self.D
        now = {f.id: f for f in v["findings"] if f.severity in self.tracked}
        for f in sorted(now.values(), key=lambda f: f.step):
            if f.id not in self.items:
                self._add(f)
        open_blockers = 0
        for fid, entry in self.items.items():
            item, _, _ = entry
            f = now.get(fid)
            done = f is None
            if f is not None:
                entry[1] = f              # newest text (values change while you work)
                item.setText(1, f.title)
                if f.severity == D.BLOCKER:
                    open_blockers += 1
            entry[2] = done
            self._paint(item, entry[1], done)
        total = len(self.items)
        fixed = sum(1 for e in self.items.values() if e[2])
        verdict = v["verdict"]
        text = {"no": "Won't start yet", "maybe": "May not start", "yes": "Ready to start"}[verdict]
        self.head.setText(f"{text}: {fixed} of {total} fixed" if total else text)
        color = {"no": "#d9534f", "maybe": "#e0a030", "yes": "#3c9a5f"}[verdict]
        self.head.setStyleSheet(f"color: {color};")
        self.status.setText("Fix the points in the game; each mark turns green by itself."
                            if open_blockers or verdict != "yes" else
                            "Everything that blocked the start is fixed: use the Start Helper.")

    def _add(self, f):
        item = QTreeWidgetItem(["", f.title, ""])
        self.tree.addTopLevelItem(item)
        btn = QToolButton()
        btn.setText("?")
        btn.setFixedSize(30, 22)
        btn.setToolTip("What this means and how to fix it")
        btn.clicked.connect(lambda _=False, fid=f.id: self._explain(fid))
        self.tree.setItemWidget(item, 2, btn)
        self.items[f.id] = [item, f, False]

    def _paint(self, item, f, done):
        D = self.D
        if done:
            item.setText(0, "✔")
            color = QColor("#3c9a5f")
        else:
            item.setText(0, "✖" if f.severity == D.BLOCKER else "!")
            color = QColor({D.BLOCKER: "#d9534f", D.CHANCE: "#e0a030"}.get(f.severity, "#c9a227"))
        item.setForeground(0, color)
        item.setForeground(1, color if done else QColor(self.palette().text().color()))
        font = QFont(item.font(1))
        font.setStrikeOut(done)
        item.setFont(1, font)

    def _explain(self, fid):
        entry = self.items.get(fid)
        if not entry:
            return
        f, done = entry[1], entry[2]
        what = howto(f)
        text = (("Fixed.\n\n" if done else "") + f.detail
                + (f"\n\nWhat to do in the game:\n{what}" if what else ""))
        QMessageBox.information(self, f.title, text)
