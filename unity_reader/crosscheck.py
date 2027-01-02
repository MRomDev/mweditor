"""Cross-check of the own reader against UnityPy: test builds and development only.

MWE releases ship without UnityPy; then available() is False and nothing here runs. Where it is
installed (test builds, the dev venv) every object the extractor reads can be read a second time by
UnityPy and compared field by field; each difference goes to the log, so a reader bug shows up the
first time a tester opens the 3D view instead of as a wrong picture later.

    cc = CrossCheck(log=print)            # None when UnityPy is missing
    cc.compare(info, ours)                # ours = info.read() (or decoded mesh / texture dicts)
    cc.summary()
"""
import math
import os
import sys
import time

_ENV_OFF = "MWE_NO_CROSSCHECK"


def _import_unitypy():
    if os.environ.get(_ENV_OFF):
        return None
    try:
        import UnityPy                    # noqa: F401
        return UnityPy
    except Exception:
        return None


def available():
    return _import_unitypy() is not None


def _norm(v):
    """Comparable form: bytes/str kept, tuples/lists as lists, dict recursively, floats as floats."""
    if isinstance(v, dict):
        if set(v) == {"m_FileID", "m_PathID"}:         # UnityPy's PPtr form -> ours (file_id, path_id)
            return [v["m_FileID"], v["m_PathID"]]
        return {k: _norm(x) for k, x in v.items() if not k.startswith("_")}
    if isinstance(v, (list, tuple)):
        return [_norm(x) for x in v]
    if isinstance(v, bytearray):
        return bytes(v)
    return v


def diff(a, b, path="", out=None, limit=20):
    """Differences between two normalised values: [(path, ours, theirs)]."""
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append((f"{path}/{k}", a.get(k, "<missing>"), b.get(k, "<missing>")))
            else:
                diff(a[k], b[k], f"{path}/{k}", out, limit)
        return out
    if isinstance(a, list) and isinstance(b, (bytes, str)):
        b = list(b.encode() if isinstance(b, str) else b)
    if isinstance(b, list) and isinstance(a, (bytes, str)):
        a = list(a.encode() if isinstance(a, str) else a)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append((f"{path}[len]", len(a), len(b)))
            return out
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out, limit)
            if len(out) >= limit:
                break
        return out
    if isinstance(a, float) or isinstance(b, float):
        try:
            fa, fb = float(a), float(b)
        except (TypeError, ValueError):
            out.append((path, a, b))
            return out
        if not (fa == fb or (math.isnan(fa) and math.isnan(fb)) or abs(fa - fb) <= 1e-6 * max(1.0, abs(fa))):
            out.append((path, a, b))
        return out
    if isinstance(a, bool) or isinstance(b, bool):
        if bool(a) != bool(b):
            out.append((path, a, b))
        return out
    if a != b:
        out.append((path, a, b))
    return out


class CrossCheck:
    """Reads the same objects with UnityPy and logs every difference."""

    def __new__(cls, *a, **k):
        if _import_unitypy() is None:
            return None
        return super().__new__(cls)

    def __init__(self, log=print, max_logged=200):
        self.UnityPy = _import_unitypy()
        self.log = log
        self.max_logged = max_logged
        self._files = {}
        self.checked = self.mismatched = self.failed = 0
        self.seconds = 0.0
        self.problems = []                  # (object, path, ours, theirs)

    def _their_file(self, path):
        sf = self._files.get(path)
        if sf is None:
            env = self.UnityPy.load(path)
            sf = self._files[path] = next(v for v in env.files.values() if hasattr(v, "objects"))
        return sf

    def theirs(self, info):
        """UnityPy's typetree dict of the same object (None if it cannot read it)."""
        obj = self._their_file(info.file.path).objects.get(info.path_id)
        if obj is None:
            return None
        if info.class_id == 114:          # script data after the header: the FSM reader's job
            return obj.read_typetree(check_read=False)
        return obj.read_typetree()

    def _report(self, what, problems):
        self.mismatched += 1
        for p in problems:
            self.problems.append((what,) + p)
            if len(self.problems) <= self.max_logged:
                self.log(f"[unity crosscheck] {what}: {p[0]}: ours={_short(p[1])} unitypy={_short(p[2])}")

    def compare(self, info, ours=None):
        """Compare the raw field tree of one object (ours defaults to info.read())."""
        t = time.perf_counter()
        what = f"{info.file.name}:{info.path_id} {info.type_name}"
        try:
            mine = _norm(ours if ours is not None else info.read())
            try:
                their = _norm(self.theirs(info))
            except Exception as e:
                self.failed += 1
                self.log(f"[unity crosscheck] {what}: UnityPy could not read it: {e}")
                return
            if their is None:
                self._report(what, [("", "object", "missing in UnityPy")])
                return
            problems = diff(mine, their)
            if problems:
                self._report(what, problems)
            self.checked += 1
        finally:
            self.seconds += time.perf_counter() - t

    def compare_values(self, what, mine, their):
        """Compare derived results (decoded mesh arrays, texture pixels...)."""
        problems = diff(_norm(mine), _norm(their))
        self.checked += 1
        if problems:
            self._report(what, problems)

    def summary(self):
        s = (f"[unity crosscheck] {self.checked} checked, {self.mismatched} with differences, "
             f"{self.failed} UnityPy failures, {self.seconds:.1f} s")
        self.log(s)
        return s


def _short(v, n=120):
    s = repr(v)
    return s if len(s) <= n else s[:n] + "..."


def add_unitypy_path(candidates):
    """Dev/test helper: put the first folder that has UnityPy on sys.path."""
    for c in candidates:
        if c and os.path.isdir(os.path.join(c, "UnityPy")) and c not in sys.path:
            sys.path.append(c)
            return c
    return None


# ---------------------------------------------------------------------------- derived results

def _floats(b):
    from array import array
    a = array("f")
    a.frombytes(b or b"")
    return list(a)


def _uints(b):
    from array import array
    a = array("I")
    a.frombytes(b or b"")
    return list(a)


def _mesh_check(self, info, geo):
    """Decoded geometry vs UnityPy's MeshHandler (positions, normals, uv0, triangles)."""
    from UnityPy.helpers.MeshHelper import MeshHandler
    t = time.perf_counter()
    what = f"{info.file.name}:{info.path_id} Mesh {geo.name} (decoded)"
    try:
        obj = self._their_file(info.file.path).objects[info.path_id]
        h = MeshHandler(obj.read())
        h.process()
        flat = lambda rows: [float(x) for r in (rows or []) for x in r]
        mine = {"positions": _floats(geo.positions), "normals": _floats(geo.normals),
                "uv0": _floats(geo.uv0), "triangles": [_uints(s) for s in geo.submeshes]}
        uv = [float(x) for r in (h.m_UV0 or []) for x in r[:2]]
        their = {"positions": flat(h.m_Vertices),
                 "normals": flat(h.m_Normals) if h.m_Normals and len(h.m_Normals) == len(h.m_Vertices) else [],
                 "uv0": uv if h.m_UV0 and len(h.m_UV0) == len(h.m_Vertices) else [],
                 "triangles": [[int(i) for tri in s for i in tri] for s in h.get_triangles()]}
        self.compare_values(what, mine, their)
    except Exception as e:
        self.failed += 1
        self.log(f"[unity crosscheck] {what}: UnityPy could not decode it: {e}")
    finally:
        self.seconds += time.perf_counter() - t


def _texture_check(self, info, rgba_bottom_up, w, h):
    """Decoded RGBA8 (bottom-up rows) vs UnityPy's image of level 0."""
    t = time.perf_counter()
    what = f"{info.file.name}:{info.path_id} Texture2D (decoded)"
    try:
        obj = self._their_file(info.file.path).objects[info.path_id]
        img = obj.read().image.convert("RGBA")            # UnityPy flips to top-down
        their = img.transpose(1).tobytes()                # FLIP_TOP_BOTTOM -> bottom-up like ours
        self.checked += 1
        if their != rgba_bottom_up:
            bad = sum(1 for i in range(0, min(len(their), len(rgba_bottom_up)), 4)
                      if their[i:i + 4] != rgba_bottom_up[i:i + 4])
            first = next((i for i in range(0, min(len(their), len(rgba_bottom_up)), 4)
                          if their[i:i + 4] != rgba_bottom_up[i:i + 4]), None)
            self._report(what, [(f"pixels ({w}x{h})", f"{bad} differ, first at {first // 4 if first is not None else '-'}: "
                                 f"{rgba_bottom_up[first:first + 4] if first is not None else ''}",
                                 their[first:first + 4] if first is not None else len(their))])
    except Exception as e:
        self.failed += 1
        self.log(f"[unity crosscheck] {what}: UnityPy could not decode it: {e}")
    finally:
        self.seconds += time.perf_counter() - t


CrossCheck.compare_mesh = _mesh_check
CrossCheck.compare_texture = _texture_check
