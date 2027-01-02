"""The game's serialized files through MWE's own Unity reader, with cross-file references.

Read-only: the files are opened for reading, nothing is ever written next to the game.
"""
import math
import os

from unity_reader import SerializedFile, fsm

FILES = ["level2", "sharedassets0.assets", "sharedassets1.assets", "sharedassets2.assets",
         "sharedassets3.assets", "sharedassets4.assets", "resources.assets"]

GAMEOBJECT, TRANSFORM, MATERIAL, MESHRENDERER, TEXTURE2D, MESHFILTER, MESH, SHADER, MONOBEHAVIOUR = \
    1, 4, 21, 23, 28, 33, 43, 48, 114


def source_files(data_dir):
    """The files every product depends on (for the cache fingerprint)."""
    return [os.path.join(str(data_dir), f) for f in FILES if os.path.exists(os.path.join(str(data_dir), f))]


class Game:
    """All serialized files the extractors use. Objects are read once and kept (by file, path id).
    crosscheck: a unity_reader.crosscheck.CrossCheck (test builds) or None; every object this
    class reads is then read a second time by UnityPy and compared."""

    def __init__(self, data_dir, log=print, crosscheck=None):
        self.dir = str(data_dir)
        self.log = log
        self.cc = crosscheck
        self.files = {}
        for fn in FILES:
            p = os.path.join(self.dir, fn)
            if os.path.exists(p):
                self.files[fn] = SerializedFile(p)
        if "level2" not in self.files:
            raise FileNotFoundError(f"level2 not found in {self.dir}")
        self._cache = {}
        self._by_class = {}
        self._fsms = {}

    def close(self):
        for sf in self.files.values():
            sf.close()

    # ------------------------------------------------------------------ objects
    def read(self, info):
        key = (info.file.name, info.path_id)
        v = self._cache.get(key)
        if v is None:
            v = self._cache[key] = info.read()
            if self.cc is not None:
                self.cc.compare(info, v)
        return v

    def info(self, file_key, path_id):
        return self.files[file_key].objects.get(path_id)

    def resolve(self, file_key, pptr):
        """(file key, ObjectInfo) of a PPtr (file_id, path_id) seen in file_key; (None, None) if empty."""
        fid, pid = pptr
        if not pid:
            return None, None
        if fid == 0:
            key = file_key
        else:
            sf = self.files[file_key]
            if fid - 1 >= len(sf.externals):
                return None, None
            key = os.path.basename(sf.externals[fid - 1].replace("\\", "/"))
            if key not in self.files:
                return None, None
        return key, self.files[key].objects.get(pid)

    def of_class(self, file_key, class_id):
        k = (file_key, class_id)
        if k not in self._by_class:
            self._by_class[k] = self.files[file_key].of_class(class_id)
        return self._by_class[k]

    def transforms(self, file_key):
        """{game object path id: Transform fields}."""
        k = ("T", file_key)
        if k not in self._by_class:
            self._by_class[k] = {t["m_GameObject"][1]: t
                                 for t in (self.read(o) for o in self.of_class(file_key, TRANSFORM))}
        return self._by_class[k]

    def transform(self, file_key, pptr):
        _key, info = self.resolve(file_key, pptr)
        return self.read(info) if info is not None else None

    def game_object(self, file_key, pptr):
        _key, info = self.resolve(file_key, pptr)
        return self.read(info) if info is not None else None

    def components(self, file_key, class_id):
        """{game object path id: fields} of one component class."""
        k = ("C", file_key, class_id)
        if k not in self._by_class:
            self._by_class[k] = {d["m_GameObject"][1]: d
                                 for d in (self.read(o) for o in self.of_class(file_key, class_id))}
        return self._by_class[k]

    def behaviours(self, file_key):
        """{game object path id: [raw MonoBehaviour bytes]}."""
        k = ("B", file_key)
        if k not in self._by_class:
            out = {}
            for o in self.of_class(file_key, MONOBEHAVIOUR):
                raw = self.read(o)["_raw"]
                out.setdefault(fsm.behaviour_owner(raw), []).append(raw)
            self._by_class[k] = out
        return self._by_class[k]

    def fsm(self, raw, names=None):
        """Parsed PlayMakerFSM of raw MonoBehaviour bytes (cached); None if it is not one, or if
        names is given and the FSM is called otherwise (checked without parsing it)."""
        if names is not None and fsm.fsm_name(raw) not in names:
            return None
        k = id(raw)
        hit = self._fsms.get(k)
        if hit is None:
            hit = self._fsms[k] = (raw, fsm.read_fsm(raw))          # raw kept: id stays unique
        return hit[1]

    def roots(self, file_key):
        """{name: game object path id} of the top-level objects (first of each name)."""
        out = {}
        for gid, t in self.transforms(file_key).items():
            if not t["m_Father"][1]:
                out.setdefault(self.game_object(file_key, t["m_GameObject"])["m_Name"], gid)
        return out


# ---------------------------------------------------------------------------- math (row-major 4x4)

IDENTITY = ((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0))


def trs(t):
    """Local matrix of a Transform (same formula as the VIN Viewer's extractor)."""
    p, q, s = t["m_LocalPosition"], t["m_LocalRotation"], t["m_LocalScale"]
    x, y, z, w = q["x"], q["y"], q["z"], q["w"]
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    sx, sy, sz = s["x"], s["y"], s["z"]
    return ((((1 - 2 * (y * y + z * z)) * sx), (2 * (x * y - z * w)) * sy, (2 * (x * z + y * w)) * sz, p["x"]),
            ((2 * (x * y + z * w)) * sx, (1 - 2 * (x * x + z * z)) * sy, (2 * (y * z - x * w)) * sz, p["y"]),
            ((2 * (x * z - y * w)) * sx, (2 * (y * z + x * w)) * sy, (1 - 2 * (x * x + y * y)) * sz, p["z"]),
            (0.0, 0.0, 0.0, 1.0))


def mul(a, b):
    return tuple(tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] + a[i][3] * b[3][j]
                       for j in range(4)) for i in range(4))


def as_list(m):
    return [list(r) for r in m]
