r"""Offscreen renderer of part preview pictures (moderngl, no window).

Parts come from the Corris VIN Viewer's model cache (%LOCALAPPDATA%\MyWinterEditor\corris_vin);
the angle of each picture from presets.json (picked by hand with mwe_data/preview_tool).
The caller puts the Corris VIN Viewer's lib/ and package folder on sys.path first.
"""

import math
import types

import numpy as np
import moderngl
from corris_vin.scene import Cache, SceneBuilder, _SKIP_NAMES
from corris_vin import gl_view as G

OUT_RES = 512           # final preview size
SS = 2                  # supersampling: render at OUT_RES * SS
PAD = 0.06              # empty border around the part, part of the picture size

# the 6 sides: view direction (from the part towards the camera) and the camera's up
SIDES = {
    "front":  ((0, 0, 1),  (0, 1, 0)),
    "back":   ((0, 0, -1), (0, 1, 0)),
    "left":   ((-1, 0, 0), (0, 1, 0)),
    "right":  ((1, 0, 0),  (0, 1, 0)),
    "top":    ((0, 1, 0),  (0, 0, -1)),
    "bottom": ((0, -1, 0), (0, 0, 1)),
}
SIDE_ORDER = ["front", "back", "left", "right", "top", "bottom"]
DEFAULT = {"side": "front", "roll": 0, "tilt": 25, "turn": 30}

# lights fixed to the camera (right, up, towards camera), so every side is lit the same way
CAM_LIGHTS = (((0.6, 0.8, 0.9), 0.80), ((-0.8, 0.3, 0.6), 0.45), ((0.0, 0.2, 1.0), 0.35),
              ((0.2, -0.9, 0.3), 0.25), ((-0.3, 0.6, -0.8), 0.30))


def _rot(axis, deg):
    """Rotation matrix around a unit axis (Rodrigues)."""
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = math.radians(deg)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * (k @ k)


def camera_basis(preset):
    """(direction to camera, up, right) for a preset."""
    d, u = (np.array(v, float) for v in SIDES[preset["side"]])
    r = np.cross(u, d)
    # turn: around the up axis, tilt: lift the camera over the part (around right)
    rt = _rot(u, preset.get("turn", 0))
    d, r = rt @ d, rt @ r
    rl = _rot(r, -preset.get("tilt", 0))
    d, u = rl @ d, rl @ u
    # roll: turn the picture (around the view direction)
    rr = _rot(d, preset.get("roll", 0))
    u, r = rr @ u, rr @ r
    return d, u, r


class Renderer:
    """Offscreen moderngl renderer of one part prefab from the viewer cache."""

    def __init__(self):
        self.cache = Cache()
        self.sb = SceneBuilder(self.cache)
        t = self.cache.tables
        self.spec = types.SimpleNamespace(
            vinyl="-", trim="LX", paint_type=0, paint_code=next(iter(t["factory_colors"])),
            interior=next(iter(t["interior_codes"])), windshield=next(iter(t["windshield"])))
        self.paint = self.sb._paint(self.spec)
        self.ctx = moderngl.create_standalone_context(require=330)
        self.prog = self.ctx.program(vertex_shader=G._VS, fragment_shader=G._FS)
        self.prog["u_tex"].value = 0
        self._tex = {}
        self._fbo = {}
        self._items = {}

    # ---- data
    def parts(self):
        """[(prefab name, readable name)] of every part with something to draw."""
        out = []
        for name, pf in sorted(self.cache.scene["prefabs"].items()):
            if self.items(name):
                out.append((name, (pf.get("data") or {}).get("Name", "")))
        return out

    def items(self, name):
        if name not in self._items:
            pf = self.cache.scene["prefabs"][name]
            out = []
            for node in pf["nodes"]:
                if not node["active"] or node["name"].startswith("bolt") \
                        or any(k.lower() in node["path"].lower() for k in _SKIP_NAMES):
                    continue
                out += self.sb._items_from_node(node, np.array(node["matrix"]), "parts",
                                                self.spec, self.paint)
            self._items[name] = out
        return self._items[name]

    def _texture(self, path, tint):
        k = (path, tint)
        if k not in self._tex:
            data, w, h, cut = G._texture_rgba(path, tint)
            tx = self.ctx.texture((w, h), 4, data)
            tx.build_mipmaps()
            tx.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            self._tex[k] = (tx, cut)
        return self._tex[k]

    def _target(self, n):
        if n not in self._fbo:
            self._fbo[n] = self.ctx.framebuffer(
                color_attachments=[self.ctx.texture((n, n), 4)],
                depth_attachment=self.ctx.depth_renderbuffer((n, n)))
        return self._fbo[n]

    # ---- render
    def render(self, name, preset, res=OUT_RES):
        """RGBA uint8 array (res x res), part cropped to its outline and centred."""
        items = self.items(name)
        n = res * SS
        pts = np.vstack([it.points[np.unique(it.faces)] for it in items])
        lo, hi = pts.min(0), pts.max(0)
        c = (lo + hi) / 2
        rad = max(np.linalg.norm(hi - lo) / 2, 1e-3)
        d, u, r = camera_basis(preset)
        fov = 20.0
        dist = rad / math.sin(math.radians(fov / 2)) * 1.05
        eye = c + d * dist
        vp = G._perspective(fov, 1.0, dist * 0.05, dist + rad * 4) @ G._look_at(eye, c, u)
        p = self.prog
        p["u_vp"].write(vp.T.astype("f4").tobytes())
        p["u_eye"].value = tuple(eye)
        dirs, ints = [], []
        for (lx, ly, lz), inten in CAM_LIGHTS:
            ldir = -(lx * r + ly * u + lz * d)          # light travels from there to the part
            dirs.append(tuple(ldir / np.linalg.norm(ldir)))
            ints.append(inten)
        p["u_light_dir"].value = dirs
        p["u_light_int"].value = ints

        fbo = self._target(n)
        fbo.use()
        ctx = self.ctx
        ctx.viewport = (0, 0, n, n)
        ctx.clear(0, 0, 0, 0, depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        trash = []
        for it in sorted(items, key=lambda i: i.material.opacity < 0.999):
            m = it.material
            uv = it.uv if (m.texture and it.uv is not None) else None
            k = len(it.points)
            data = np.hstack([it.points.astype("f4"),
                              (it.normals if it.normals is not None else np.zeros((k, 3))).astype("f4"),
                              (uv if uv is not None else np.zeros((k, 2))).astype("f4")])
            vbo = ctx.buffer(np.ascontiguousarray(data).tobytes())
            ibo = ctx.buffer(np.ascontiguousarray(it.faces.astype("i4")).tobytes())
            vao = ctx.vertex_array(p, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")], index_buffer=ibo)
            col, textured, cut = np.array(m.color, float), False, False
            if uv is not None:
                tx, cut = self._texture(m.texture, tuple(m.tint) if m.tint is not None else None)
                tx.use(0)
                col, textured = np.ones(3), True
            elif m.tint is not None:
                col = col * np.array(m.tint)
            p["u_color"].value = tuple(col.clip(0, 1))
            p["u_opacity"].value = float(m.opacity)
            p["u_ambient"].value = 0.22
            p["u_diffuse"].value = 0.85
            p["u_specular"].value = float(m.specular)
            p["u_power"].value = float(max(m.specular_power, 1))
            p["u_textured"].value = textured
            p["u_has_normals"].value = it.normals is not None
            p["u_cutout"].value = cut
            if m.opacity < 0.999:
                ctx.enable(moderngl.BLEND)
                ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
            vao.render()
            ctx.disable(moderngl.BLEND)
            trash += [vao, vbo, ibo]
        img = np.frombuffer(fbo.read(components=4), np.uint8).reshape(n, n, 4)[::-1]
        for o in trash:
            o.release()
        return _fit(img, res)


def _fit(img, res):
    """Crop to the part's outline, pad to a square with a small border, scale to res."""
    from PIL import Image
    a = img[..., 3] > 8
    if not a.any():
        return np.zeros((res, res, 4), np.uint8)
    ys, xs = np.where(a)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = img[y0:y1, x0:x1]
    side = int(max(crop.shape[:2]) * (1 + 2 * PAD))
    sq = np.zeros((side, side, 4), np.uint8)
    oy, ox = (side - crop.shape[0]) // 2, (side - crop.shape[1]) // 2
    sq[oy:oy + crop.shape[0], ox:ox + crop.shape[1]] = crop
    return np.asarray(Image.fromarray(sq, "RGBA").resize((res, res), Image.LANCZOS))
