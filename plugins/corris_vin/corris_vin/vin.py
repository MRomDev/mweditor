"""
Corris VIN plate decoding and the "ideal car" spec that the museum inspection
(InspectionMuseum / Inspect FSM in My Winter Car) checks against.

Plate layout (three lines, as printed on the plate in the engine bay):

  1: Country(U) AssemblyPlant Model(B) Body(B) Version Year Month Serial(5 digits)
  2: Drive(1) Engine(NA/NE) Gearbox AxleRatio AxleLock ColorsBody VinylRoof InteriorTrim
  3: Radio InstrumentPanel Windshield Seats Suspension PowerBrakes Wheels WindowHeater

e.g.  "UKBBGMK86313 / 1NABSAR AF / JG18AB4B"  (spaces are ignored).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

LINE1 = ["Country", "AssemblyPlant", "Model", "Body", "Version", "Year", "Month", "Serial"]
LINE2 = ["Drive", "Engine", "Gearbox", "AxleRatio", "AxleLock", "ColorsBody", "VinylRoof",
         "InteriorTrim"]
LINE3 = ["Radio", "InstrumentPanel", "Windshield", "Seats", "Suspension", "PowerBrakes",
         "Wheels", "WindowHeater"]
FIELDS = LINE1 + LINE2 + LINE3
WIDTH = {"Serial": 5, "Engine": 2}

VERSION_TRIM = {"D": "L", "E": "LX", "G": "SLX", "P": "GT"}
FACELIFT_YEARS = {"P", "R", "S"}
MONTHS = ["C", "K", "D", "E", "L", "Y", "S", "T", "J", "U", "M", "P"]
# ------------------------------------------------------------------ language
# Texts exist in Ukrainian ("uk", the standalone app) and English ("en", My Winter Editor).
LANG = "uk"


def set_language(lang: str) -> None:
    """'uk' or 'en'; affects specs and widgets built afterwards."""
    global LANG
    LANG = "en" if str(lang).lower().startswith("en") else "uk"


def T(uk: str, en: str) -> str:
    """Pick the text for the current language."""
    return en if LANG == "en" else uk


class Names:
    """Code -> name table in both languages; reads like a dict of the current one."""

    def __init__(self, uk: dict, en: dict):
        self.uk, self.en = uk, en

    def _d(self) -> dict:
        return self.en if LANG == "en" else self.uk

    def get(self, key, default=None):
        return self._d().get(key, default)

    def __getitem__(self, key):
        return self._d()[key]

    def __contains__(self, key):
        return key in self._d()

    def items(self):
        return self._d().items()


# GT paint job by model year (PaintType index into PaintMaterials).
GT_PAINT = {"L": 6, "M": 7, "P": 8, "R": 9}
GT_PAINT_NAME = Names(
    {6: "HOT 1 (чорний зі смугами)", 7: "HOT 2 (помаранчевий)",
     8: "GT 1 (білий, сині смуги)", 9: "GT 2 (синій, білі смуги)"},
    {6: "HOT 1 (black with stripes)", 7: "HOT 2 (orange)",
     8: "GT 1 (white, blue stripes)", 9: "GT 2 (blue, white stripes)"})

COLOR_NAMES = Names({
    "A": "темно-сірий", "B": "білий слонова кістка", "C": "бежевий", "D": "сірий",
    "E": "синій", "F": "гірчично-жовтий", "G": "темно-синій", "H": "бордовий",
    "J": "червоний", "K": "зелений", "L": "світло-зелений", "M": "оливковий",
    "R": "сливовий", "T": "лимонно-жовтий", "U": "блакитний", "V": "помаранчевий",
    "X": "темно-бірюзовий", "I": "коричневий", "Y": "білий (GT)",
}, {
    "A": "dark grey", "B": "ivory white", "C": "beige", "D": "grey",
    "E": "blue", "F": "mustard yellow", "G": "dark blue", "H": "maroon",
    "J": "red", "K": "green", "L": "light green", "M": "olive",
    "R": "plum", "T": "lemon yellow", "U": "light blue", "V": "orange",
    "X": "dark teal", "I": "brown", "Y": "white (GT)",
})
INTERIOR_NAMES = Names({"K": "бежевий", "N": "червоний", "F": "синій", "A": "чорний",
                        "Y": "Bungarus (GT)"},
                       {"K": "beige", "N": "red", "F": "blue", "A": "black",
                        "Y": "Bungarus (GT)"})
VINYL_NAMES = Names({"-": "немає", "A": "вініл A", "B": "вініл B", "C": "вініл C", "K": "вініл K",
                     "M": "вініл M"},
                    {"-": "none", "A": "vinyl A", "B": "vinyl B", "C": "vinyl C", "K": "vinyl K",
                     "M": "vinyl M"})
WHEEL_NAMES = Names({"A": "сталеві 13\"", "B": "сталеві 13\" + 4 ковпаки",
                     "4": "14\" SLX", "M": "14\" сталеві GT (до рестайлу) / 14\" Octo (рестайл)"},
                    {"A": "13\" steel", "B": "13\" steel + 4 hubcaps",
                     "4": "14\" SLX", "M": "14\" steel GT (pre-facelift) / 14\" Octo (facelift)"})
WINDSHIELD_NAMES = Names({"1": "звичайне", "F": "з сонцезахисною смугою", "2": "тоноване"},
                         {"1": "clear", "F": "with sun strip", "2": "tinted"})
IP_NAMES = Names({"-": "A (506)", "G": "B (506B, з годинником)", "M": "C (506C, спорт)"},
                 {"-": "A (506)", "G": "B (506B, with clock)", "M": "C (506C, sport)"})


# Groups for show/hide in the viewer (by slot name).
GROUP_BODY = {"VINP_Hood", "VINP_DoorLeft", "VINP_DoorRight", "VINP_FenderLeft", "VINP_FenderRight",
              "VINP_Bootlid", "VINP_BumperFront", "VINP_BumperRear", "VINP_Grille",
              "VINP_FenderFlareFL", "VINP_FenderFlareFR", "VINP_FenderFlareRL", "VINP_FenderFlareRR",
              "VINP_HeadlightLeft", "VINP_HeadlightRight", "VINP_RearLightLeft",
              "VINP_RearLightRight", "VINP_WindowGrille"}
ENGINE_SLOTS = {"VINP_Block", "VINP_Gearbox", "VINP_Battery", "VINP_Radiator", "VINP_RadiatorHoseTop",
                "VINP_RadiatorHoseBottom", "VINP_IgnitionCoil", "VINP_ClutchCable",
                "VINP_GearboxCrossmember", "VINP_Driveshaft"}


def slot_group(slot: str, parent_group: Optional[str] = None) -> str:
    """body / interior / engine / chassis / wheels."""
    if parent_group:
        return parent_group
    if slot in GROUP_BODY:
        return "body"
    if slot in ENGINE_SLOTS:
        return "engine"
    if slot.startswith(("VINP_Wheel", "VINP_Hubcap")):
        return "wheels"
    if slot.startswith(("VINP_Exhaust", "VINP_Fueltank", "VINP_Brake", "VINP_Coilspring",
                        "VINP_Shock", "VINP_LowerArm", "VINP_UpperArm", "VINP_Link",
                        "VINP_AntiRollBar", "VINP_RearAxle", "VINP_Steering"))             and slot != "VINP_SteeringWheel":
        return "chassis"
    return "interior"


def mechanical_parts(trim: str, engine: str, auto: bool, power_brakes: bool) -> Dict[str, str]:
    """Engine, gearbox, suspension, brakes, steering: what a stock car has installed."""
    p: Dict[str, str] = {}
    # engine block and everything bolted to it (slots inside VIN1010 / VIN1110 / VIN1230)
    p["VINP_Block"] = "VIN1010"
    p.update({
        "VINP_Cylinderhead": "VIN1110", "VINP_Crankshaft": "VIN102", "VINP_CrankPulley": "VIN105",
        "VINP_Oilpan": "VIN106", "VINP_TimingBelt": "VIN107", "VINP_TimingCover": "VIN108",
        "VINP_AuxShaftSprocket": "VIN109", "VINP_AuxShaft": "VIN110", "VINP_RearPlate": "VIN119",
        "VINP_Fuelpump": "VIN125", "VINP_Waterpump": "VIN126", "VINP_WaterpumpPulley": "VIN127",
        "VINP_Starter": "VIN130", "VINP_Distributor": "VIN131", "VINP_Oilpump": "VIN132",
        "VINP_Alternator": "VIN133", "VINP_Headgasket": "VIN134", "VINP_RadiatorFan": "VIN137",
        "VINP_Oilfilter": "OILFILTR0", "VINP_FanBelt": "FANBELT0",
        "VINP_FlywheelFlexplate": "VIN138" if auto else "VIN120",
    })
    for i in range(1, 5):
        p[f"VINP_Piston{i}"] = "VIN103"
        p[f"VINP_Sparkplug{i}"] = "SPRKPLUG0"
    for i in range(1, 6):
        p[f"VINP_Mainbearing{i}"] = "VIN104"
    for r in ("1Exh", "2In", "3Exh", "4In", "5Exh", "6In", "7Exh", "8In"):
        p[f"VINP_Rocker{r}"] = "VIN117"
    p.update({
        "VINP_Carburettor": "CARB2BRLa0" if engine == "NE" else "VIN113",
        "VINP_ExhaustManifold": "VIN114B" if engine == "NE" else "VIN114",
        "VINP_CamShaft": "VIN115", "VINP_CamshaftSprocket": "VIN116", "VINP_RockerCover": "VIN118",
        "VINP_ThermostatHousing": "VIN128", "VINP_Thermostat": "VIN129",
        "VINP_AirCleaner": "VIN135",
    })
    if not auto:
        p.update({"VINP_ClutchCoverplate": "VIN1230", "VINP_Clutchdisc": "VIN121",
                  "VINP_ClutchPressureplate": "VIN122", "VINP_ClutchCable": "VIN208"})
    p["VINP_Gearbox"] = "VIN136" if auto else "VIN124"
    p.update({
        "VINP_Battery": "CARBATTERY0", "VINP_Radiator": "VIN201",
        "VINP_RadiatorHoseTop": "VIN202", "VINP_RadiatorHoseBottom": "VIN203",
        "VINP_Fueltank": "VIN204", "VINP_Wipermotor": "VIN205", "VINP_IgnitionCoil": "VIN212",
        "VINP_Heaterbox": "VIN215", "VINP_HeaterHoseInlet": "VIN216",
        "VINP_HeaterHoseOutlet": "VIN217", "VINP_GearboxCrossmember": "VIN218",
        "VINP_BrakeMasterCylinder": "VIN206" if power_brakes else "VIN220",
        "VINP_Brakelines": "VIN207" if power_brakes else "VIN221",
        "VINP_FreshAirDuct": "VIN517", "VINP_VentilationBox": "VIN518",
        # steering
        "VINP_SteeringRack": "VIN209", "VINP_SteeringShaft": "VIN210",
        "VINP_SteeringColumn": "VIN2110", "VINP_ColumnShroudLeft": "VIN510",
        "VINP_ColumnShroudRight": "VIN511",
        # suspension and brakes
        "VINP_BrakeFL": "VIN305", "VINP_BrakeFR": "VIN306",
        "VINP_LinkFL": "VIN307", "VINP_LinkFR": "VIN308",
        "VINP_AntiRollBarFront": "VIN314", "VINP_Driveshaft": "VIN315", "VINP_RearAxle": "VIN311",
    })
    for c in ("FL", "FR"):
        p[f"VINP_LowerArm{c}"] = "VIN301"
        p[f"VINP_UpperArm{c}"] = "VIN302"
        p[f"VINP_Shock{c}"] = "VIN312"
    for c in ("RL", "RR"):
        p[f"VINP_LowerArm{c}"] = "VIN309"
        p[f"VINP_UpperArm{c}"] = "VIN310"
        p[f"VINP_Shock{c}"] = "VIN313"
    for c in ("FL", "FR", "RL", "RR"):
        p[f"VINP_Coilspring{c}"] = "VIN319"
    return p


class VinError(ValueError):
    pass


def parse(text: str) -> Dict[str, str]:
    """Plate text (one or three lines, spaces/slashes ignored) -> {field: code}."""
    s = re.sub(r"[\s/|,;]+", "", text.upper())
    out: Dict[str, str] = {}
    i = 0
    for f in FIELDS:
        w = WIDTH.get(f, 1)
        if i + w > len(s):
            raise VinError(T(f"VIN закороткий: бракує поля {f} (позиція {i + 1}). "
                             f"Потрібно 29 символів, є {len(s)}.",
                             f"VIN too short: field {f} is missing (position {i + 1}). "
                             f"29 characters needed, got {len(s)}."))
        out[f] = s[i:i + w]
        i += w
    if i != len(s):
        raise VinError(T(f"VIN задовгий: {len(s)} символів, очікується 29.",
                         f"VIN too long: {len(s)} characters, 29 expected."))
    if not out["Serial"].isdigit():
        raise VinError(T(f"Серійний номер має бути з 5 цифр, а не '{out['Serial']}'.",
                         f"The serial number must be 5 digits, not '{out['Serial']}'."))
    return out


def format_plate(vin: Dict[str, str]) -> Tuple[str, str, str]:
    return tuple("".join(vin.get(f, "?") for f in line) for line in (LINE1, LINE2, LINE3))


# ------------------------------------------------------------------ save file

def save_dir() -> Path:
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "AppData" / "LocalLow" / \
        "Amistech" / "My Winter Car"


def read_vin_from_save(path: Optional[Path] = None) -> Dict[str, str]:
    """Read the generated VIN (tag VINGen4) from the game's carparts.txt (read-only)."""
    p = path or save_dir() / "carparts.txt"
    data = p.read_bytes()
    i = data.find(b"VINGen4")
    if i < 0:
        raise VinError(T(f"У {p} немає VIN (тег VINGen4): машина ще не згенерована?",
                         f"No VIN in {p} (tag VINGen4): has the car been generated yet?"))
    end = data.find(b"{~", i)
    chunk = data[i:end if end > 0 else i + 2000]
    vin = {k.decode(): v.decode() for k, v in
           re.findall(rb"([A-Za-z]+)[\x01-\x1f]string\(([^)]*)\)", chunk)}
    missing = [f for f in FIELDS if f not in vin]
    if missing:
        raise VinError(T("VIN у сейві неповний, бракує: ", "The VIN in the save is incomplete, missing: ")
                       + ", ".join(missing))
    return {f: vin[f] for f in FIELDS}


# ------------------------------------------------------------------ spec

@dataclass
class Requirement:
    group: str
    text: str


@dataclass
class VinSpec:
    vin: Dict[str, str]
    trim: str
    facelift: bool
    month: Optional[int]
    paint_code: str
    paint_type: int                      # index into PaintMaterials
    paint_name: str
    vinyl: str                           # '-' or code
    interior: str
    windshield: str
    parts: Dict[str, str]                # slot (VINP_*) -> prefab name
    hidden_nodes: Dict[str, List[str]]   # prefab -> child node names to hide
    tire: str
    wheels_text: str = ""
    requirements: List[Requirement] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    @property
    def title(self) -> str:
        return f"Corris {self.trim}{T(' (рестайлінг)', ' (facelift)') if self.facelift else ''}"


def build_spec(vin: Dict[str, str], tables: Optional[dict] = None) -> VinSpec:
    v = dict(vin)
    warn: List[str] = []
    trim = VERSION_TRIM.get(v["Version"])
    if trim is None:
        raise VinError(T(f"Невідома версія '{v['Version']}' (D=L, E=LX, G=SLX, P=GT).",
                         f"Unknown version '{v['Version']}' (D=L, E=LX, G=SLX, P=GT)."))

    # values the game itself could never generate for this trim
    if tables:
        opts = tables["trims"].get(trim, {})
        for f in FIELDS:
            allowed = opts.get(f)
            if allowed and v[f] not in allowed:
                choices = ", ".join(sorted(set(allowed)))
                warn.append(T(f"{f}='{v[f]}' не буває у {trim} (можливо: {choices})",
                              f"{f}='{v[f]}' never comes on a {trim} (possible: {choices})"))
    for f, fixed in (("Country", "U"), ("Model", "B"), ("Body", "B"), ("Drive", "1")):
        if v[f] != fixed:
            warn.append(T(f"{f}='{v[f]}', хоча завжди '{fixed}'",
                          f"{f}='{v[f]}', but it is always '{fixed}'"))
    if v["InteriorTrim"] == "A" and v["Seats"] != "B":
        warn.append(T("Чорний салон (A) у грі завжди йде з ковшами (Seats=B)",
                      "In the game the black interior (A) always comes with bucket seats (Seats=B)"))

    facelift = v["Year"] in FACELIFT_YEARS
    eng = v["Engine"]
    auto = v["Gearbox"] == "7"
    month = MONTHS.index(v["Month"]) + 1 if v["Month"] in MONTHS else None
    gt = trim == "GT"
    if gt:
        paint_type = GT_PAINT.get(v["Year"], 8)
        paint_name = GT_PAINT_NAME[paint_type]
    else:
        paint_type = 2
        paint_name = f"{v['ColorsBody']} — {COLOR_NAMES.get(v['ColorsBody'], '?')}"

    R: List[Requirement] = []

    groups = {"Кузов": "Body", "Скло": "Glass", "Колеса": "Wheels", "Салон": "Interior",
              "Трансмісія": "Drivetrain", "Двигун": "Engine", "Гальма": "Brakes",
              "Вихлоп": "Exhaust", "Заборонено": "Not allowed", "Загалом": "General"}

    def req(group, uk, en):
        R.append(Requirement(T(group, groups[group]), T(uk, en)))

    parts: Dict[str, str] = {}
    hidden: Dict[str, List[str]] = {}

    # ---- body
    parts.update({
        "VINP_Hood": "VIN411", "VINP_DoorLeft": "VIN407", "VINP_DoorRight": "VIN408",
        "VINP_FenderLeft": "VIN410", "VINP_FenderRight": "VIN409",
        "VINP_HeadlightLeft": "VIN401", "VINP_HeadlightRight": "VIN402",
        "VINP_RearLightLeft": "VIN403", "VINP_RearLightRight": "VIN404",
    })
    req("Кузов", f"Колір кузова, дверей, крил, капота і кришки багажника: {paint_name}"
        + ("" if gt else f" (код {v['ColorsBody']})"),
        f"Paint of body, doors, fenders, hood and bootlid: {paint_name}"
        + ("" if gt else f" (code {v['ColorsBody']})"))
    if facelift:
        parts["VINP_BumperFront"] = "VIN405C" if gt else "VIN405B"
        parts["VINP_BumperRear"] = "VIN406B"
        parts["VINP_Grille"] = "VIN413D"
        req("Кузов", "Рестайлінгові бампери" + (" (передній — GT)" if gt else "") + " і решітка ALL",
            "Facelift bumpers" + (" (front one GT)" if gt else "") + " and grille ALL")
    else:
        parts["VINP_BumperFront"] = "VIN405"
        parts["VINP_BumperRear"] = "VIN406"
        grille = {"L": "VIN413", "LX": "VIN413B", "SLX": "VIN413C", "GT": "VIN413"}[trim]
        parts["VINP_Grille"] = grille
        gname = {"VIN413": "L", "VIN413B": "LX", "VIN413C": "SLX"}[grille]
        req("Кузов", "Дорестайлінгові бампери, решітка " + gname,
            "Pre-facelift bumpers, grille " + gname)
    if trim == "L" or (gt and not facelift):
        parts["VINP_Bootlid"] = "VIN412B"
        req("Кузов", "Кришка багажника тип 0 (гладка)", "Bootlid type 0 (plain)")
    elif gt:
        parts["VINP_Bootlid"] = "VIN412C"
        req("Кузов", "Кришка багажника тип 2 (зі спойлером GT)", "Bootlid type 2 (with GT spoiler)")
    else:
        parts["VINP_Bootlid"] = "VIN412"
        req("Кузов", "Кришка багажника тип 1 (з накладкою)", "Bootlid type 1 (with trim panel)")
    if gt and facelift:
        for c in ("FL", "FR", "RL", "RR"):
            parts[f"VINP_FenderFlare{c}"] = f"FLARE{c}a0"
        req("Кузов", "Усі 4 розширювачі арок, пофарбовані в колір кузова",
            "All 4 fender flares, painted in the body colour")
    if v["VinylRoof"] != "-":
        vname = VINYL_NAMES.get(v['VinylRoof'], v['VinylRoof'])
        req("Кузов", f"Вініловий дах: {vname}", f"Vinyl roof: {vname}")
    wsname = WINDSHIELD_NAMES.get(v['Windshield'], '?')
    req("Скло", f"Лобове скло код {v['Windshield']}: {wsname}",
        f"Windshield code {v['Windshield']}: {wsname}")
    if v["WindowHeater"] == "M":
        parts["VINP_WindowGrille"] = "WGRILLE0"
        req("Скло", "Жалюзі на заднє скло", "Rear window louvres")

    # ---- wheels
    wheels = v["Wheels"]
    rim = {"A": "RIM13STEELa0", "B": "RIM13STEELa0", "4": "RIM14SLXa0",
           "M": "RIM14OCTOa0" if facelift else "RIM14STEELb0"}.get(wheels, "RIM13STEELa0")
    for c in ("FL", "FR", "RL", "RR"):
        parts[f"VINP_Wheel{c}"] = rim
        if wheels == "B":
            parts[f"VINP_Hubcap{c}"] = "HUBCAPa0"
    tire = "TireSize_175-82-13" if rim.startswith("RIM13") else (
        "TireSize_175-60-14" if gt else "TireSize_175-75-14")
    wtext = T({"A": "сталеві 13\" (тип A), без ковпаків", "B": "сталеві 13\" (тип A) + 4 ковпаки",
               "4": "14\" SLX (тип 4)",
               "M": "14\" Octo (тип R)" if facelift else "14\" сталеві GT (тип M)"}.get(wheels, wheels),
              {"A": "13\" steel (type A), no hubcaps", "B": "13\" steel (type A) + 4 hubcaps",
               "4": "14\" SLX (type 4)",
               "M": "14\" Octo (type R)" if facelift else "14\" steel GT (type M)"}.get(wheels, wheels))
    req("Колеса", f"Усі 4 диски однакові: {wtext}", f"All 4 rims the same: {wtext}")
    req("Колеса", "Шини будь-які, крім «голих дисків» і шипованих гоночних (TireType ≠ 0, 3)",
        "Any tyres except bare rims and studded racing tyres (TireType ≠ 0, 3)")

    # ---- interior
    parts.update({
        "VINP_Dashboard": "VIN505", "VINP_DashCoverTop": "VIN508",
        "VINP_DashCoverBottom": "VIN509", "VINP_HeaterControls": "VIN522",
        "VINP_SeatReatBench": "VIN515", "VINP_SeatRearBackrest": "VIN516",
        "VINP_ParcelShelf": "VIN512", "VINP_Handbrake": "VIN503",
    })
    parts["VINP_SteeringWheel"] = "VIN504B" if gt else "VIN504"
    req("Салон", "Кермо " + ("GT" if gt else "стандартне (ALL)"),
        "Steering wheel " + ("GT" if gt else "standard (ALL)"))
    bucket = v["Seats"] == "B"
    parts["VINP_SeatDriver"] = "VIN513B" if bucket else "VIN513"
    parts["VINP_SeatPassenger"] = "VIN514B" if bucket else "VIN514"
    req("Салон", "Передні сидіння: " + ("ковші (тип 2)" if bucket else "стандартні (тип 1)"),
        "Front seats: " + ("buckets (type 2)" if bucket else "standard (type 1)"))
    iname = INTERIOR_NAMES.get(v['InteriorTrim'], v['InteriorTrim'])
    req("Салон", f"Оббивка сидінь, дверних карт і заднього дивана: {iname} (код {v['InteriorTrim']})",
        f"Upholstery of seats, door cards and rear bench: {iname} (code {v['InteriorTrim']})")
    ip = {"-": "VIN506", "G": "VIN506B", "M": "VIN506C"}.get(v["InstrumentPanel"], "VIN506")
    parts["VINP_InstrumentPanel"] = ip
    ipname = IP_NAMES.get(v['InstrumentPanel'], v['InstrumentPanel'])
    req("Салон", f"Панель приладів {ipname}", f"Instrument panel {ipname}")
    hide = ["heaterdelete"]
    if v["Radio"] == "J":
        parts["VINP_RadioCorris"] = "VIN507"
        hide.append("radiodelete")
        req("Салон", "Штатне радіо Corris (тип 0), панель без заглушки радіо",
            "Stock Corris radio (type 0), no radio blanking plate")
    else:
        req("Салон", "Без радіо: заглушка радіо на панелі приладів",
            "No radio: radio blanking plate on the instrument panel")
    hidden[ip] = hide
    if trim == "SLX" and v["InstrumentPanel"] == "M":
        parts["VINP_CenterConsole"] = "VIN521"
        parts["VINP_SteeringWheel"] = "VIN504B"
        req("Салон", "Центральна консоль з приладами і кермо GT (SLX з панеллю M)",
            "Centre console with gauges and GT steering wheel (SLX with panel M)")
    req("Салон", "Торпедо, верхня і нижня накладки, бардачок і блок пічки на місці",
        "Dashboard, top and bottom covers, glovebox and heater controls in place")

    # ---- drivetrain (not visible, but the museum checks it)
    if auto:
        parts["VINP_GearLeverAuto"] = "VIN520"
        parts["VINP_Pedalbox"] = "VIN519"
        req("Трансмісія", "Автомат 3 ст. (тип 2), селектор автомата ALL",
            "3-speed automatic (type 2), automatic selector ALL")
    else:
        parts["VINP_GearLever"] = "VIN502B" if gt else "VIN502"
        parts["VINP_Pedalbox"] = "VIN501"
        req("Трансмісія", "Механіка 4 ст. (тип 1), важіль " + ("GT" if gt else "ALL"),
            "4-speed manual (type 1), gear lever " + ("GT" if gt else "ALL"))
    req("Двигун", f"{eng}: карбюратор і випускний колектор тип "
        + ("2 (дворідний карбюратор + headers)" if eng == "NE" else "1 (стандарт)"),
        f"{eng}: carburettor and exhaust manifold type "
        + ("2 (twin-barrel carburettor + headers)" if eng == "NE" else "1 (standard)"))
    axle = v['AxleRatio'] + v['AxleLock']
    req("Трансмісія", f"Задній міст: тип «{axle}»", f"Rear axle: type '{axle}'")
    pb = v["PowerBrakes"] == "B"
    req("Гальма", "Головний гальмівний циліндр " + ("з підсилювачем (тип 2)" if pb else "без підсилювача (тип 1)"),
        "Brake master cylinder " + ("with servo (type 2)" if pb else "without servo (type 1)"))
    parts.update(mechanical_parts(trim, eng, auto, v["PowerBrakes"] == "B"))
    parts["VINP_ExhaustMuffler"] = "VIN219"
    parts["VINP_ExhaustRear"] = "VIN214"
    parts["VINP_ExhaustFront"] = "VIN213B" if gt else "VIN213"
    req("Вихлоп", "Легальний вихлоп: передня труба GT або ALL, задня і глушник ALL",
        "Legal exhaust: front pipe GT or ALL, rear pipe and muffler ALL")
    req("Заборонено", "Жодного тюнінгу: спойлери, пороги, каркас, ремені, ралійні фари, "
        "сабвуфери, підсилювач, склопластиковий капот, захист картера, тахометр на колонці, "
        "додаткові прилади, AFR, обмежувач обертів, паливний бак-cell",
        "No tuning parts: spoilers, side skirts, roll cage, racing harnesses, rally lights, "
        "subwoofers, amplifier, fiberglass hood, sump guard, column tachometer, "
        "extra gauges, AFR gauge, rev limiter, fuel cell")
    req("Загалом", "Машина має пройти звичайний техогляд", "The car must also pass the normal inspection")

    return VinSpec(
        vin=v, trim=trim, facelift=facelift, month=month, paint_code=v["ColorsBody"],
        paint_type=paint_type, paint_name=paint_name, vinyl=v["VinylRoof"],
        interior=v["InteriorTrim"], windshield=v["Windshield"], parts=parts,
        hidden_nodes=hidden, tire=tire, wheels_text=wtext, requirements=R, warnings=warn,
    )
