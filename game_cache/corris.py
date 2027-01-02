"""Cache product "corris": the Corris body, its install points, part prefabs, materials and the
VIN option tables, from the user's own game files (nothing of the game is shipped with MWE).

Port of the Corris VIN Viewer's extractor (corris_vin/extract.py) to MWE's own Unity reader:
scene.json keeps that layout (same ids, same keys), meshes and textures use the cache formats of
formats.py instead of .npz/.png.

  <dir>/scene.json   body nodes, slots (VINP_*), nodes, prefabs, materials, meshes, textures, tables
  <dir>/meshes/<file>_<path id>.mwm
  <dir>/textures/<file>_<path id>.mwt
"""
import json
import os
import re
import time

from unity_reader import fsm, mesh as umesh, texture as utex
from . import formats
from .game import MATERIAL, MESH, MESHFILTER, MESHRENDERER, SHADER, TEXTURE2D, as_list, mul, trs

VERSION = 5            # 2: DXT mip levels + cutout flag; 3: every shop part prefab; 4: detail; 5: detail mask
                       # textures (rusty rims), tyre table (TireDB)
MAX_TEXTURE = 1024

# Prefabs (sharedassets) that can be installed on the Corris and matter visually.
PREFAB_PATTERN = re.compile(
    r"^(VIN\d{3}[A-Z]?|RIM\d\d\w+|HUBCAPa0|FLARE(FL|FR|RL|RR)a0|WGRILLE0|WHEELCOVER0|"
    r"TireSize_.*|FSPOILER\w+|RSPOILER\w+|SKIRT\w+|STEERRACEa0|RACESEAT\w+|EXHAUST\w+|"
    r"MUDFLAPa0|LIGHTBAR0|ANTENNA0|TOWBARa0|SKIDPLATE0|FANBELT0|CARBATTERY0|SPRKPLUG0|"
    r"OILFILTR0|SPRING[abc]0|RACESHOCK[FR]0|CARB[24]BRLa0|GEARBOX5SPD)$"
)
# Scene subtrees of CORRIS that are never shown.
SKIP_SEGMENTS = {
    "Simulation", "Colliders", "WiringArray", "FireElectric", "DeadBody", "Triggers",
    "Sounds", "CarShadowProjector", "Activator", "glass_heatingsprites",
}
DATA_KEYS = ("Name", "Code", "Model", "Type", "Facelift", "ArrayReference",
             "TireType", "RimRadius", "Radius", "Offset")


def _pname(p):
    return p["name"] if isinstance(p, dict) else str(p)


class Exporter:
    def __init__(self, game, out_dir, log=print):
        self.g, self.out, self.log = game, str(out_dir), log
        os.makedirs(os.path.join(self.out, "meshes"), exist_ok=True)
        os.makedirs(os.path.join(self.out, "textures"), exist_ok=True)
        self.meshes, self.materials, self.textures = {}, {}, {}
        self._renderers, self._filters = {}, {}

    @staticmethod
    def _id(key, info):
        return f"{key.replace('.assets', '')}:{info.path_id}"

    def mesh(self, key, pptr):
        key, info = self.g.resolve(key, pptr)
        if info is None or info.class_id != MESH:
            return None
        mid = self._id(key, info)
        if mid in self.meshes:
            return mid
        geo = umesh.decode(self.g.read(info))
        if self.g.cc is not None:
            self.g.cc.compare_mesh(info, geo)
        if not geo.vertex_count:
            return None
        formats.write_mesh(os.path.join(self.out, "meshes", mid.replace(":", "_") + ".mwm"), geo)
        self.meshes[mid] = {"name": geo.name, "submeshes": len(geo.submeshes), "verts": geo.vertex_count}
        return mid

    def texture(self, key, pptr):
        key, info = self.g.resolve(key, pptr)
        if info is None or info.class_id != TEXTURE2D:
            return None
        tid = self._id(key, info)
        if tid in self.textures:
            return tid
        t = self.g.read(info)
        try:
            img = utex.level_at_most(t, MAX_TEXTURE)
        except utex.TextureError as e:
            self.log(f"    texture {tid} skipped: {e}")
            return None
        if self.g.cc is not None and not img.compressed and img.width * img.height <= 512 * 512 \
                and (img.width, img.height) == (t["m_Width"], t["m_Height"]):
            self.g.cc.compare_texture(info, img.data, img.width, img.height)
        path = os.path.join(self.out, "textures", tid.replace(":", "_") + ".mwt")
        if img.compressed:                     # as the game has it: all its mip levels, no decoding
            (w, h), levels = utex.dxt_levels(t, MAX_TEXTURE)
            formats.write_texture(path, t["m_Name"], w, h, utex.NAMES[img.format], levels,
                                  utex.dxt_has_alpha(levels[0], img.format))
        else:
            cutout = len(img.data[3::4].translate(None, bytes(range(250, 256)))) > 0
            formats.write_texture(path, t["m_Name"], img.width, img.height, "RGBA8", img.data, cutout)
        self.textures[tid] = t["m_Name"]
        return tid

    def material(self, key, pptr):
        key, info = self.g.resolve(key, pptr)
        if info is None or info.class_id != MATERIAL:
            return None
        mid = self._id(key, info)
        if mid in self.materials:
            return mid
        m = self.g.read(info)
        props = m["m_SavedProperties"]
        colors = {_pname(n): [c["r"], c["g"], c["b"], c["a"]] for n, c in props["m_Colors"]}
        floats = {_pname(n): float(v) for n, v in props["m_Floats"]}
        tex, tex_scale, tex_offset = None, [1.0, 1.0], [0.0, 0.0]
        detail, detail_scale, detail_mask = None, [1.0, 1.0], None
        keywords = str(m.get("m_ShaderKeywords") or "").split()
        for n, env in props["m_TexEnvs"]:
            if _pname(n) == "_MainTex":
                tex = self.texture(key, env["m_Texture"])
                tex_scale = [env["m_Scale"]["x"], env["m_Scale"]["y"]]
                tex_offset = [env["m_Offset"]["x"], env["m_Offset"]["y"]]
            elif _pname(n) == "_DetailAlbedoMap" and "_DETAIL_MULX2" in keywords and env["m_Texture"][1]:
                # Standard shader detail albedo, times 2 over the main texture (e.g. rust on rims)
                detail = self.texture(key, env["m_Texture"])
                detail_scale = [env["m_Scale"]["x"], env["m_Scale"]["y"]]
            elif _pname(n) == "_DetailMask" and "_DETAIL_MULX2" in keywords and env["m_Texture"][1]:
                # where the detail shows (its alpha, on the main UVs): rust patches on body panels
                detail_mask = self.texture(key, env["m_Texture"])
        shader = ""
        sk, so = self.g.resolve(key, m["m_Shader"])
        if so is not None and so.class_id == SHADER:
            try:
                shader = self.g.read(so).get("m_Name", "")
            except Exception:
                pass
        self.materials[mid] = {"name": m["m_Name"], "shader": shader, "colors": colors, "floats": floats,
                               "texture": tex, "tex_scale": tex_scale, "tex_offset": tex_offset,
                               "detail": detail, "detail_scale": detail_scale, "detail_mask": detail_mask}
        return mid

    def material_by_name(self, name):
        for mid, m in self.materials.items():
            if m["name"] == name:
                return mid
        return None

    def renderer_nodes(self, key, root_gid, relative, skip_segments=()):
        """Renderer nodes of a hierarchy and {name: world matrix} of all its nodes."""
        g = self.g
        transforms = g.transforms(key)
        filters = self._filters.setdefault(key, g.components(key, MESHFILTER))
        renderers = self._renderers.setdefault(key, g.components(key, MESHRENDERER))
        nodes, named = [], {}

        def walk(t, parent_m, path, active):
            gid = t["m_GameObject"][1]
            go = g.game_object(key, t["m_GameObject"])
            world = ((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)) \
                if parent_m is None else mul(parent_m, trs(t))
            name = go["m_Name"]
            p = f"{path}/{name}" if path else name
            act = active and bool(go["m_IsActive"])
            if any(seg in skip_segments for seg in p.split("/")):
                return
            named.setdefault(name, as_list(world))
            mf, mr = filters.get(gid), renderers.get(gid)
            if mf is not None and mr is not None:
                mesh_id = self.mesh(key, mf["m_Mesh"])
                if mesh_id:
                    mats = [self.material(key, mp) for mp in mr["m_Materials"]]
                    nodes.append({"name": name, "path": p, "mesh": mesh_id, "materials": mats,
                                  "matrix": as_list(world), "active": act and bool(mr["m_Enabled"])})
            for c in t["m_Children"]:
                walk(g.transform(key, c), world, p, act)

        walk(transforms[root_gid], None, "", True)
        return nodes, named


def _world_matrices(game, key, root_gid):
    out = {}

    def walk(t, parent, path):
        go = game.game_object(key, t["m_GameObject"])
        world = ((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0)) \
            if parent is None else mul(parent, trs(t))
        p = f"{path}/{go['m_Name']}" if path else go["m_Name"]
        out.setdefault(go["m_Name"], (p, as_list(world)))
        for c in t["m_Children"]:
            walk(game.transform(key, c), world, p)

    walk(game.transforms(key)[root_gid], None, "")
    return out


def _collections_by_object(game, key, behaviours, names):
    transforms = game.transforms(key)
    out = {}
    for gid, raws in behaviours.items():
        t = transforms.get(gid)
        if t is None:
            continue
        nm = game.game_object(key, t["m_GameObject"])["m_Name"]
        if nm not in names:
            continue
        found = {}
        for raw in raws:
            d = fsm.read_collection(raw)
            if d is not None and d.get("referenceName"):
                found[d["referenceName"]] = d
        if found and len(found) >= len(out.get(nm, {})):
            if nm != "Windshield" or "F" in (found.get("Codes") or {}).get("preFillKeyList", []):
                out[nm] = found
    return out


def build(game, out_dir, log=print, progress=None):
    """Write the product into out_dir. Returns a short summary dict."""
    t0 = time.time()
    step = progress or (lambda f, text="": None)
    ex = Exporter(game, out_dir, log)
    step(0.02, "Reading Corris from level2")
    roots = game.roots("level2")
    corris = roots.get("CORRIS")
    if corris is None:
        raise RuntimeError("CORRIS not found in level2")
    body_nodes, _ = ex.renderer_nodes("level2", corris, relative=False, skip_segments=SKIP_SEGMENTS)
    beh2 = game.behaviours("level2")
    corris_world = _world_matrices(game, "level2", corris)
    slots = {n: {"path": p, "matrix": m} for n, (p, m) in corris_world.items() if n.startswith("VINP_")}
    extra_nodes = {n: {"path": p, "matrix": m} for n, (p, m) in corris_world.items()
                   if n in ("WHEELc_FL", "WHEELc_FR", "WHEELc_RL", "WHEELc_RR", "tire")}
    log(f"  body renderers: {len(body_nodes)}, slots: {len(slots)}")

    def read_part(key, gid, beh):
        nodes, named = ex.renderer_nodes(key, gid, relative=True)
        sub = {n: m for n, m in named.items() if n.startswith("VINP_")}
        data, fsms = {}, []
        for raw in beh.get(gid, []):
            f = game.fsm(raw)
            if f is None:
                continue
            fsms.append(f["name"])
            if f["name"] == "Data":
                for k, v in fsm.fsm_variables(f).items():
                    if k in DATA_KEYS and not isinstance(v, (tuple, list)):
                        data[k] = v
        return {"nodes": nodes, "slots": sub, "data": data, "fsms": fsms}

    step(0.35, "Reading part prefabs")
    sa = "sharedassets3.assets"
    beh3 = game.behaviours(sa)
    prefabs = {}
    for gid, t in game.transforms(sa).items():
        if t["m_Father"][1]:
            continue
        name = game.game_object(sa, t["m_GameObject"])["m_Name"]
        if PREFAB_PATTERN.match(name):
            prefabs[name] = read_part(sa, gid, beh3)
    # every other part the shops sell (a root with the part "Data" FSM: fibreglass hood,
    # alternator, fuel pump, gauges, ...), for the part preview
    for i in range(5):
        key = f"sharedassets{i}.assets"
        if key not in game.files:
            continue
        beh = game.behaviours(key)
        for gid, t in game.transforms(key).items():
            if t["m_Father"][1]:
                continue
            go = t["m_GameObject"][1]
            if not any(fsm.fsm_name(raw) == "Data" for raw in beh.get(go, [])):
                continue
            name = game.game_object(key, t["m_GameObject"])["m_Name"]
            if name not in prefabs:
                prefabs[name] = read_part(key, gid, beh)
    step(0.75, "Reading engine templates")
    carparts = roots.get("CARPARTS")
    tr2 = game.transforms("level2")
    for group in tr2[carparts]["m_Children"]:
        gt = game.transform("level2", group)
        if game.game_object("level2", gt["m_GameObject"])["m_Name"] not in ("StartParts", "Hidden"):
            continue
        for c in gt["m_Children"]:
            ct = game.transform("level2", c)
            name = game.game_object("level2", ct["m_GameObject"])["m_Name"]
            if name not in prefabs and (PREFAB_PATTERN.match(name) or name.startswith("VIN")):
                prefabs[name] = read_part("level2", ct["m_GameObject"][1], beh2)
    log(f"  parts: {len(prefabs)}")

    step(0.9, "Reading VIN tables")
    want = {"OptionsL", "OptionsLX", "OptionsSLX", "OptionsGT", "FactoryColors",
            "PaintMaterials", "InteriorMaterials", "Windshield"}
    coll = _collections_by_object(game, "level2", beh2, want)
    trims = {trim: {ref: list(d["preFillStringList"]) for ref, d in coll.get(f"Options{trim}", {}).items()}
             for trim in ("L", "LX", "SLX", "GT")}

    def keyed(obj, ref, list_name):
        d = coll.get(obj, {}).get(ref)
        return dict(zip(d["preFillKeyList"], d[list_name])) if d else {}

    def mats(key, pptrs):
        return [ex.material(key, tuple(p)) if p[1] else None for p in pptrs]

    paint = coll["PaintMaterials"]
    interior = coll["InteriorMaterials"]
    ws = coll["Windshield"]["Codes"]
    tables = {
        "windshield": dict(zip(ws["preFillKeyList"], mats("level2", ws["preFillMaterialList"]))),
        "trims": trims,
        "trim_weights": {"L": 0.5, "LX": 0.35, "SLX": 0.2, "GT": 0.05},
        "factory_colors": {k: list(v) for k, v in keyed("FactoryColors", "Codes", "preFillColorList").items()},
        "paint_materials": mats("level2", paint["PaintMaterials"]["preFillMaterialList"]),
        "vinyl": dict(zip(paint["CodesVinyl"]["preFillKeyList"],
                          mats("level2", paint["CodesVinyl"]["preFillMaterialList"]))),
        "rim_paint": mats("level2", paint["Rims"]["preFillMaterialList"]),
        "interior_codes": dict(zip(interior["Codes"]["preFillKeyList"],
                                   mats("level2", interior["Codes"]["preFillMaterialList"]))),
        "interior_ids": keyed("InteriorMaterials", "ID", "preFillIntList"),
        "seat_materials": mats("level2", interior["Seats"]["preFillMaterialList"]),
        "interior_materials": mats("level2", interior["Interior"]["preFillMaterialList"]),
    }
    # tyres (TireDB): a rim's TS picks the model from the list of its size ("13", "14", "15"),
    # its TT the tread material (0: no tyre, the bare rim) - FSM "Use" on every rim
    tdb = _collections_by_object(game, "level2", beh2, {"TireDB"}).get("TireDB", {})
    if tdb:
        def go_name(p):
            k, o = game.resolve("level2", tuple(p))
            return game.read(o)["m_Name"] if o is not None else None
        tables["tires"] = {
            "sizes": {inch: [go_name(p) for p in tdb[inch]["preFillGameObjectList"]]
                      for inch in ("13", "14", "15") if inch in tdb},
            "materials": mats("level2", tdb["Materials"]["preFillMaterialList"]) if "Materials" in tdb else [],
        }
    game_version = ""
    changelog = os.path.join(os.path.dirname(game.dir), "changelog.txt")
    if os.path.exists(changelog):
        with open(changelog, encoding="utf-8", errors="replace") as f:
            first = f.read().strip().splitlines()
        game_version = first[0].strip() if first else ""
    scene = {
        "cache_version": VERSION, "game_dir": game.dir, "game_version": game_version,
        "extracted": time.strftime("%Y-%m-%d %H:%M"),
        "body": body_nodes, "slots": slots, "nodes": extra_nodes, "prefabs": prefabs,
        "materials": ex.materials, "meshes": ex.meshes, "textures": ex.textures, "tables": tables,
    }
    tmp = os.path.join(str(out_dir), "scene.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(scene, f)
    os.replace(tmp, os.path.join(str(out_dir), "scene.json"))
    step(1.0, "Done")
    summary = {"meshes": len(ex.meshes), "materials": len(ex.materials), "textures": len(ex.textures),
               "prefabs": len(prefabs), "body": len(body_nodes), "seconds": round(time.time() - t0, 1)}
    log(f"  corris: {summary}")
    return summary
