"""
Minimal readers for Unity 5.0 serialized MonoBehaviours used by My Winter Car:
PlayMakerFSM and the ArrayMaker collection proxies (PlayMakerArrayListProxy /
PlayMakerHashTableProxy).

The game's level files have no embedded type trees, so the field layout comes
from schemas generated from the game's own DLLs (fsm_schemas.py, produced with
Mono.Cecil). Only what the VIN extraction needs is decoded.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .fsm_schemas import SCHEMA

PPtr = Tuple[int, int]  # (file_id, path_id)


class _Reader:
    def __init__(self, data: bytes):
        self.b = data
        self.o = 0

    def align(self):
        self.o = (self.o + 3) & ~3

    _structs: Dict[str, struct.Struct] = {}

    def unpack(self, fmt: str):
        st = self._structs.get(fmt) or self._structs.setdefault(fmt, struct.Struct("<" + fmt))
        v = st.unpack_from(self.b, self.o)
        self.o += st.size
        return v

    def string(self) -> str:
        (n,) = self.unpack("i")
        if n < 0 or n > len(self.b) - self.o:
            raise ValueError(f"bad string length {n} at {self.o}")
        s = self.b[self.o:self.o + n].decode("utf-8", "replace")
        self.o += n
        self.align()
        return s


_S_I = struct.Struct("<i")
_COMPILED: Dict[str, Any] = {}


def _compile(key: str):
    """Reader function fn(r) for one schema key (compiled once: FSM data is read a lot)."""
    fn = _COMPILED.get(key)
    if fn is not None:
        return fn
    if key.startswith("arr:"):
        el = key[4:]
        if el in ("u8", "bool"):
            def fn(r):
                n = _S_I.unpack_from(r.b, r.o)[0]
                if n < 0 or n > 200000:
                    raise ValueError(f"bad array length {n} at {r.o}")
                r.o += 4
                v = list(r.b[r.o:r.o + n])
                r.o = (r.o + n + 3) & ~3
                return v
        else:
            efn = _compile(el)

            def fn(r, efn=efn):
                n = _S_I.unpack_from(r.b, r.o)[0]
                if n < 0 or n > 200000:
                    raise ValueError(f"bad array length {n} at {r.o}")
                r.o += 4
                return [efn(r) for _ in range(n)]
    elif key in ("bool", "u8", "i8"):
        def fn(r, is_bool=key == "bool"):
            v = r.b[r.o]
            r.o = (r.o + 4) & ~3                              # one byte, then align to 4
            return v != 0 if is_bool else v
    elif key == "str":
        def fn(r):
            n = _S_I.unpack_from(r.b, r.o)[0]
            if n < 0 or n > len(r.b) - r.o - 4:
                raise ValueError(f"bad string length {n} at {r.o}")
            s = r.b[r.o + 4:r.o + 4 + n].decode("utf-8", "replace")
            r.o = (r.o + 4 + n + 3) & ~3
            return s
    elif key == "curve":
        def fn(r):
            (n,) = r.unpack("i")
            keys = [r.unpack("4f") for _ in range(n)]
            r.unpack("ii")
            return {"keys": keys}
    elif key.startswith("cls:"):
        fields = None

        def fn(r, name=key[4:]):
            nonlocal fields
            if fields is None:
                fields = [(n, _compile(k)) for n, k in SCHEMA[name]]
            return {n: f(r) for n, f in fields}
    else:
        codes = {"u16": ("<H", True), "i16": ("<h", True), "i32": ("<i", False), "u32": ("<I", False),
                 "i64": ("<q", False), "u64": ("<Q", False), "f32": ("<f", False), "f64": ("<d", False),
                 "pptr": ("<iq", False)}
        if key in codes:
            st, align = struct.Struct(codes[key][0]), codes[key][1]
            single = key != "pptr"
        elif key.startswith("f32x"):
            st, align, single = struct.Struct(f"<{int(key[4:])}f"), False, False
        else:
            raise ValueError(f"unknown schema key {key}")

        def fn(r, st=st, align=align, single=single):
            v = st.unpack_from(r.b, r.o)
            r.o += st.size
            if align:
                r.o = (r.o + 3) & ~3
            return v[0] if single else v
    _COMPILED[key] = fn
    return fn


def _read(r: _Reader, key: str) -> Any:
    return _compile(key)(r)


def _read_behaviour(raw: bytes, cls: str) -> Dict[str, Any]:
    r = _Reader(raw)
    r.unpack("iq")          # m_GameObject
    r.o += 1                # m_Enabled
    r.align()
    r.unpack("iq")          # m_Script
    r.string()              # m_Name
    d = _read(r, "cls:" + cls)
    if r.o != len(raw):
        raise ValueError(f"{cls}: consumed {r.o} of {len(raw)} bytes")
    return d


def behaviour_owner(raw: bytes) -> int:
    """path_id of the GameObject a MonoBehaviour belongs to."""
    return struct.unpack_from("<q", raw, 4)[0]


def fsm_name(raw: bytes) -> Optional[str]:
    """Name of a PlayMakerFSM without reading the rest (None if raw is not one)."""
    try:
        o = 12 + 4 + 12                                        # m_GameObject, m_Enabled, m_Script
        n = _S_I.unpack_from(raw, o)[0]
        o = (o + 4 + n + 3) & ~3                               # m_Name
        o += 12                                                # Fsm.usedInTemplate
        n = _S_I.unpack_from(raw, o)[0]
        if n < 0 or n > 256 or o + 4 + n > len(raw):
            return None
        return raw[o + 4:o + 4 + n].decode("utf-8", "replace")
    except (struct.error, IndexError):
        return None


def read_fsm(raw: bytes) -> Optional[Dict[str, Any]]:
    try:
        return _read_behaviour(raw, "PlayMakerFSM")["fsm"]
    except Exception:
        return None


def read_collection(raw: bytes) -> Optional[Dict[str, Any]]:
    """ArrayList/HashTable proxy (both share the serialized layout)."""
    try:
        return _read_behaviour(raw, "PlayMakerArrayListProxy")
    except Exception:
        return None


_LISTS = (
    "preFillStringList", "preFillIntList", "preFillFloatList", "preFillBoolList",
    "preFillColorList", "preFillMaterialList", "preFillTextureList",
    "preFillGameObjectList", "preFillObjectList", "preFillVector3List",
)


def collection_values(d: Dict[str, Any]) -> Tuple[List[str], Dict[str, list]]:
    """(keys, {list_name: values}) for the non-empty prefill lists of a proxy."""
    return d.get("preFillKeyList") or [], {k: d[k] for k in _LISTS if d.get(k)}


def fsm_variables(fsm: Dict[str, Any]) -> Dict[str, Any]:
    """Flat {name: value} of an FSM's variables (string/int/float/bool/gameObject)."""
    out: Dict[str, Any] = {}
    v = fsm["variables"]
    for kind in ("floatVariables", "intVariables", "boolVariables", "stringVariables",
                 "gameObjectVariables"):
        for x in v[kind]:
            out[x["name"]] = x.get("value")
    return out


# ---------------------------------------------------------------------------- actions

def _param(ad: Dict[str, Any], i: int) -> Any:
    """Value of one action parameter: plain values as they are, variables as "$name"."""
    t = ad["paramDataType"][i]
    pos = ad["paramDataPos"][i]
    size = ad["paramByteDataSize"][i]
    bd = ad.get("byteData")
    b = bytes(bd[pos:pos + size]) if isinstance(bd, (list, bytes, bytearray)) else b""
    try:
        if t == 2:
            return struct.unpack("<f", b[:4])[0]
        if t in (0, 7):
            return struct.unpack("<i", b[:4])[0]
        if t == 1:
            return bool(b[0])
        if t in (15, 16):                                   # FsmFloat / FsmInt: value, useVariable, name
            val = struct.unpack("<f" if t == 15 else "<i", b[:4])[0]
            use = b[4] if len(b) > 4 else 0
            return "$" + b[5:].decode("utf-8", "replace").strip("\0") if use else val
        if t == 17:                                         # FsmBool
            use = b[1] if len(b) > 1 else 0
            return "$" + b[2:].decode("utf-8", "replace").strip("\0") if use else bool(b[0])
        if t == 18:                                         # FsmString
            s = ad["fsmStringParams"][pos]
            return "$" + s.get("name", "") if s.get("useVariable") else s.get("value")
        if t == 23:                                         # FsmEvent
            return "->" + b.decode("utf-8", "replace")
        if t == 3:
            return b.decode("utf-8", "replace")
        if t == 19:                                         # FsmGameObject
            g = ad["fsmGameObjectParams"][pos]
            return "$" + g.get("name", "") if g.get("useVariable") else ("go", g.get("value"))
        if t == 39:                                         # FsmVar
            fv = ad["fsmVarParams"][pos]
            return "$" + fv.get("variableName", "") if fv.get("useVariable") else "var"
    except Exception:
        return None
    return ("type", t)


def actions(fsm: Dict[str, Any]) -> Dict[str, List[Tuple[str, List[Tuple[str, Any]]]]]:
    """{state name: [(action class name, [(parameter name, value)])]}."""
    out: Dict[str, List[Tuple[str, List[Tuple[str, Any]]]]] = {}
    for st in fsm.get("states", []):
        ad = st["actionData"]
        names = ad["actionNames"]
        starts = list(ad["actionStartIndex"]) + [len(ad["paramDataType"])]
        acts = []
        for k, an in enumerate(names):
            acts.append((an.split(".")[-1], [(ad["paramName"][i], _param(ad, i))
                                             for i in range(starts[k], starts[k + 1])]))
        out[st["name"]] = acts
    return out


def string_params(fsm: Dict[str, Any], name: str) -> List[str]:
    """Every plain string value of the parameters called name, in all states (e.g. "reference")."""
    out = []
    for acts in actions(fsm).values():
        for _a, ps in acts:
            for n, v in ps:
                if n == name and isinstance(v, str) and not v.startswith(("$", "->")):
                    out.append(v)
    return out
