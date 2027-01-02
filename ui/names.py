"""The one place every window gets display names from.

    names.display_name("VIN1331WEA")   -> "Alternator 1"        (part name + instance)
    names.part_name("vin133")           -> "Alternator"          (None if unknown)
    names.param_name("vin204", "DAT")   -> "Fuel Level"          (per part, then common)
    names.item_name("coolant")          -> "Coolant"
    names.param_of("VIN1331WEA", "VIN1331") -> "Condition (Wear)"

Sources, later ones win:
  1. ui/names_data.py   generated from the review table (mwe_data/export_names.py);
                        do not edit it by hand
  2. mwe.ini, section "Localization"   the user's own names ("key" "name"), added on top
Options > Display Raw Names makes display_name() return the key itself.
"""

from ui import names_data
from ui.localization import process_vin_data

_overrides = {}
_raw = False


def set_overrides(mapping):
    """User names from mwe.ini (group key -> name). They extend the built-in names."""
    global _overrides
    _overrides = {str(k).lower(): v for k, v in (mapping or {}).items() if v}


def set_raw(on):
    global _raw
    _raw = bool(on)


def is_raw():
    return _raw


def part_name(group):
    """Name of a part group ("vin133", "carb2brla"), or None."""
    g = str(group).lower()
    return _overrides.get(g) or names_data.PART_NAMES.get(g) or names_data.ITEM_NAMES.get(g)


def item_name(group):
    g = str(group).lower()
    return _overrides.get(g) or names_data.ITEM_NAMES.get(g) or names_data.PART_NAMES.get(g)


# suffixes names_data.py (generated) does not name: the rims' values (FSMs Paint, Data, Use)
EXTRA_PARAM_NAMES = {"PC": "Paint Colour", "TT": "Tyre Type", "TS": "Tyre Size"}


def param_name(group, suffix):
    """Name of a save-key suffix of a part: per-part name first, then the common one."""
    s = str(suffix).upper()
    return (names_data.PARAM_NAMES.get(f"{str(group).lower()}:{s}")
            or names_data.PARAM_NAMES.get(s) or EXTRA_PARAM_NAMES.get(s) or s)


def param_of(key, group_key):
    """Name of the parameter `key` holds inside its group ("VIN1331WEA" in "VIN1331" ->
    "Condition (Wear)"), or None when unknown or in raw mode."""
    if _raw or not group_key or len(key) <= len(group_key) or not key.lower().startswith(group_key.lower()):
        return None
    suffix = key[len(group_key):].upper()
    global_id, _ = process_vin_data(group_key)
    name = param_name(global_id, suffix)
    return None if name == suffix else name


# Whole save keys that are not parts or items (names_data.py is generated: keep these here).
# The ad phone numbers: what each number's state is, see ui/value_info.py.
KEY_NAMES = {
    "08231206": "Advert Mailer Job (phone 08-231206)",
    "08712112": "Taxi Driver Job (phone 08-712112)",
    "08609553": "Corris for Sale, Reijo (phone 08-609553)",
    "08642891": "Garage Rent (phone 08-642891)",
}


def display_name(key, raw=None):
    """What a window shows for a save key: "Alternator 1" for VIN1331..., the key if unknown."""
    if _raw if raw is None else raw:
        return key
    whole = _overrides.get(str(key).lower()) or KEY_NAMES.get(str(key))
    if whole:
        return whole
    global_id, local_id = process_vin_data(key)
    name = part_name(global_id) if global_id else None
    if name:
        return f"{name} {local_id}".strip()
    return f"{global_id} {local_id}".strip() if global_id else key


def all_part_names():
    """{group: name} with the user's names applied (for lists and exports)."""
    out = dict(names_data.PART_NAMES)
    out.update(_overrides)
    return out
