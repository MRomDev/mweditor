"""Car diagnostics: why won't the Corris start, read from carparts.txt alone.

No UI here: diagnose(carparts) returns Findings, ordered the way the game checks them
(key -> electrics -> starter -> fuel -> combustion), then the things that do not stop the
engine from starting (charging, wear). The editor window and plugins build on this
(PluginAPI.diagnose).

Every rule comes from the game's own logic (PlayMaker FSMs Starter, Electrics, FuelLine and
Cylinders in level2); the research notes are mwe_data/research/parts_install/FINDINGS.md,
sections 10 (wiring) and 11 (starting). What only exists while the game runs (engine
temperature, air-fuel mixture, automatic gear selector) cannot be read from the save; such
points are reported as hints, never as certain causes. The outside temperature from
savefile.txt, when given, stands in for the engine temperature of a car that has stood.

A Finding may carry a Fix: plain key edits that apply_fix() writes into the loaded data.
Fixes only touch values whose meaning is known for sure (wires, bolts, charge, fuel, wear);
installing a missing part is left to the parts installer.
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional

from ui import bolt_data

# severities, most serious first
BLOCKER = "blocker"      # the engine cannot start
CHANCE = "chance"        # it may fail to start (random or depends on the cold)
WARNING = "warning"      # it starts, but something is wrong (no charging, damage)
INFO = "info"            # worth knowing (game state the save does not hold)
SEVERITIES = (BLOCKER, CHANCE, WARNING, INFO)

# systems, in the order the game checks them
SYSTEMS = {
    "electrics": "Electrics",
    "starter": "Starter",
    "fuel": "Fuel",
    "ignition": "Ignition",
    "engine": "Engine",
    "charging": "Charging",
    "bolts": "Bolts",
    "save": "Save data",
}

# thresholds from the game (FINDINGS section 11)
ELECTRICS_MIN_CHARGE = 84.0     # Electrics.VoltageLimit
STARTER_MIN_CHARGE = 91.0       # Starter.StarterVoltageLimit
COLD_PENALTY = 20.0             # charge minus engine temperature clamped to -20..-0.1
STARTER_SAFE_WEAR = 25.0        # at or below: each try works with chance wear * 0.04
PISTON_MIN_WEAR = 10.0
PLUG_MIN_WEAR = 1.0
PLUG_GOOD_WEAR = 10.0           # below: 50 % misfires
PLUG_TIGHT = 8.0                # below: 50 % misfires
BREAK_WEAR = 1.0                # timing belt, crankshaft: below = broken
FUEL_MIN = 0.2                  # litres; below the fuel line is empty
FUEL_LOW = 4.0                  # fuel lamp
FUEL_TANK_L = 54.0
CHAMBER_GOOD = 16.0             # CarbChamber on a cold engine: 16 +- 4 starts
CHAMBER_TOLERANCE = 4.0
WARM_ENGINE = 3.0               # degrees C; above it the carburettor check is skipped
TIMING_TOLERANCE = 1.0          # TimingCrank - TimingCam: 0 runs, +5 spits, -5 backfires
NEW_WEAR = 99.0                 # what fresh parts carry in real saves
FULL_BOLT = 8


@dataclass
class Edit:
    key: str
    type: str
    value: object


@dataclass
class Fix:
    label: str
    edits: List[Edit] = field(default_factory=list)


@dataclass
class Finding:
    id: str                       # stable id, e.g. "wire.WiringBatteryStarter"
    system: str                   # key of SYSTEMS
    severity: str                 # one of SEVERITIES
    title: str
    detail: str = ""
    keys: List[str] = field(default_factory=list)   # save keys involved
    fix: Optional[Fix] = None
    step: int = 0                 # order of the game's check; lower = checked first


# ------------------------------------------------------------------ parts of the car

@dataclass(frozen=True)
class PartKind:
    name: str
    prefixes: tuple               # every part that fits (alternatives)
    fixed: tuple = ()             # start parts saved under one fixed key (no counter)


KINDS = {
    "block": PartKind("Engine block", (), fixed=("VIN1010",)),
    "head": PartKind("Cylinder head", (), fixed=("VIN1110",)),
    "crankshaft": PartKind("Crankshaft", ("VIN102",)),
    "piston": PartKind("Piston", ("VIN103",)),
    "crank_pulley": PartKind("Crankshaft pulley", ("VIN105",)),
    "timing_belt": PartKind("Timing belt", ("VIN107",)),
    "aux_sprocket": PartKind("Aux shaft sprocket", ("VIN109",)),
    "aux_shaft": PartKind("Aux shaft", ("VIN110",)),
    "camshaft": PartKind("Camshaft", ("VIN115", "CAMTUNEa0", "CAMTUNEb0", "CAMTUNEc0", "CAMTUNEd0")),
    "rocker": PartKind("Rocker", ("VIN117",)),
    "flywheel": PartKind("Flywheel / flexplate", ("FLYWHEELa0", "FLYWHEELb0", "VIN120", "VIN138")),
    "starter": PartKind("Starter", ("VIN130",)),
    "distributor": PartKind("Distributor", ("VIN131",)),
    "alternator": PartKind("Alternator", ("VIN133", "ALTERNATOR0")),
    "head_gasket": PartKind("Head gasket", ("VIN134",)),
    "fuel_pump": PartKind("Fuel pump", ("VIN125", "FUELPUMP0")),
    "carburettor": PartKind("Carburettor", ("VIN113", "CARB2BRLa0", "CARB4BRLa0")),
    "gearbox": PartKind("Gearbox", ("GEARBOX5SPD", "VIN124", "VIN136")),
    "fuel_tank": PartKind("Fuel tank", ("VIN204",)),
    "coil": PartKind("Ignition coil", ("VIN212",)),
    "battery": PartKind("Battery", ("CARBATTERY0",)),
    "fan_belt": PartKind("Fan belt", ("FANBELT0",)),
    "spark_plug": PartKind("Spark plug", ("SPRKPLUG0",)),
}

# wires with bolts: name -> bolt count (FINDINGS section 10)
BOLTED_WIRES = {
    "WiringBatteryStarter": 1,
    "WiringBatteryHarness": 1,
    "WiringBatteryGround": 2,
    "WiringBlockGround": 2,
}
WIRE_NAMES = {
    "WiringBatteryStarter": "Battery - starter cable",
    "WiringBatteryHarness": "Battery + to harness",
    "WiringBatteryGround": "Battery - ground",
    "WiringIgnitionFusebox": "Ignition - fusebox",
    "WiringCoilHarness": "Ignition coil - harness",
    "WiringAlternatorRegulator": "Alternator - regulator",
    "WiringRegulatorHarness": "Regulator - harness",
    "WiringFueltank": "Fuel tank (gauge)",
}


@dataclass
class Part:
    key: str          # instance key without suffix, e.g. "VIN1031"
    prefix: str       # e.g. "VIN103" ("" for fixed start parts)
    number: int       # instance number (0 for fixed start parts)
    aid: int
    wear: Optional[float]
    tightness: Optional[float]
    loaded: bool      # the game spawns it (instance number within the counter)


def _num(v):
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    m = re.match(r"^\s*(?:int|float)?\(?\s*(-?[\d.eE+-]+)\s*\)?\s*$", str(v))
    try:
        return float(m.group(1)) if m else None
    except ValueError:
        return None


class Car:
    """Read-only view of carparts.txt data ({key: {"type", "value"}}). Keys are matched
    without regard to case, as the game's own keys vary in case between versions."""

    def __init__(self, data, all_loaded=False):
        self.data = data or {}
        self._keys = {k.upper(): k for k in self.data}
        self._parts = {}
        self.all_loaded = all_loaded    # live snapshot: every part listed exists in the game

    def key(self, key):
        """The real key as stored (any case), or None."""
        return self._keys.get(key.upper())

    def entry(self, key):
        k = self.key(key)
        e = self.data.get(k) if k else None
        return e if isinstance(e, dict) else None

    def value(self, key, default=None):
        e = self.entry(key)
        return e.get("value", default) if e else default

    def number(self, key, default=None):
        n = _num(self.value(key)) if self.entry(key) else None
        return default if n is None else n

    def flag(self, key):
        """A bool key; a key that is not there counts as False (the game does the same)."""
        v = self.value(key, False)
        return v is True or str(v).strip().lower() in ("true", "1", "bool(true)")

    def parts(self, kind):
        """Every live instance (has an AID key) of a part kind, installed or not."""
        if kind in self._parts:
            return self._parts[kind]
        pk = KINDS[kind]
        out = []
        for key in pk.fixed:
            if self.entry(key + "AID"):
                out.append(self._part(key, "", 0, True))
        for prefix in pk.prefixes:
            counter = self.number(prefix)
            pat = re.compile("^" + re.escape(prefix.upper()) + r"(\d+)AID$")
            for up in self._keys:
                m = pat.match(up)
                if not m:
                    continue
                n = int(m.group(1))
                base = self._keys[up][:-3]
                loaded = self.all_loaded or (counter is not None and 1 <= n <= counter)
                out.append(self._part(base, prefix, n, loaded))
        out.sort(key=lambda p: (p.prefix, p.number))
        self._parts[kind] = out
        return out

    def _part(self, base, prefix, n, loaded):
        aid = self.number(base + "AID", 0)
        return Part(base, prefix, n, int(aid), self.number(base + "WEA"),
                    self.number(base + "TGH"), loaded)

    def installed(self, kind, aid=None):
        """Loaded instances installed (AID > 0, or AID == aid for parts with several places)."""
        return [p for p in self.parts(kind)
                if p.loaded and (p.aid > 0 if aid is None else p.aid == aid)]

    def one(self, kind, aid=None):
        got = self.installed(kind, aid)
        return got[0] if got else None


# ------------------------------------------------------------------ fixes

def _bolts_edits(car, base, count=None):
    """All bolts of a part or wire to 8 and TGH = their sum."""
    blt = car.key(base + "BLT")
    n = count
    if n is None:
        cur = car.value(base + "BLT")
        n = len(cur) if isinstance(cur, list) else 0
    edits = []
    if n:
        edits.append(Edit(blt or base + "BLT", "LIST", [f"int({FULL_BOLT})"] * n))
    edits.append(Edit(car.key(base + "TGH") or base + "TGH", "FLOAT", float(FULL_BOLT * max(n, 1))))
    return edits


def _wire_fix(car, wire):
    edits = [Edit(car.key(wire) or wire, "BOOL", True)]
    if wire in BOLTED_WIRES:
        edits += _bolts_edits(car, wire, BOLTED_WIRES[wire])
    return Fix("Connect the wire" + (" and tighten its bolts" if wire in BOLTED_WIRES else ""), edits)


def _wear_fix(car, part, label="Make it as new (wear 99)"):
    return Fix(label, [Edit(car.key(part.key + "WEA") or part.key + "WEA", "FLOAT", NEW_WEAR)])


def apply_fix(data, fix):
    """Write a Fix into the loaded carparts data (in place). Returns an undo record for
    undo_fix(): [(key, previous entry copy or None when the key was new)]."""
    undo = []
    for e in fix.edits:
        entry = data.get(e.key)
        if isinstance(entry, dict):
            undo.append((e.key, dict(entry)))
            entry["value"] = e.value
            entry.setdefault("type", e.type)
        else:
            undo.append((e.key, None))
            data[e.key] = {"value": e.value, "type": e.type}
    return undo


def undo_fix(data, undo):
    """Put back what apply_fix() changed."""
    for key, old in reversed(undo):
        if old is None:
            data.pop(key, None)
        elif isinstance(data.get(key), dict):
            data[key].clear()
            data[key].update(old)
        else:
            data[key] = dict(old)


# ------------------------------------------------------------------ checks

class _Report:
    def __init__(self, car, weather=None):
        self.car = car
        self.weather = weather          # outside temperature from savefile.txt, if known
        self.items = []
        self.step = 0

    def next_step(self):
        self.step += 10

    def add(self, fid, system, severity, title, detail="", keys=(), fix=None):
        self.items.append(Finding(fid, system, severity, title, detail, list(keys), fix, self.step))

    def need_part(self, kind, system, why, aid=None, place="", severity=BLOCKER):
        """A finding (blocker by default) if no loaded instance of the kind is installed.
        Returns the part or None."""
        car = self.car
        p = car.one(kind, aid)
        if p:
            return p
        name = KINDS[kind].name + (f" {place}" if place else "")
        unloaded = [q for q in car.parts(kind) if not q.loaded and (q.aid == aid if aid else q.aid > 0)]
        detail = why
        if unloaded:
            detail += (f" {unloaded[0].key} is marked installed, but its number is above the part"
                       " counter, so the game never loads it (see Save data).")
        self.add(f"part.{kind}{'.' + str(aid) if aid else ''}", system, severity,
                 f"{name} is not installed", detail,
                 [q.key + "AID" for q in car.parts(kind)][:6])
        return None

    def need_wire(self, wire, system, bolted, why):
        car = self.car
        on = car.flag(wire)
        tight = (car.number(wire + "TGH", 0) or 0) >= 1
        name = WIRE_NAMES.get(wire, wire)
        if not on:
            self.add(f"wire.{wire}", system, BLOCKER, f"Wire not connected: {name}",
                     why, [wire], _wire_fix(car, wire))
        elif bolted and not tight:
            _key, entry = bolt_data.lookup(wire)
            tool = f" ({bolt_data.tools_text(entry[2])})" if entry else ""
            self.add(f"wire.{wire}.bolts", system, BLOCKER, f"Wire bolts loose: {name}",
                     why + f" It is connected, but its bolts{tool} are not tightened.",
                     [wire + "BLT", wire + "TGH"],
                     Fix("Tighten the bolts", _bolts_edits(car, wire, BOLTED_WIRES[wire])))


def _electrics(r):
    car = r.car
    r.next_step()
    batt = car.one("battery", aid=1)
    if not batt:
        charging = [p for p in car.parts("battery") if p.loaded and p.aid > 1]
        if charging:
            r.add("part.battery.charger", "electrics", BLOCKER, "The battery is on the charger",
                  "A battery stands on a battery charger, not in the car. Put it back in the car.",
                  [charging[0].key + "AID"])
        else:
            r.need_part("battery", "electrics", "Without a battery there is no power to turn the key.", aid=1)
    for wire, bolted in (("WiringBatteryHarness", True), ("WiringBatteryGround", True),
                         ("WiringIgnitionFusebox", False)):
        r.need_wire(wire, "electrics", bolted, "The dashboard gets no power without it.")
    if batt:
        charge = car.number(batt.key + "DA1")
        cmax = car.number(batt.key + "DA2") or 145.0
        if charge is not None:
            fix = Fix(f"Charge the battery ({cmax:g})",
                      [Edit(car.key(batt.key + "DA1") or batt.key + "DA1", "FLOAT", float(cmax))])
            keys = [batt.key + "DA1"]
            if charge <= STARTER_MIN_CHARGE:
                dead = charge <= ELECTRICS_MIN_CHARGE
                r.add("battery.charge", "electrics", BLOCKER,
                      "The battery is flat" if dead else "The battery is too weak to crank",
                      f"Charge {charge:.1f}: the game needs over {ELECTRICS_MIN_CHARGE:g} for power"
                      f" and over {STARTER_MIN_CHARGE:g} to turn the starter.", keys, fix)
            else:
                # the game takes the engine temperature (clamped to -20..-0.1) off the charge;
                # the save has no engine temperature, the outside one is the best guess
                if r.weather is None:
                    penalty, where = COLD_PENALTY, f"a cold engine takes up to {COLD_PENALTY:g} off it"
                else:
                    penalty = -max(-COLD_PENALTY, min(-0.1, r.weather))
                    where = (f"at {r.weather:.1f} C outside a cold engine takes about"
                             f" {penalty:.1f} off it")
                need = STARTER_MIN_CHARGE + penalty
                if charge <= need:
                    r.add("battery.charge", "electrics", CHANCE,
                          "The battery may be too weak in the cold",
                          f"Charge {charge:.1f}: enough on a warm engine, but {where} and the"
                          f" starter needs over {STARTER_MIN_CHARGE:g} (so about {need:.0f} here).",
                          keys, fix)


def _starter(r):
    car = r.car
    r.next_step()
    gb = car.one("gearbox")
    if gb and gb.prefix.upper() == "VIN136":
        r.add("gearbox.auto", "starter", INFO, "Automatic gearbox: the key works only in P or N",
              "The selector position is not in the save; check it in the game.", [gb.key + "AID"])
    r.next_step()
    r.need_part("block", "starter", "The starter does nothing while there is no engine in the car.")
    r.next_step()
    r.need_wire("WiringBatteryStarter", "starter", True, "The starter gets no current without it.")
    r.need_wire("WiringBatteryHarness", "starter", True, "The starter needs it bolted.")
    r.need_wire("WiringBatteryGround", "starter", False, "The starter needs the ground.")
    st = r.need_part("starter", "starter", "Nothing turns the engine over.")
    r.next_step()
    if st and st.wear is not None and st.wear <= STARTER_SAFE_WEAR:
        chance = max(0.0, min(1.0, st.wear * 0.04))
        r.add("starter.wear", "starter", CHANCE, "The starter is worn out",
              f"Wear {st.wear:.1f} (25 or less): each turn of the key works only with a"
              f" {chance:.0%} chance.", [st.key + "WEA"], _wear_fix(car, st))
    r.next_step()
    r.need_part("flywheel", "starter", "Without a flywheel the starter spins but turns nothing.")


def _fuel(r):
    car = r.car
    r.next_step()
    tank = r.need_part("fuel_tank", "fuel", "No fuel reaches the engine.")
    if tank:
        level = car.number(tank.key + "DAT")
        fix = Fix(f"Fill the tank ({FUEL_TANK_L:g} L)",
                  [Edit(car.key(tank.key + "DAT") or tank.key + "DAT", "FLOAT", FUEL_TANK_L)])
        if level is not None and level < FUEL_MIN:
            r.add("fuel.empty", "fuel", BLOCKER, "The fuel tank is empty",
                  f"{level:.2f} L: the game needs at least {FUEL_MIN:g} L.", [tank.key + "DAT"], fix)
        elif level is not None and level < FUEL_LOW:
            r.add("fuel.low", "fuel", WARNING, "Fuel is low",
                  f"{level:.1f} L (the fuel lamp lights under {FUEL_LOW:g} L).", [tank.key + "DAT"], fix)
    r.need_part("fuel_pump", "fuel", "No fuel reaches the carburettor.")
    carb = r.need_part("carburettor", "fuel", "There is nothing to mix the fuel.")
    chamber = car.number("CarbChamber")
    warm = r.weather is not None and r.weather > WARM_ENGINE
    if carb and chamber is not None and not warm:
        fix = Fix(f"Set the fuel in the carburettor to {CHAMBER_GOOD:g}",
                  [Edit(car.key("CarbChamber") or "CarbChamber", "FLOAT", CHAMBER_GOOD)])
        low, high = CHAMBER_GOOD - CHAMBER_TOLERANCE, CHAMBER_GOOD + CHAMBER_TOLERANCE
        cold = ("On a cold engine (3 C or less) the game starts only with"
                f" {low:g} - {high:g} in the carburettor chamber.")
        if chamber > high:
            r.add("fuel.flooded", "fuel", BLOCKER, "The carburettor is flooded",
                  f"Chamber {chamber:.1f}. {cold} In the game: crank with the throttle fully"
                  " down (each try takes 1.6 off). Taking the spark plugs out does not help:"
                  " the game never reaches that step without plugs.", ["CarbChamber"], fix)
        elif chamber < low:
            r.add("fuel.dry", "fuel", INFO, "Little fuel in the carburettor",
                  f"Chamber {chamber:.1f}. {cold} In the game each press and release of the gas"
                  " pedal adds 3 - 4.5; with the choke fully out the mixture is right.",
                  ["CarbChamber"], fix)
    r.add("fuel.ingame", "fuel", INFO, "In the game: air-fuel mixture",
          "Starting also needs the air-fuel mixture between 10 and 15.1; it changes with the"
          " carburettor setting, choke and temperature while the game runs.")


def _combustion(r):
    car = r.car
    r.next_step()
    belt = car.one("timing_belt")
    if belt and belt.wear is not None and belt.wear < BREAK_WEAR:
        r.add("timing_belt.broken", "engine", BLOCKER, "The timing belt is broken",
              f"Wear {belt.wear:.2f}: under {BREAK_WEAR:g} it snaps.", [belt.key + "WEA"],
              _wear_fix(car, belt, "Replace with a new one (wear 99)"))
    r.next_step()
    for kind in ("head", "timing_belt", "crankshaft", "camshaft", "aux_shaft", "aux_sprocket",
                 "crank_pulley"):
        r.need_part(kind, "engine", "The engine cannot turn and time its valves without it.")
    r.next_step()
    crank = car.one("crankshaft")
    if crank and crank.wear is not None and crank.wear < BREAK_WEAR:
        r.add("crankshaft.broken", "engine", BLOCKER, "The crankshaft is broken",
              f"Wear {crank.wear:.2f}: under {BREAK_WEAR:g} it counts as broken.",
              [crank.key + "WEA"], _wear_fix(car, crank, "Replace with a new one (wear 99)"))
    r.next_step()
    r.need_part("coil", "ignition", "No spark without an ignition coil.")
    r.need_part("distributor", "ignition", "No spark without a distributor.")
    r.need_wire("WiringCoilHarness", "ignition", False, "The coil gets no current without it.")
    r.next_step()
    fires = {}
    for cyl in (1, 2, 3, 4):
        fires[cyl] = _cylinder(r, cyl)
    if not (fires[1] or fires[4]) or not (fires[2] or fires[3]):
        dead = [str(c) for c in (1, 2, 3, 4) if not fires[c]]
        r.add("cylinders.pairs", "engine", BLOCKER, "Not enough cylinders can fire",
              f"Cylinders that cannot fire: {', '.join(dead)}. The game needs at least one of"
              " cylinders 1 / 4 and one of 2 / 3.")
    r.next_step()
    _timing(r)


def _timing(r):
    """TimingCrank / TimingCam: the saved angles of the crankshaft pulley and camshaft
    sprocket marks (EngineTiming FSM). The game compares them as Unity reads them back,
    0..360 degrees: 0 +- 1 runs, +5 spits, -5 backfires, anything else breaks the cam."""
    car = r.car
    crank, cam = car.number("TimingCrank"), car.number("TimingCam")
    if crank is None or cam is None:
        return                      # the game picks a matching random angle for both
    diff = (crank % 360.0) - (cam % 360.0)
    keys = ["TimingCrank", "TimingCam"]
    fix = Fix("Line up the timing marks",
              [Edit(car.key("TimingCam") or "TimingCam", "FLOAT", float(crank))])
    if abs(diff) <= TIMING_TOLERANCE:
        return
    if abs(diff - 5) <= TIMING_TOLERANCE:
        r.add("engine.timing", "engine", WARNING, "Cam timing is one tooth off (+5)",
              "The engine runs, but spits and loses power.", keys, fix)
    elif abs(diff + 5) <= TIMING_TOLERANCE:
        r.add("engine.timing", "engine", WARNING, "Cam timing is one tooth off (-5)",
              "The engine runs, but backfires and loses power.", keys, fix)
    else:
        r.add("engine.timing", "engine", BLOCKER, "Cam timing is wrong",
              f"The marks are {diff:+.0f} degrees apart: the valves hit and the camshaft wears"
              " (-5.5 each try). Line up the crankshaft pulley and camshaft sprocket marks.",
              keys, fix)


def _cylinder(r, cyl):
    """Report what stops cylinder `cyl` firing; True if it can fire. One dead cylinder is a
    warning: the engine still starts if each pair (1/4, 2/3) has one working cylinder,
    which the caller checks."""
    car = r.car
    ok = True
    piston = car.one("piston", aid=cyl)
    if not piston:
        r.need_part("piston", "engine", f"Cylinder {cyl} cannot fire.", aid=cyl, place=str(cyl),
                    severity=WARNING)
        ok = False
    elif piston.wear is not None and piston.wear < PISTON_MIN_WEAR:
        r.add(f"piston.{cyl}.wear", "engine", WARNING, f"Piston {cyl} is worn out",
              f"Wear {piston.wear:.1f}: under {PISTON_MIN_WEAR:g} cylinder {cyl} does not fire.",
              [piston.key + "WEA"], _wear_fix(car, piston))
        ok = False
    plug_aid = 5 - cyl                     # spark plug places run backwards
    plug = car.one("spark_plug", aid=plug_aid)
    if not plug:
        r.need_part("spark_plug", "ignition", f"Cylinder {cyl} has no spark.", aid=plug_aid,
                    place=str(cyl), severity=WARNING)
        ok = False
    else:
        if plug.wear is not None and plug.wear < PLUG_MIN_WEAR:
            r.add(f"plug.{cyl}.wear", "ignition", WARNING, f"Spark plug {cyl} is worn out",
                  f"Wear {plug.wear:.2f}: cylinder {cyl} does not fire.", [plug.key + "WEA"],
                  _wear_fix(car, plug, "Replace with a new one (wear 99)"))
            ok = False
        elif plug.wear is not None and plug.wear < PLUG_GOOD_WEAR:
            r.add(f"plug.{cyl}.misfire", "ignition", WARNING, f"Spark plug {cyl} misfires",
                  f"Wear {plug.wear:.1f}: under {PLUG_GOOD_WEAR:g} half the sparks are missed.",
                  [plug.key + "WEA"], _wear_fix(car, plug, "Replace with a new one (wear 99)"))
        if (plug.tightness or 0) < PLUG_TIGHT:
            r.add(f"plug.{cyl}.loose", "ignition", WARNING, f"Spark plug {cyl} is not fully tight",
                  f"Tightness {plug.tightness or 0:g} of {PLUG_TIGHT:g}: half the sparks are missed.",
                  [plug.key + "TGH"],
                  Fix("Tighten it", [Edit(car.key(plug.key + "TGH") or plug.key + "TGH", "FLOAT",
                                          PLUG_TIGHT)]))
    for aid in (2 * cyl - 1, 2 * cyl):
        rocker = car.one("rocker", aid=aid)
        if not rocker:
            r.need_part("rocker", "engine", f"Cylinder {cyl} cannot fire.", aid=aid, place=str(aid),
                        severity=WARNING)
            ok = False
        elif (rocker.tightness or 0) < 1:
            r.add(f"rocker.{aid}.loose", "engine", WARNING, f"Rocker {aid} is not tightened",
                  f"Cylinder {cyl} does not fire while it is loose.", [rocker.key + "TGH"],
                  Fix("Tighten it", [Edit(car.key(rocker.key + "TGH") or rocker.key + "TGH",
                                          "FLOAT", float(FULL_BOLT))]))
            ok = False
    return ok


def _running(r):
    """Things that do not stop it from starting."""
    car = r.car
    r.next_step()
    missing = []
    for kind in ("alternator", "fan_belt"):
        if not car.one(kind):
            missing.append(KINDS[kind].name.lower())
    for wire in ("WiringAlternatorRegulator", "WiringRegulatorHarness"):
        if not car.flag(wire):
            missing.append(WIRE_NAMES[wire].lower() + " wire")
    if missing:
        r.add("charging", "charging", WARNING, "The battery will not charge",
              "The engine runs, but the battery drains. Missing: " + ", ".join(missing) + ".")
    gasket = car.one("head_gasket")
    if car.one("head") and not gasket:
        r.add("part.head_gasket", "engine", WARNING, "Head gasket is not installed",
              "The engine runs weak on cylinders 1 and 3 and loses oil.")
    elif gasket and gasket.wear is not None and gasket.wear < 8:
        r.add("head_gasket.wear", "engine", WARNING, "The head gasket is blown" if gasket.wear < 1
              else "The head gasket leaks",
              f"Wear {gasket.wear:.1f}: coolant and oil leak.", [gasket.key + "WEA"],
              _wear_fix(car, gasket, "Replace with a new one (wear 99)"))


def _save_data(r):
    """Instances marked installed that the game never loads (number above the counter)."""
    car = r.car
    r.next_step()
    for kind, pk in KINDS.items():
        for p in car.parts(kind):
            if not p.loaded and p.aid > 0 and p.prefix:
                r.add(f"save.unloaded.{p.key}", "save", WARNING,
                      f"{pk.name} {p.key} is never loaded",
                      f"It is marked installed, but the counter {p.prefix} is"
                      f" {car.number(p.prefix, 0):g}, below its number {p.number}. The game only"
                      " loads numbers up to the counter.",
                      [p.key + "AID", p.prefix],
                      Fix(f"Raise the counter {p.prefix} to {p.number}",
                          [Edit(car.key(p.prefix) or p.prefix, "INT", p.number)]))


def _bolt_ints(v):
    out = []
    for x in v if isinstance(v, (list, tuple)) else []:
        n = _num(re.sub(r"[^0-9.\-]", "", str(x)) or None)
        out.append(int(n) if n is not None else 0)
    return out


# alternators: BLT[1] is the belt tension bolt, it is not counted in TGH (FINDINGS section 9)
TENSION_BOLT_PARTS = {"VIN133", "ALTERNATOR0"}


def _bolts(r):
    """Installed parts whose bolts are not all tight, with the tool for each (ui/bolt_data)."""
    car = r.car
    r.next_step()
    for up, key in sorted(car._keys.items()):
        if not up.endswith("BLT"):
            continue
        base = key[:-3]
        kind_key, entry = bolt_data.lookup(base)
        if entry is None or kind_key in BOLTED_WIRES:
            continue                  # the wire checks report wire bolts (BLOCKER)
        name, has_instance, tools, _other = entry
        aid = car.number(base + "AID")
        if not aid or aid <= 0:
            continue                  # not installed: its bolts do not matter
        if has_instance and not car.all_loaded:
            counter = car.number(kind_key)
            n = base[len(kind_key):]
            if counter is not None and n.isdigit() and not 1 <= int(n) <= counter:
                continue              # never loaded (Save data reports it)
        if name.endswith("Wheel") and aid == 5:
            continue                  # spare wheel: its nuts are not used (FINDINGS section 9)
        bolts = _bolt_ints(car.value(key))
        loose = [i for i, b in enumerate(bolts) if b < FULL_BOLT]
        if not loose:
            continue
        tgh = car.number(base + "TGH", 0) or 0
        what = ", ".join(f"bolt {i + 1} ({tools[i] if i < len(tools) else '?'}, {bolts[i]} of 8)"
                         for i in loose)
        held = tgh >= 1
        detail = (f"{len(loose)} of {len(bolts)} bolts not fully tight: {what}."
                  + ("" if held else " The part is not bolted at all, so it can fall off."))
        if kind_key in TENSION_BOLT_PARTS and loose == [1]:
            detail = (f"The belt tension bolt ({tools[1] if len(tools) > 1 else '?'}) is"
                      f" {bolts[1]} of 8: the alternator can still be turned by hand.")
        edits = [Edit(key, "LIST", [f"int({FULL_BOLT})"] * len(bolts))]
        counted = len(bolts) - (1 if kind_key in TENSION_BOLT_PARTS else 0)
        edits.append(Edit(car.key(base + "TGH") or base + "TGH", "FLOAT",
                          float(FULL_BOLT * max(counted, 1))))
        r.add(f"bolts.{base}", "bolts", INFO if held else WARNING,
              f"{name}: {'bolts not fully tight' if held else 'not bolted'}",
              detail, [key, base + "TGH"], Fix("Tighten all its bolts", edits))


LIVE_SKIP = {"fuel.ingame"}    # hints a live source replaces with real values


def diagnose(carparts, savefile=None, live=False):
    """Findings for the loaded carparts.txt data, in the order the game checks them.
    savefile (the loaded savefile.txt data, optional) gives the outside temperature, which
    sharpens the cold-start checks.
    live=True: carparts is a snapshot of the running game in the same key format (see
    SOURCES below): every part in it exists, so part counters are not checked, and hints
    about game-only state (mixture) are left to the source, which has the real values.
    savefile may then be {"WeatherTemp": {"value": engine temperature}}."""
    weather = Car(savefile).number("WeatherTemp") if savefile else None
    r = _Report(Car(carparts, all_loaded=live), weather)
    checks = [_electrics, _starter, _fuel, _combustion, _running, _bolts]
    if not live:
        checks.append(_save_data)
    for check in checks:
        check(r)
    order = {s: i for i, s in enumerate(SEVERITIES)}
    seen, out = set(), []
    for f in sorted(r.items, key=lambda f: (f.step, order[f.severity])):
        if live and f.id in LIVE_SKIP:
            continue
        if f.id not in seen:                 # a wire can be checked by two systems
            seen.add(f.id)
            out.append(f)
    return out


def will_start(findings):
    """'yes', 'maybe' or 'no' from a diagnose() result."""
    sev = {f.severity for f in findings}
    if BLOCKER in sev:
        return "no"
    if CHANCE in sev:
        return "maybe"
    return "yes"


def save_value_findings(files_data):
    """The old Issue Report as findings: values in any open file the game can never have
    (NaN, wear outside 0..100, negative bolts, zero scale; see ui/save_check.py)."""
    from ui import save_check
    out = []
    for fname, key, message in save_check.find_issues(files_data or {}):
        out.append(Finding(f"value.{fname}.{key}", "save", WARNING, f"{key}: {message}",
                           f"In {fname}. The game never writes such a value; it can break"
                           " the object or the whole save.", [key], None, 1000))
    return out


# ------------------------------------------------------------------ other sources of state

class Source:
    """A provider of car state other than the open save files, registered by a plugin
    (PluginAPI.register_diagnostics_source). Example: a live snapshot from a game mod.

    provider() returns None while nothing is available, else a dict:
      "carparts": {key: {"type", "value"}}  the car in carparts.txt key format (required)
      "savefile": {...}                     optional, for WeatherTemp
      "findings": [Finding, ...]            optional extra findings (e.g. live-only checks)
      "status":   "text"                    optional line shown above the findings
      "live":     True                      a running game: no counters, no fixes
    An empty "carparts" means no car right now (e.g. the game is not reachable): the window
    then shows only "status".
    """

    def __init__(self, source_id, title, provider, refresh_ms=0, actions=None):
        self.id = source_id
        self.title = title
        self.provider = provider
        # [(button text, callback(window))] or (text, callback, visible(window) -> bool):
        # a button with visible() is shown only while it returns True (checked every refresh)
        self.actions = list(actions or [])
        self.refresh_ms = refresh_ms    # >0: the window re-reads it this often while shown
        self.status = ""                # the provider's last status, also when it had no car

    def read(self):
        """(findings, status, live) or None when the source has no car now (see .status)."""
        state = self.provider()
        self.status = (state or {}).get("status", "")
        if not state or not isinstance(state.get("carparts"), dict) or not state["carparts"]:
            return None
        live = bool(state.get("live", True))
        findings = diagnose(state["carparts"], state.get("savefile"), live=live)
        extra = list(state.get("findings") or [])
        order = {s: i for i, s in enumerate(SEVERITIES)}
        findings = sorted(findings + extra, key=lambda f: (f.step, order.get(f.severity, 9)))
        return findings, state.get("status", ""), live


SOURCES = {}


def register_source(source):
    SOURCES[source.id] = source
    return source
