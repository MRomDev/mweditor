"""Cache product "parts": game data about Corris parts that diagnostics and the 3D views need,
read from the user's own game files (only sizes and names of bolts are shipped with MWE, in
ui/bolt_data.py; positions and everything below are extracted here).

  <dir>/parts.json
    bolts:     {save key base: {file, instance, name, car_space, point, blt_count, sizes_mm,
                bolts: [{kind, index, size, mm, tool, part, path, active, matrix, matrix_part,
                         local_z, slide, fsm_states}]}}   (matrices: row-major 4x4, Unity space,
                relative to the prefab root / to CORRIS for scene bolts)
    spawners:  [{spawner, prefab, point, min_wear}]     shop / start spawners (FSM "Spawn")
    points:    {VINP_*: {AssemblyID, TightnessMax, blocked_by, other_vars}}
    assembly:  {list name: [None, point for AID 1, point for AID 2, ...]}  ("AssembyDatabase", sic)
    prefabs:   {prefab: {file, fsms, data, bolts}}       Data FSM variables of spawnable prefabs
    wires:     {save key (WiringBatteryGround...): model under CORRIS/Wiring/Parts}

Bolt facts [game]: a bolt is a GameObject "BoltPM" with FSM "Screw" and one child "bolt<N>"; N is
the index in the part's "Bolts" list (saved as <key>BLT); the child's x scale is the bolt size
(x10 = mm); FSM Screw moves the child along BoltPM's local z: z = -tightness/400.
"""
import json
import os
import time

from unity_reader import fsm
from .game import GAMEOBJECT, MONOBEHAVIOUR, TRANSFORM, as_list, mul, trs

VERSION = 1
SCENE_POINTS = {"VIN1110": "VINP_Cylinderhead", "EXTCLAMP0": "VINP_ExtinguisherClamp",
                "RADARBUSTER": "VINP_RadarBusterCorris", "STEERSPORTa1": "VINP_SteeringWheel",
                "RACEGRILLEa0": "VINP_Grille"}
TOOLS = {"spanner/socket (N)": "size N/10 (N = 5...15 mm): x scale of the tool's 'mesh' child",
         "screwdriver": 0.65, "spark plug wrench": 0.55, "sparkplug socket (ratchet)": 0.55,
         "lug wrench": 1.55, "ruler / bare hands": 0.0,
         "rule": "fits when |bolt size - tool size| <= 0.02 (level2 Raycast FSM Check); "
                 "smaller tool -> yellow, bigger bolt -> red"}
IDENTITY = ((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0))


class _Tree:
    """Names, parents and transforms of one file, by game object path id."""

    def __init__(self, game, key):
        self.g, self.key = game, key
        self.name, self.active = {}, {}
        for o in game.of_class(key, GAMEOBJECT):
            d = game.read(o)
            self.name[o.path_id], self.active[o.path_id] = d["m_Name"], bool(d["m_IsActive"])
        self.tr = game.transforms(key)
        go_of_tr = {}
        for o in game.of_class(key, TRANSFORM):
            go_of_tr[o.path_id] = game.read(o)["m_GameObject"][1]
        self.go_of_tr = go_of_tr
        self.parent = {go: (go_of_tr.get(t["m_Father"][1]) if t["m_Father"][1] else None)
                       for go, t in self.tr.items()}

    def chain(self, go):
        out = []
        while go is not None:
            out.append(go)
            go = self.parent.get(go)
        return out[::-1]

    def rel(self, go, base):
        c = self.chain(go)
        i = c.index(base) if base in c else 0
        m = IDENTITY
        for x in c[i + 1:]:
            m = mul(m, trs(self.tr[x]))
        return m, "/".join(self.name.get(x, "?") for x in c[i:])

    def children(self, go):
        t = self.tr.get(go)
        return [self.go_of_tr.get(c[1]) for c in (t["m_Children"] if t else [])]


def _r6(m):
    return [[round(x, 6) for x in r] for r in m]


def _bolts(game, key, tree, names):
    out = []
    for gid, raws in game.behaviours(key).items():
        for raw in raws:
            f = game.fsm(raw, ("Data", "Screw"))
            if f is None:
                continue
            if f["name"] == "Data":
                nm = fsm.fsm_variables(f).get("Name")
                if isinstance(nm, str) and nm:
                    names.setdefault(tree.name.get(gid, "?"), nm)
                continue
            if f["name"] != "Screw":
                continue
            v = fsm.fsm_variables(f)
            if "Boltsize" not in v:
                continue
            refs = sorted(set(fsm.string_params(f, "reference")))
            kids = [k for k in tree.children(gid) if k is not None]
            kids = [k for k in kids if tree.name.get(k, "").lower().startswith("bolt")] or kids
            part_ref = v.get("ThisPart")
            part_go = part_ref[1] if isinstance(part_ref, (tuple, list)) and part_ref[1] else None
            root = tree.chain(gid)[0]
            states = sorted(s["name"] for s in f["states"])
            mown = tree.rel(gid, root)[0]
            for k in kids:
                m, path = tree.rel(k, root)
                bn = tree.name.get(k, "")
                idx = int(bn[4]) if len(bn) > 4 and bn[4].isdigit() else None
                t = tree.tr[k]
                size = round(float(t["m_LocalScale"]["x"]), 3)
                mpart = tree.rel(k, part_go)[0] if part_go in tree.chain(k) else None
                out.append({
                    "file": key.replace(".assets", ""), "root": tree.name.get(root, "?"), "path": path,
                    "part": tree.name.get(part_go) if part_go else None,
                    "index": idx, "size": size, "mm": round(size * 10, 1), "lists": refs, "fsm_states": states,
                    "active": all(tree.active.get(x, True) for x in tree.chain(k)),
                    "matrix": _r6(m), "matrix_part": _r6(mpart) if mpart is not None else None,
                    "local_z": round(float(t["m_LocalPosition"]["z"]), 6),
                    "slide": [round(mown[i][2], 6) for i in range(3)],
                })
    return out


def _bolt_table(game, trees):
    names = {}
    allb = _bolts(game, "sharedassets3.assets", trees["sharedassets3.assets"], names) + \
        _bolts(game, "level2", trees["level2"], names)
    for b in allb:
        last = b["path"].rsplit("/", 1)[-1]
        b["kind"] = ("bolt" if b["lists"] == ["Bolts"] else "valve" if b["lists"] == ["Valves"]
                     else "adjust" if last.startswith("adjustmentbolt")
                     else "drain" if "Drain" in b["fsm_states"] else "other")
        b["tool"] = ("hand" if "/Pin/" in b["path"] else "screwdriver" if abs(b["size"] - 0.65) < 0.02
                     else f'{b["mm"]:g} mm')
        b["key"] = b["root"] if b["file"] == "sharedassets3" else (b["part"] or b["root"])
        b["instance"] = b["file"] == "sharedassets3"
    parts = {}
    order = {"bolt": 0, "valve": 1, "drain": 2, "adjust": 3, "other": 4}
    for b in sorted(allb, key=lambda b: (b["key"], order[b["kind"]], b["index"] if b["index"] is not None else 99)):
        e = parts.setdefault(b["key"], {"file": b["file"], "instance": b["instance"], "name": names.get(b["key"]),
                                        "car_space": b["root"] == "CORRIS", "point": SCENE_POINTS.get(b["key"]),
                                        "bolts": []})
        e["bolts"].append({k: b[k] for k in ("kind", "index", "size", "mm", "tool", "part", "path", "active",
                                             "matrix", "matrix_part", "local_z", "slide", "fsm_states")})
    for e in parts.values():
        bl = [x for x in e["bolts"] if x["kind"] == "bolt"]
        e["blt_count"] = len(bl)
        e["sizes_mm"] = sorted({x["mm"] for x in bl})
    return parts


def _plain(v):
    return v if isinstance(v, (str, int, float, bool)) or v is None else str(v)


def _spawners_points(game, trees):
    tree = trees["level2"]

    def ext_name(pp):
        key, info = game.resolve("level2", tuple(pp))
        if info is None:
            return None
        t = trees.get(key)
        if t is None:
            t = trees[key] = _Tree(game, key)
        return t.name.get(info.path_id)
    spawners, points = [], {}
    for gid, raws in game.behaviours("level2").items():
        owner = tree.name.get(gid)
        for raw in raws:
            f = game.fsm(raw, ("Spawn", "Data") if owner and owner.startswith("VINP_") else ("Spawn",))
            if f is None:
                continue
            v = fsm.fsm_variables(f)
            if f["name"] == "Spawn" and "Prefab" in v:
                pf, vp = v.get("Prefab"), v.get("VINP")
                spawners.append({"spawner": owner,
                                 "prefab": ext_name(pf) if isinstance(pf, (tuple, list)) else None,
                                 "point": ext_name(vp) if isinstance(vp, (tuple, list)) and vp[1] else None,
                                 "min_wear": v.get("MinimumWear")})
            if owner and owner.startswith("VINP_") and f["name"] == "Data":
                blk = {k: tree.name.get(val[1]) for k, val in v.items()
                       if k.startswith("db_") and isinstance(val, (tuple, list))}
                points[owner] = {"AssemblyID": v.get("AssemblyID"), "TightnessMax": v.get("TightnessMax"),
                                 "blocked_by": blk,
                                 "other_vars": {k: _plain(val) for k, val in v.items()
                                                if not isinstance(val, (tuple, list))
                                                and k not in ("AssemblyID", "TightnessMax")}}
    return sorted(spawners, key=lambda s: str(s["prefab"])), dict(sorted(points.items()))


def _assembly(game, trees):
    tree = trees["level2"]
    db = next((gid for gid, n in tree.name.items() if n == "AssembyDatabase"), None)
    out = {}
    for raw in game.behaviours("level2").get(db, []):
        d = fsm.read_collection(raw)
        if d and d.get("referenceName"):
            out[d["referenceName"]] = [tree.name.get(p[1]) if p[1] else None
                                       for p in d.get("preFillGameObjectList") or []]
    return out


def _prefab_data(game, trees, want):
    out = {}
    for i in range(5):
        key = f"sharedassets{i}.assets"
        if key not in game.files:
            continue
        tree = trees.get(key) or trees.setdefault(key, _Tree(game, key))
        beh = game.behaviours(key)
        for gid, n in tree.name.items():
            if n not in want or n in out:
                continue
            fs = [f for f in (game.fsm(raw) for raw in beh.get(gid, [])) if f]
            data = next((f for f in fs if f["name"] == "Data"), None)
            if data is None:
                continue
            v = {k: _plain(val) for k, val in fsm.fsm_variables(data).items() if not isinstance(val, (tuple, list))}
            bolts_go = next((k for k in tree.children(gid) if tree.name.get(k) == "Bolts"), None)
            out[n] = {"file": f"sharedassets{i}", "fsms": [f["name"] for f in fs], "data": v,
                      "bolts": len(tree.children(bolts_go)) if bolts_go else 0}
    return dict(sorted(out.items()))


def _wires(game, trees):
    tree = trees["level2"]
    out = {}
    for gid, raws in game.behaviours("level2").items():
        owner = tree.name.get(gid, "")
        if not owner.startswith("Wiring"):
            continue
        for raw in raws:
            f = game.fsm(raw, ("Data",))
            if f:
                m = fsm.fsm_variables(f).get("WireMesh")
                if isinstance(m, (tuple, list)) and len(m) > 1 and m[1]:
                    out[owner] = tree.name.get(m[1])
    return dict(sorted(out.items()))


def build(game, out_dir, log=print, progress=None):
    t0 = time.time()
    step = progress or (lambda f, text="": None)
    step(0.05, "Indexing scene")
    trees = {"level2": _Tree(game, "level2"), "sharedassets3.assets": _Tree(game, "sharedassets3.assets")}
    step(0.3, "Bolts")
    bolts = _bolt_table(game, trees)
    step(0.6, "Spawners and install points")
    spawners, points = _spawners_points(game, trees)
    assembly = _assembly(game, trees)
    step(0.8, "Prefab data")
    prefabs = _prefab_data(game, trees, {s["prefab"] for s in spawners if s["prefab"]})
    wires = _wires(game, trees)
    data = {"version": VERSION, "tools": TOOLS, "bolts": bolts, "spawners": spawners, "points": points,
            "assembly": assembly, "prefabs": prefabs, "wires": wires}
    tmp = os.path.join(str(out_dir), "parts.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, default=str)
    os.replace(tmp, os.path.join(str(out_dir), "parts.json"))
    step(1.0, "Done")
    summary = {"bolt_roots": len(bolts), "bolts": sum(len(e["bolts"]) for e in bolts.values()),
               "spawners": len(spawners), "points": len(points), "assembly_lists": len(assembly),
               "prefabs": len(prefabs), "wires": len(wires), "seconds": round(time.time() - t0, 1)}
    log(f"  parts: {summary}")
    return summary
