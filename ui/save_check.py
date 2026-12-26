"""Checks run before saving (Options > Check issues when saving).

Only values the game can never have are reported, so a warning always means something:
  - NaN / infinite numbers (a float, vector, colour or transform component)
  - wear (keys ending in WEA) outside 0..100
  - negative bolt tightness (TGH) or bolt values (BLT)
  - transforms with a zero scale (the object becomes invisible / loses its collider)
"""

import math
import re


def _bad(v):
    return isinstance(v, float) and (math.isnan(v) or math.isinf(v))


def _components(value):
    """Numbers inside vectors, colours and transforms."""
    for attr in ("x", "y", "z", "w", "r", "g", "b", "a"):
        if hasattr(value, attr):
            yield attr, getattr(value, attr)
    for part in ("pos", "rot", "scale"):
        sub = getattr(value, part, None)
        if sub is not None:
            for attr, v in _components(sub):
                yield f"{part}.{attr}", v


def _list_number(s):
    m = re.match(r"^(?:int|float)\((-?[\d.eE+-]+|nan|inf|-inf)\)$", str(s))
    return float(m.group(1)) if m else None


def find_issues(files_data):
    """[(file, key, message)] for every impossible value in the open files."""
    issues = []
    for fname, data in files_data.items():
        for key, entry in data.items():
            if not isinstance(entry, dict):
                continue
            t, v = entry.get("type"), entry.get("value")
            up = key.upper()
            if t == "FLOAT":
                if _bad(v):
                    issues.append((fname, key, f"value is {v}"))
                elif up.endswith("WEA") and not (0.0 <= v <= 100.0):
                    issues.append((fname, key, f"wear {v:g} is outside 0..100"))
                elif up.endswith("TGH") and v < 0:
                    issues.append((fname, key, f"bolt tightness {v:g} is negative"))
            elif t in ("VECTOR", "COLOR", "TRANSFORM", "QUATERNION"):
                for name, c in _components(v):
                    if _bad(c):
                        issues.append((fname, key, f"{name} is {c}"))
                if t == "TRANSFORM":
                    sc = getattr(v, "scale", None)
                    if sc is not None and 0.0 in (sc.x, sc.y, sc.z):
                        issues.append((fname, key, "scale has a 0: the object would vanish"))
            elif t == "LIST" and up.endswith("BLT"):
                nums = [_list_number(x) for x in (v or [])]
                if any(n is not None and (n < 0 or math.isnan(n)) for n in nums):
                    issues.append((fname, key, f"bolt values {v} contain a negative number"))
    return issues


def describe(issues, limit=25):
    lines = [f"{f}: {k} - {m}" for f, k, m in issues[:limit]]
    if len(issues) > limit:
        lines.append(f"... and {len(issues) - limit} more")
    return "\n".join(lines)
