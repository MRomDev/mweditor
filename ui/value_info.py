"""Info column of the entries table: what a save value means.

info(key, val_type, value, group_key, lookup) -> Info
    text   short text for the column ("" when there is nothing to add)
    color  QColor for a colour square, or None
    pos    (x, y, z) when a [Map] button should open the mini map, or None
    tip    longer explanation for the tooltip

The meanings come from the game's own logic (PlayMaker FSMs in level2), reviewed and
approved in mwe_data/value_hints_review.xlsx. Values the game does not compare are shown
without a meaning, never with a guess.
"""

from collections import namedtuple

from ui.localization import process_vin_data

Info = namedtuple("Info", "text color pos tip")
EMPTY = Info("", None, None, "")

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
BOLT_TIGHT = 8          # a bolt is fully tight at 8


# ------------------------------------------------------------------ helpers

def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _fmt(v, nd=2):
    f = _num(v)
    if f is None:
        return str(v)
    if f == int(f):
        return str(int(f))
    return f"{f:.{nd}f}".rstrip("0").rstrip(".")


def _stages(table, default=None):
    """Value -> text from {value or (lo, hi): text}; hi None = and above."""
    def rule(v):
        n = _num(v)
        if n is None:
            return None
        n = int(n)
        for k, text in table.items():
            if isinstance(k, tuple):
                lo, hi = k
                if (lo is None or n >= lo) and (hi is None or n <= hi):
                    return text
            elif n == k:
                return text
        return default
    return rule


def _of(cap, unit="L"):
    return lambda v: f"{_fmt(v)} of {_fmt(cap)} {unit}" if _num(v) is not None else None


def _unit(unit, nd=2):
    return lambda v: f"{_fmt(v, nd)} {unit}" if _num(v) is not None else None


def _percent(v):
    n = _num(v)
    return None if n is None else f"{n:.0f} %"


def _bolt_value(s):
    """Bolt list entries look like 'int(8)'."""
    s = str(s).strip()
    if s.lower().startswith("int(") and s.endswith(")"):
        s = s[4:-1]
    return _num(s)


# ------------------------------------------------------------------ part parameters

def _wear(v):
    n = _num(v)
    if n is None:
        return None
    grade = "Good" if n >= 75 else "Worn" if n >= 40 else "Bad"
    return f"{n:.0f} % ({grade})"


def _installed(v):
    n = _num(v)
    if n is None:
        return None
    return "Not installed" if n <= 0 else "Installed"


# PT of a body part: index into the game's PaintMaterials list (level2, object PaintMaterials,
# list "PaintMaterials"; material names CAR_PAINT_RUSTY, _OVERSPRAY, _NEW, ...)
BODY_PAINTS = ["Rusty", "Overspray", "New paint", "Metallic", "Matte", "Decal", "HOT 1", "HOT 2",
               "GT 1", "GT 2", "HOT 1 (new)", "HOT 2 (new)", "GT 1 (new)", "GT 2 (new)"]
# PT of a rim: index into the list "Rims" (FSM Paint on every rim; RIM_PAINT_RUSTY, _REGULAR, ...)
RIM_PAINTS = ["Rusty", "Painted", "Polished", "Matte"]
# TT of a rim: index into TireDB "Materials" (FSM Use); 0 = the bare rim
TIRE_TYPES = ["No tyre", "Studded (standard)", "Gobra", "Studded (rally)", "Summer (new)",
              "Summer (old)", "Studded (Nuijapoika)", "Whitewall"]
# TS of a rim: index into the TireDB list of its inches (models TireSize_175-82-13, ...)
TIRE_SIZES = {"13": ["175/82 R13", "175/70 R13"], "14": ["175/75 R14", "175/60 R14"],
              "15": ["175/65 R15", "175/50 R15"]}


def _named(names, what):
    def rule(v):
        n = _num(v)
        if n is None:
            return None
        n = int(n)
        return names[n] if 0 <= n < len(names) else f"Unknown {what} ({n})"
    return rule


_paint_type = _named(BODY_PAINTS, "paint")


def _rim_rule(group_key, suffix):
    """Rules of the rim values (RIM13STEELa01PT, ...TT, ...TS), or None for other parts."""
    g = (group_key or "").upper()
    if not g.startswith("RIM"):
        return None
    if suffix == "PT":
        return _named(RIM_PAINTS, "rim finish")
    if suffix == "TT":
        return _named(TIRE_TYPES, "tyre")
    if suffix == "TS":
        sizes = TIRE_SIZES.get(g[3:5])
        return _named(sizes, "tyre size") if sizes else None
    return None


def _toe(v):
    n = _num(v)
    if n is None:
        return None
    return "OK" if abs(n) <= 0.1 else "Fails inspection (allowed ±0.1)"


def _belt(v):
    n = _num(v)
    if n is None:
        return None
    if n > 6:
        return "Too loose: the belt can come off (ideal 1.0)"
    return "Ideal" if abs(n - 1.0) <= 0.1 else "Ideal is 1.0"


def _mixture(v):
    # the setting is not the air-fuel ratio itself (that also depends on throttle,
    # temperature and choke); same range as the Rivett Report
    n = _num(v)
    if n is None:
        return None
    if 14.0 <= n <= 15.0:
        return "Usual setting (Fleetari sets 14.2 - 14.9)"
    return "Outside 14.0 - 15.0 (Fleetari sets 14.2 - 14.9)"


# suffix of every part
PART_SUFFIX = {
    "AID": _installed,
    "WEA": _wear,
    "PT": _paint_type,
}

# "<part global id>:<suffix>" (lower-case id, upper-case suffix)
PER_PART = {
    "vin204:DAT": _of(54),
    "vin201:DAT": _of(8.5),
    "vin106:DT1": lambda v: f"{_fmt(v, 0)} % dirty" if _num(v) is not None else None,
    "vin106:DT2": _of(3.7),
    "vin136:DT2": _of(6.3),
    "vin206:DT1": _of(1.0),
    "vin133:DAT": _belt,
    "vin113:DT1": _mixture,
    "vin209:TLS": _toe,
    "vin209:TRS": _toe,
    "vin506b:D2": _unit("km", 0),
    "vin506c:D2": _unit("km", 0),
}


# ------------------------------------------------------------------ single keys

_JOB_AD = {(None, 1): "Not called: the ad is active",
           2: "Called: the job starts when the save loads",
           (3, None): "Job taken: the number is disabled"}

SINGLE = {
    "08231206": ("Advert Mailer Job (phone 08-231206)", _stages(_JOB_AD)),
    "08712112": ("Taxi Driver Job (phone 08-712112)", _stages({
        (None, 1): "Not called: the ad shows when you are over 1 km away",
        2: "Called: the job starts when the save loads",
        (3, None): "Job taken: the number is disabled"})),
    "08609553": ("Corris for Sale, Reijo (phone 08-609553)", _stages({
        (None, 1): "Not called: the car ad is active",
        2: "Called: the car deal is in progress",
        (3, None): "Done: the ad is removed"})),
    "08642891": ("Garage Rent (phone 08-642891)", _stages({
        0: "No ad: the garage is not offered",
        1: "For rent: call to rent (garage locked)",
        2: "Rented: 310 mk a week, call again to cancel",
        3: "Evicted for debt: garage locked"})),
    "WorldDay": ("Day of the Week", _stages({i + 1: d for i, d in enumerate(DAYS)})),
    "WorldTime": ("Hour", lambda v: f"{int(_num(v)) % 24:02d}:00" if _num(v) is not None else None),
    "WorldDaysPassed": ("Days Passed", _unit("days", 0)),
    "WorldWeeksPassed": ("Weeks Passed", _unit("weeks", 0)),
    "TaxiJobStage": ("Taxi Job Stage", _stages({
        0: "Not started", 1: "Tutorial", 2: "Working",
        3: "Warning from the taxi owner (too few drives)"})),
    "TaxiJobMeetday": ("Taxi Job Meeting Day", _stages({i + 1: d for i, d in enumerate(DAYS[:5])})),
    "AdJobStage": ("Advert Mailer Stage", _stages({
        (None, 1): "No adverts to deliver", 2: "Tuesday batch", 5: "Friday batch"})),
    "AdJobSheets": ("Adverts Left", lambda v: f"{_fmt(v, 0)} of 30 adverts" if _num(v) is not None else None),
    "AdJobDelivered": ("Adverts Delivered", _unit("delivered", 0)),
    "CarBuyStage": ("Start Parts Generated", _stages({
        0: "Not generated yet (generated when the save loads)", 1: "Generated"})),
    "JacketState": ("Winter Jacket", _stages({0: "Not worn", 1: "Worn"})),
    "CoverallState": ("Winter Coverall", _stages({0: "Not worn", 1: "Worn"})),
    "SorbetWipers": ("Wipers", _stages({0: "Off", 1: "Slow", 2: "Fast"})),
    "GifuWipers": ("Wipers", _stages({0: "Off", 1: "Slow", 2: "Fast"})),
    "MopedFuelTapPos": ("Moped Fuel Tap", _stages({0: "On", 1: "Off", 2: "Reserve"})),
    "JokkeProjectStage": ("Jokke Stage", _stages({
        0: "Idle", 1: "Jokke job running", 2: "Jokke job: 'come pick me up'",
        94: "Event: fire", 95: "Event: fire", 96: "Event: explosion",
        97: "Event: explosion", 98: "Event: train", 99: "Event: train"})),
    "UncleStage1": ("Uncle Stage", lambda v: f"Story stage {_fmt(v, 0)} of 4" if _num(v) is not None else None),
    "AuctionStage1": ("Auction Stage", _stages({0: "Not held yet", 1: "Held (Saturday from week 2)"})),
    "Kela2FailType": ("Unemployment Benefit", _stages({0: "OK"}, default="Benefit stopped (reason code)")),
    "RentGarageDebt": ("Garage Rent Debt", lambda v: (
        None if _num(v) is None else
        f"{_fmt(v)} mk" + (" - warning (over 600)" if _num(v) > 600 else ""))),
    "PlayerMoney": ("Money", _unit("mk")),
    "PlayerMoneyBank": ("Bank Account", _unit("mk")),
    "FuelPriceGasoline": ("Fuel Price", _unit("mk/L")),
    "FuelPriceDiesel": ("Fuel Price", _unit("mk/L")),
    "FuelPriceFuelOil": ("Fuel Price", _unit("mk/L")),
}
for _k in ("CD1Place", "CD2Place", "CD3Place"):
    SINGLE[_k] = ("CD Place", _stages({(None, 0): "Not in a player"}, default="Inserted"))
for _k in ("KeyHome", "KeySatsuma", "KeyFerndale", "KeyHydrocopter"):
    SINGLE[_k] = ("Key", _stages({0: "No key", 1: "Have the key"}))
for _k in ("PlayerHunger", "PlayerThirst", "PlayerFatigue", "PlayerUrine", "PlayerDirtiness", "PlayerStress"):
    SINGLE[_k] = ("Player Need", _percent)


# ------------------------------------------------------------------ by type

def _color(value):
    try:
        from PyQt5.QtGui import QColor
        r, g, b, a = (float(getattr(value, c)) for c in "rgba")
    except Exception:
        return EMPTY
    c = QColor.fromRgbF(max(0, min(1, r)), max(0, min(1, g)), max(0, min(1, b)))
    text = c.name().upper()
    if abs(a - 1.0) > 0.001:
        text += f"  alpha {a:.2f}"
    return Info(text, c, None, f"R {r:.3f}  G {g:.3f}  B {b:.3f}  A {a:.3f}")


def _plain(x):
    """'int(8)' / 'string(Yeast)' / 'float(1.5)' -> the value inside."""
    t = str(x)
    i = t.find("(")
    if i > 0 and t.endswith(")") and t[:i] in ("int", "float", "string", "bool"):
        return t[i + 1:-1]
    return t


def _short_list(items, n=3):
    items = [_plain(x) for x in items]
    head = ", ".join(str(x) for x in items[:n])
    more = ", ..." if len(items) > n else ""
    word = "item" if len(items) == 1 else "items"
    return f"{len(items)} {word}" + (f": {head}{more}" if items else "")


def _bolts(value):
    vals = [_bolt_value(x) for x in value]
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    tight = sum(1 for v in vals if v >= BOLT_TIGHT)
    return f"{tight} of {len(vals)} bolt{'s' if len(vals) != 1 else ''} tight"


def _transform(key, value, group_key, lookup):
    try:
        x, y, z = float(value.pos.x), float(value.pos.y), float(value.pos.z)
    except Exception:
        return EMPTY
    xyz = f"{x:.0f}, {y:.0f}, {z:.0f}"
    # an installed part sits on the car: its stored position is not where it is
    if group_key and key.upper().endswith("POS"):
        aid = lookup(key[:-3] + "AID")
        if aid is not None and (_num(aid) or 0) > 0:
            return Info("On the car (installed)", None, None, f"Stored position {xyz}")
    from ui import world_map
    geo = world_map.scene_geometry()
    w, h = world_map.scene_size()
    px, py = geo.real_to_pixel(x, z, y)
    if not (0 <= px <= w and 0 <= py <= h):
        return Info(f"{xyz} (outside the map)", None, None, "")
    return Info(xyz, None, (x, y, z), "Click Map to see the point on the map")


def info(key, val_type, value, group_key=None, lookup=None):
    """See the module docstring. lookup(key) -> raw value of another key of the same file."""
    lookup = lookup or (lambda k: None)
    try:
        if key in SINGLE:
            name, rule = SINGLE[key]
            text = rule(value)
            return Info(text or "", None, None, name) if text else EMPTY

        suffix = key[len(group_key):].upper() if group_key and key.lower().startswith(group_key.lower()) else ""
        if suffix:
            gid = process_vin_data(group_key)[0].lower()
            rule = (PER_PART.get(f"{gid}:{suffix}") or _rim_rule(group_key, suffix)
                    or PART_SUFFIX.get(suffix))
            if rule and val_type in ("INT", "FLOAT"):
                text = rule(value)
                if text:
                    return Info(text, None, None, "")
            if suffix.endswith("BLT") and val_type == "LIST":
                text = _bolts(value)
                if text:
                    return Info(text, None, None, "A bolt is tight at 8")
            if suffix.endswith("TGH") and val_type in ("INT", "FLOAT"):
                bolts = lookup(key[:-3] + "BLT")
                if bolts:
                    return Info(f"{_fmt(value, 0)} of {len(bolts) * BOLT_TIGHT}", None, None,
                                "Sum of all bolts; a bolt is tight at 8")

        if val_type == "COLOR":
            return _color(value)
        if val_type == "TRANSFORM":
            return _transform(key, value, group_key, lookup)
        if val_type == "VECTOR":
            return Info(f"{float(value.x):.2f}, {float(value.y):.2f}, {float(value.z):.2f}", None, None, "")
        if val_type == "LIST":
            return Info(_short_list(value), None, None, "")
        if val_type == "DICTIONARY":
            pairs = [f"{_plain(k)}={_plain(v)}" for k, v in list(value.items())]
            return Info(_short_list(pairs, 2).replace("items", "entries").replace("item", "entry"),
                        None, None, "")
    except Exception:
        return EMPTY
    return EMPTY
