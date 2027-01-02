r"""mwe3d.corris: the Corris and its parts, drawn the same way by every plugin.

Reads what MWE's game cache extracted from the user's own game files (product "corris":
scene.json, meshes/*.mwm, textures/*.mwt; product "parts": parts.json) - nothing of the game is
shipped. No numpy: meshes and textures go from the cache files straight to the GPU.

    car = CorrisModel(cache().get("corris"), cache().get("parts"))
    objs = car.build(spec)                    # spec: corris_vin.vin.VinSpec (parts by slot)
    car.mark_slot(scene, "VINP_Alternator")   # red, seen through the car
    car.ghost_part(scene, "VINP_Starter", "VIN123")   # a missing part, as a red outline
    car.mark_bolts(scene, "VINP_Alternator", [1])     # a marker on bolt 1 of that part
"""
import json
from pathlib import Path

from . import mathx as M
from game_cache import formats

from .renderer import Marker, Material, MeshData, Obj

# suffixes of the save values of one part (VIN2041AID, VIN2041BLT, ...), longest first
PART_SUFFIXES = ("wea", "blt", "pos", "tgh", "dat", "aid", "dt1", "dt2", "rgb", "ts", "tt", "pt")
SKIP_NAMES = ("frozen", "frost", "broken", "decal", "brokenpivot", "dummy")
RED = (1.0, 0.18, 0.12)
YELLOW = (1.0, 0.78, 0.1)


class CorrisModel:
    def __init__(self, cache_dir, parts_dir=None):
        """cache_dir: the game cache's "corris" folder; parts_dir: its "parts" folder (bolt
        slides, wires, install points; optional for a part preview)."""
        self.dir = Path(cache_dir)
        p = self.dir / "scene.json"
        if not p.exists():
            raise FileNotFoundError(f"No Corris model at {p}: the game cache is not built yet.")
        self.scene = json.loads(p.read_text(encoding="utf-8"))
        self.materials, self.tables = self.scene["materials"], self.scene["tables"]
        self._meshes = {}
        self.slots = {}          # slot -> world matrix (GL space) after build()
        self.missing = []
        self.slides = {}         # where each bolt slides when tightened: {prefab: {path: (local_z, axis)}}
        self.parts_data = {}
        if parts_dir and (Path(parts_dir) / "parts.json").exists():
            self.parts_data = json.loads((Path(parts_dir) / "parts.json").read_text(encoding="utf-8"))
            for key, part in self.parts_data.get("bolts", {}).items():
                for b in part["bolts"]:
                    if "slide" in b:
                        self.slides.setdefault(key, {})[b["path"]] = (b["local_z"], tuple(b["slide"]))

    # ---------------------------------------------------------------- data
    def mesh(self, mid):
        m = self._meshes.get(mid)
        if m is None:
            h, blob = formats.read_mesh(self.dir / "meshes" / f"{mid.replace(':', '_')}.mwm")

            def part(r):
                return bytes(blob[r[0]:r[0] + r[1]]) if r else None
            subs = [bytes(blob[o:o + 4 * n]) for o, n in h["subs"]]
            m = self._meshes[mid] = MeshData(mid, part(h["v"]), part(h["n"]), part(h["uv"]), subs)
        return m

    def texture(self, tid):
        if not tid:
            return None
        p = self.dir / "textures" / f"{tid.replace(':', '_')}.mwt"
        return str(p) if p.exists() else None

    def mat_name(self, mid):
        return self.materials[mid]["name"] if mid and mid in self.materials else ""

    # ---------------------------------------------------------------- materials (as VIN Viewer)
    def base_material(self, mid):
        m = self.materials.get(mid) if mid else None
        if m is None:
            return Material()
        col = m["colors"].get("_Color", [1, 1, 1, 1])[:3]
        name = m["name"].lower()
        mat = Material(col, self.texture(m.get("texture")), detail=self.texture(m.get("detail")),
                       detail_scale=m.get("detail_scale") or (1.0, 1.0),
                       detail_mask=self.texture(m.get("detail_mask")))
        if "window" in name or "glass" in name or "windshield" in name:
            mat = Material((0.55, 0.62, 0.66), None, 0.28, 1.0, 80, glass=True)
        elif "chrome" in name or "polish" in name or "mirror" in name:
            mat.specular, mat.power = 0.9, 60
        elif name.startswith("rim_paint"):
            mat.specular, mat.power = 0.6, 40
        elif "tire" in name:
            mat.specular = 0.05
        elif "shadow" in name:
            mat.opacity = 0.0
        return mat

    def _paint(self, spec):
        mat = self.base_material(self.tables["paint_materials"][spec.paint_type])
        mat.specular, mat.power, mat.ambient, mat.diffuse = 0.55, 45, 0.12, 0.85
        if spec.trim != "GT":
            col = self.tables["factory_colors"].get(spec.paint_code, [0.8, 0.8, 0.8, 1])
            mat.color = tuple(col[:3])       # tint: the shader multiplies the texture by it
        else:
            mat.color = (1.0, 1.0, 1.0)
        return mat

    def _glass(self, spec, windshield):
        m = Material((0.5, 0.58, 0.62), None, 0.25, 1.0, 90, glass=True)
        if windshield and spec.windshield == "2":
            m.color, m.opacity = (0.22, 0.3, 0.3), 0.55
        elif windshield and spec.windshield == "F":
            m.texture = self.texture(self.materials.get(self.tables["windshield"].get("F"), {}).get("texture"))
            m.color, m.opacity = (0.45, 0.55, 0.65), 0.4
        return m

    def _resolve(self, mid, spec, paint):
        name, t = self.mat_name(mid), self.tables
        if name.startswith("CAR_PAINT"):
            return paint
        if name.startswith("RIM_PAINT"):
            rt = getattr(self, "_rim_type", None)
            m = self.base_material(t["rim_paint"][rt if isinstance(rt, int) and 0 <= rt < len(t["rim_paint"]) else 1])
            m.specular, m.power = 0.7, 50
            if getattr(self, "_rim_rgb", None) is not None:
                m.color = tuple(self._rim_rgb)
            return m
        if name.startswith("mwc_interior_") or name.startswith("mwc_seats_"):
            by_name = {self.mat_name(x): i for i, x in enumerate(t["interior_materials"]) if x}
            idx = by_name.get(self.mat_name(t["interior_codes"].get(spec.interior)), 0)
            table = t["seat_materials"] if name.startswith("mwc_seats_") else t["interior_materials"]
            m = self.base_material(table[idx] or mid)
            m.specular = 0.05
            return m
        if name.startswith("CAR_WINDOWS"):
            return self._glass(spec, False)
        return self.base_material(mid)

    # ---------------------------------------------------------------- building
    def _node_objs(self, node, world, group, spec, paint, **tags):
        mesh = self.mesh(node["mesh"])
        m = M.mul(M.MIRROR_X, world)
        mats, out = node["materials"], []
        for i in range(len(mesh.subs)):
            if not mesh.subs[i][1]:
                continue
            mid = mats[i] if i < len(mats) else (mats[-1] if mats else None)
            if node["name"] == "windshield":
                mat = self._glass(spec, True)
            elif i == 1 and node["name"].startswith("car body") and spec.vinyl != "-":
                v = self.base_material(self.tables["vinyl"].get(spec.vinyl))
                v.texture, v.specular, v.power = None, 0.12, 8
                mat = v
            else:
                mat = self._resolve(mid, spec, paint)
            if mat.opacity > 0 and self.mat_name(mid) != "vin_plate_gen":
                out.append(Obj(mesh, i, m, mat, group, node=node["name"], path=node["path"], **tags))
                if tags.get("bolt") is not None:
                    out[-1].tags["unity"] = world        # Unity-space matrix: bolts slide in it
        return out

    def build(self, spec, slot_group=None):
        """Objs of the Corris to a VinSpec-like spec (parts: {slot: prefab}, paint_type, paint_code,
        trim, interior, vinyl, windshield, tire, hidden_nodes). Bolt nodes become objs too
        (tag bolt=index), hidden until marked."""
        s, paint, objs = self.scene, self._paint(spec), []
        wires = {m: k for k, m in self.parts_data.get("wires", {}).items()}
        for node in s["body"]:
            low = node["path"].lower()
            if any(k in low for k in SKIP_NAMES):
                continue
            if node["path"].startswith("CORRIS/Wiring/Parts/"):
                # wires: hidden until show_wiring() finds them connected in the save
                seg = node["path"].split("/")
                key = wires.get(seg[3])
                bolt = int(node["name"][4]) if node["name"].startswith("bolt") and node["name"][4:5].isdigit() else None
                made = self._node_objs(node, node["matrix"], "wiring", spec, paint, slot=None,
                                       part=key, wire=key, bolt=bolt)
                for o in made:
                    o.visible = False
                objs += made
                continue
            active = node["active"] or (node["name"] == "VinylTrim" and spec.vinyl != "-")
            if node["name"] == "VinylTrim" and spec.vinyl == "-":
                continue
            if active:
                grp = "interior" if "/Upholstery/" in node["path"] or "/Functions/" in node["path"] else "shell"
                objs += self._node_objs(node, node["matrix"], grp, spec, paint, slot=None, part="body")
        tire = s["prefabs"].get(getattr(spec, "tire", None))
        slots = {n: (v["matrix"], None) for n, v in s["slots"].items()}
        pending, self.missing = dict(spec.parts), []
        hidden = getattr(spec, "hidden_nodes", {}) or {}
        while pending:
            ready = [k for k in pending if k in slots]
            if not ready:
                self.missing = sorted(pending)
                break
            for slot in ready:
                prefab = pending.pop(slot)
                pf = s["prefabs"].get(prefab)
                if pf is None:
                    self.missing.append(f"{slot}:{prefab}")
                    continue
                base, inherited = slots[slot]
                self.slots[slot] = M.mul(M.MIRROR_X, base)
                group = slot_group(slot, inherited) if slot_group else "parts"
                for sub, m in pf.get("slots", {}).items():
                    slots.setdefault(sub, (M.mul(base, m), group))
                objs += self._prefab_objs(pf, base, group, spec, paint, slot, prefab,
                                          set(hidden.get(prefab, [])))
                if slot.startswith("VINP_Wheel") and tire and prefab.startswith("RIM"):
                    for node in tire["nodes"]:
                        if node["active"] and "shadow" not in node["name"]:
                            objs += self._node_objs(node, M.mul(base, node["matrix"]), group, spec,
                                                    paint, slot=slot, part=spec.tire)
        for name, (m, _g) in slots.items():       # every point known now, built or not
            self.slots.setdefault(name, M.mul(M.MIRROR_X, m))
        return objs

    def _prefab_objs(self, pf, base, group, spec, paint, slot, prefab, hide=()):
        out = []
        for node in pf["nodes"]:
            bolt = None
            if node["name"].startswith("bolt") and node["name"][4:5].isdigit():
                bolt = int(node["name"][4])     # bolts are inactive in the prefab (the game shows them)
            if (not node["active"] and bolt is None) or node["name"] in hide:
                continue
            if any(k in node["path"].lower() for k in SKIP_NAMES):
                continue
            made = self._node_objs(node, M.mul(base, node["matrix"]), group, spec, paint,
                                   slot=slot, part=prefab, bolt=bolt)
            for o in made:
                o.visible = bolt is None        # bolts only when marked
            out += made
        return out

    # ---------------------------------------------------------------- one part on its own
    def prefab_of(self, key):
        """The part prefab a save key or group stands for (VIN2041AID, VIN2041 -> VIN204;
        RIM14STEELa01 -> RIM14STEELa0), or None: the longest prefab name followed by digits."""
        if not hasattr(self, "_names"):
            self._names = sorted(self.scene["prefabs"], key=len, reverse=True)

        def match(k):
            low = k.lower()
            for p in self._names:
                pl = p.lower()
                if low == pl or (low.startswith(pl) and k[len(p):].isdigit()):
                    return p
            return None
        k = str(key)
        found = match(k)
        if found is None:                        # a single value of the part: VIN2041AID
            for suffix in PART_SUFFIXES:
                if k.lower().endswith(suffix) and len(k) > len(suffix):
                    found = match(k[:-len(suffix)])
                    break
        return found

    def part_name(self, prefab):
        pf = self.scene["prefabs"].get(prefab) or {}
        return (pf.get("data") or {}).get("Name") or prefab

    def part_objs(self, prefab, paint_rgb=None, paint_type=None, tire=None):
        """Objs of one part prefab on its own, at the origin, without bolts, as the save has it:
        paint_rgb (r, g, b 0..1): its colour (body parts: ...RGB, rims: ...PC);
        paint_type: ...PT, the paint material (body parts: PaintMaterials, 0 = rusty; rims:
        rusty / regular / polished / matte); tire (TT, TS) of a rim: tread material and size
        (TT 0: no tyre)."""
        pf = self.scene["prefabs"].get(prefab)
        if pf is None:
            return []
        spec = _PlainSpec()
        table = self.tables["paint_materials"]
        pt = paint_type if isinstance(paint_type, int) and 0 <= paint_type < len(table) else 0
        paint = self.base_material(table[pt])
        paint.specular, paint.power, paint.ambient, paint.diffuse = 0.55, 45, 0.12, 0.85
        paint.color = tuple(paint_rgb) if paint_rgb is not None else (0.8, 0.8, 0.8)
        self._rim_rgb, self._rim_type = paint_rgb, paint_type
        try:
            objs = self._prefab_objs(pf, M.IDENTITY, "part", spec, paint, None, prefab)
        finally:
            self._rim_rgb = self._rim_type = None
        objs = [o for o in objs if o.tags.get("bolt") is None]
        objs += self._tire_objs(prefab, tire)
        return objs

    def _tire_objs(self, rim, tire):
        """The tyre on a rim: model by size (TireDB list of the rim's inches), tread by type."""
        t = self.tables.get("tires")
        if not t or not tire or not rim.startswith("RIM") or not tire[0]:
            return []
        tt, ts = tire
        sizes = t["sizes"].get(rim[3:5]) or []
        model = self.scene["prefabs"].get(sizes[ts]) if 0 <= ts < len(sizes) and sizes[ts] else None
        if model is None:
            return []
        mats = t.get("materials") or []
        tread = self.base_material(mats[tt]) if 0 < tt < len(mats) and mats[tt] else None
        if tread is not None:
            tread.specular, tread.power = 0.05, 8
        out = []
        for node in model["nodes"]:
            if not node["active"] or "shadow" in node["name"].lower():
                continue
            made = self._node_objs(node, node["matrix"], "part", _PlainSpec(), Material(),
                                   slot=None, part=sizes[ts])
            if tread is not None:
                for o in made:
                    o.material = tread
            out += made
        return out

    # ---------------------------------------------------------------- diagnostics styles
    @staticmethod
    def of_slot(scene, slot):
        return [o for o in scene.objs if o.tags.get("slot") == slot]

    def mark_slot(self, scene, slot, color=RED, why=None):
        """The part in a slot in colour, shining through the car; its bolts stay as they are.
        why: the text a click on it shows (tags["why"])."""
        objs = [o for o in self.of_slot(scene, slot) if o.tags.get("bolt") is None]
        for o in objs:
            o.highlight = color
            if why:
                o.tags["why"] = why
        return objs

    def mark_bolts(self, scene, slot, indices, color=RED, marker=True):
        """Bolts (BLT indices) of the part in a slot: drawn in colour through the car, plus a marker."""
        out = []
        for o in self.of_slot(scene, slot):
            if o.tags.get("bolt") in indices:
                o.visible, o.highlight = True, color
                out.append(o)
                if marker:
                    scene.markers.append(Marker(o.center, color, 0.014, slot=slot, bolt=o.tags["bolt"]))
        return out

    def bolt_at(self, o, tightness):
        """Move a bolt obj to where the game puts it at this tightness (0..8): the bolt child
        slides along its BoltPM's z, z = -tightness / 400 (FSM Screw, "Calc pos" / "Set pos")."""
        rest = self.slides.get(o.tags.get("part"), {}).get(o.tags.get("path"))
        if rest is None or "unity" not in o.tags:
            return
        z0, axis = rest
        d = -tightness / 400.0 - z0
        w = o.tags["unity"]
        # world = slot @ node; the slide is in prefab-root space: slot @ T(axis * d) @ node
        # == world with its translation moved by slot[:3,:3] @ axis * d
        slot_m = M.mul(M.MIRROR_X, self._slot_unity(o.tags.get("slot")) if o.tags.get("slot") else M.IDENTITY)
        off = M.point(slot_m, tuple(a * d for a in axis))
        org = M.point(slot_m, (0.0, 0.0, 0.0))
        delta = tuple(off[i] - org[i] for i in range(3))
        m = M.mul(M.MIRROR_X, w)
        o.set_matrix(M.mul(M.translate(*delta), m))

    def _slot_unity(self, slot):
        base = self.slots.get(slot)
        return M.mul(M.MIRROR_X, base) if base is not None else M.IDENTITY

    def show_bolts(self, scene, states=None, on=True, info=None):
        """Every bolt of the built car visible (on=False hides the unmarked ones again), each
        where its tightness puts it, as in the game. states {slot: [tightness 0..8 per BLT
        index]}: 0 red, 1-7 yellow, 8 plain. info {slot: (part name, [tool per BLT index])}:
        for the click text (tags["why"]). Bolts are tagged small: a click near one finds it."""
        for o in scene.objs:
            b = o.tags.get("bolt")
            if b is None or o.tags.get("wire"):
                continue
            slot = o.tags.get("slot")
            st = (states or {}).get(slot)
            v = st[b] if st and b < len(st) else None
            o.highlight = RED if v == 0 else YELLOW if v is not None and v < 8 else None
            o.visible = on or o.highlight is not None
            o.tags["small"] = True
            self.bolt_at(o, v if v is not None else 8)   # unknown: where a fitted bolt sits
            name, tools = (info or {}).get(slot, (o.tags.get("part"), []))
            tool = tools[b] if b < len(tools) else "?"
            state = ("state not in the save" if v is None else "not tightened (0 of 8)" if v == 0
                     else f"not fully tight ({v} of 8)" if v < 8 else "tight (8 of 8)")
            o.tags["why"] = f"{name}: bolt {b + 1} ({tool})\n{state}"

    def show_wiring(self, scene, save, info=None):
        """Wires connected in the save (bool under the wire's key) shown, with their bolts
        placed and coloured by tightness like show_bolts. info {wire key: (name, [tools])}."""
        out = []
        for o in scene.objs:
            key = o.tags.get("wire")
            if not key:
                continue
            on = str((save.get(key) or {}).get("value") if isinstance(save.get(key), dict) else save.get(key)).lower() == "true"
            b = o.tags.get("bolt")
            name, tools = (info or {}).get(key, (key, []))
            if b is None:
                o.visible = on
                o.tags["why"] = f"{name}\n{'connected' if on else 'not connected'}"
                if on:
                    out.append(key)
                continue
            st = _ints(save.get(key + "BLT")) if key + "BLT" in save else []
            v = st[b] if b < len(st) else None
            o.visible = on
            o.highlight = (RED if v == 0 else YELLOW if v is not None and v < 8 else None) if on else None
            o.tags["small"] = True
            self.bolt_at(o, v if v is not None else 8)
            tool = tools[b] if b < len(tools) else "?"
            state = ("state not in the save" if v is None else "not tightened (0 of 8)" if v == 0
                     else f"not fully tight ({v} of 8)" if v < 8 else "tight (8 of 8)")
            o.tags["why"] = f"{name}: bolt {b + 1} ({tool})\n{state}"
        return sorted(set(out))

    def ghost_part(self, scene, slot, prefab, color=RED, spec=None):
        """A part that should be in a slot and is not: its outline, seen through everything."""
        pf = self.scene["prefabs"].get(prefab)
        base = self.slots.get(slot)
        if pf is None or base is None:
            return []
        base = M.mul(M.MIRROR_X, base)      # back to Unity space: _node_objs mirrors again
        objs = self._prefab_objs(pf, base, "ghost", spec or _PlainSpec(), Material(), slot, prefab)
        for o in objs:
            if o.tags.get("bolt") is None:
                o.visible, o.ghost, o.highlight = True, True, color
                scene.add(o)
        return objs

    def remove_slot(self, scene, slot):
        """Take a part out of the scene (to show it missing)."""
        scene.objs = [o for o in scene.objs if o.tags.get("slot") != slot]


class _PlainSpec:
    vinyl, windshield, interior, trim, paint_type, paint_code, tire = "-", "1", "", "", 0, "", None
    parts, hidden_nodes = {}, {}


# ---------------------------------------------------------------------------- the car of a save

def load_points(parts_data):
    """(prefab -> install point or None, assembly lists) from the game cache's parts.json."""
    return ({x["prefab"]: x["point"] for x in parts_data.get("spawners", []) if x["prefab"]},
            parts_data.get("assembly", {}))


def _num(v):
    v = v.get("value") if isinstance(v, dict) else v
    try:
        return float(str(v).strip().replace("float(", "").replace("int(", "").rstrip(")"))
    except (TypeError, ValueError):
        return None


def _ints(v):
    v = v.get("value") if isinstance(v, dict) else v
    out = []
    for x in v or []:
        digits = "".join(ch for ch in str(x) if ch.isdigit())
        out.append(int(digits) if digits else 0)
    return out


def parts_from_save(save, vin_parts, prefab_point, assembly, known_prefabs):
    """Which prefab sits in which install point, from carparts.txt (installed = AID > 0).
    save: {key: {"value": ...}} as MWE reads it; vin_parts: {slot: prefab} of the VIN (kept for
    what the save cannot place, e.g. parts that live in the scene like the engine block);
    prefab_point: {prefab: point or None}; assembly: {list name: [None, point1, point2, ...]}
    (index = AID) for parts with several points. Returns (parts, bases, states, missing):
    parts {slot: prefab}, bases {slot: save key base}, states {slot: [bolt tightness]},
    missing {slot: VIN prefab} - points the VIN fills and the save leaves empty."""
    names = sorted(set(known_prefabs) | set(prefab_point), key=len, reverse=True)
    lists = [L for L in assembly.values() if isinstance(L, list)]

    def prefab_of(base):
        for p in names:
            if base == p or (base.startswith(p) and base[len(p):].isdigit()):
                return p
        return None

    def multi_point(prefab, aid):
        for L in lists:                  # the list where the VIN puts this prefab
            if any(pt and vin_parts.get(pt) == prefab for pt in L):
                return L[aid] if aid < len(L) else None
        if prefab.startswith("RIM"):     # rims the VIN does not know
            L = assembly.get("Wheels") or []
            return L[aid] if aid < len(L) else None
        return None

    parts, bases, states = {}, {}, {}
    for key, entry in save.items():
        if not key.endswith("AID"):
            continue
        aid = _num(entry)
        if not aid or aid <= 0:
            continue
        base = key[:-3]
        prefab = prefab_of(base)
        if prefab is None:
            continue
        point = prefab_point.get(prefab) if prefab in prefab_point else None
        if point is None:
            point = multi_point(prefab, int(aid))
        if point is None:                # no shop spawner (e.g. VIN1230): the VIN's one point for it
            same = [pt for pt, p in vin_parts.items() if p == prefab]
            point = same[0] if len(same) == 1 else None
        if point is None:
            continue
        parts[point], bases[point] = prefab, base
        if base + "BLT" in save:
            states[point] = _ints(save[base + "BLT"])
    resolvable = set(prefab_point) | {vin_parts.get(pt) for L in lists for pt in L if pt}
    out, missing = dict(vin_parts), {}
    for slot, prefab in vin_parts.items():
        if slot not in parts and prefab in resolvable and prefab in known_prefabs:
            missing[slot] = prefab
            out.pop(slot)
    out.update({s: p for s, p in parts.items() if p in known_prefabs})
    return out, bases, states, missing
