"""mwe3d core: scene objects and the OpenGL 3.3 renderer (PyQt5's QOpenGL* classes + gl.py).

Nothing here knows about the Corris: a Scene is meshes (raw float32/uint32 bytes), placed by a
4x4 matrix, with a material. Display styles every plugin gets the same way:
- normal: lit, textured, glass sorted back to front;
- scene.fade < 1: objects of scene.fade_groups (all when None) turn see-through;
- obj.highlight = (r, g, b): the object in that colour, and its hidden parts shine through
  everything in front of it (x-ray);
- obj.ghost = True: only the see-through x-ray outline (a part that should be there and is not);
- markers: small spheres drawn over everything (bolts, points of interest).

Speed, in plain (not compiled) Python:
- draw lists ("batches") are built only when the scene changes, not every frame;
- objects with the same mesh, submesh, material and style are one instanced draw call
  (matrix, colour and pick id per instance), so 300 bolts of 4 meshes cost a few calls;
- uniforms are set only when they change.
Renderer.stats has the numbers of the last frame (View shows them with F3).
"""
import math
import time
from array import array

from PyQt5 import QtGui

from . import gl
from . import mathx as M

# directional lights (from position towards (0, 0.3, 0)), the look of the VIN Viewer
_LIGHTS = (((4, 6, 5), 0.75), ((-5, 4, -4), 0.45), ((0, 8, 0), 0.35), ((-3, 1, 6), 0.3), ((1, -6, 1), 0.3))


def _light_consts():
    dirs = []
    for pos, _ in _LIGHTS:
        d = M.norm(M.sub((0.0, 0.3, 0.0), pos))
        dirs.append(f"vec3({d[0]:.5f}, {d[1]:.5f}, {d[2]:.5f})")
    return (f"const vec3 L_DIR[5] = vec3[5]({', '.join(dirs)});\n"
            f"const float L_INT[5] = float[5]({', '.join(f'{i:.3f}' for _, i in _LIGHTS)});\n")


ATTRS = {"in_pos": 0, "in_norm": 1, "in_uv": 2, "i_m0": 3, "i_m1": 4, "i_m2": 5, "i_m3": 6,
         "i_tint": 7, "i_id": 8}
INSTANCE_FLOATS = 24            # matrix (4 columns) + tint rgba + pick id rgba
INSTANCE_BYTES = INSTANCE_FLOATS * 4

_VS = """#version 330
uniform mat4 u_vp;
uniform vec3 u_eye;
uniform float u_screen;      // > 0: keep the size in pixels (markers): scale by distance
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;
in vec4 i_m0;
in vec4 i_m1;
in vec4 i_m2;
in vec4 i_m3;
in vec4 i_tint;
in vec4 i_id;
out vec3 v_pos;
out vec3 v_norm;
out vec2 v_uv;
flat out vec4 v_tint;
flat out vec4 v_id;
void main() {
    mat4 m = mat4(i_m0, i_m1, i_m2, i_m3);
    float k = u_screen > 0.0 ? u_screen * distance(u_eye, i_m3.xyz) : 1.0;
    vec4 w = m * vec4(in_pos * k, 1.0);
    v_pos = w.xyz;
    v_norm = mat3(transpose(inverse(m))) * in_norm;
    v_uv = in_uv;
    v_tint = i_tint;
    v_id = i_id;
    gl_Position = u_vp * w;
}
"""

_FS = """#version 330
uniform vec3 u_eye;
uniform vec3 u_color;
uniform float u_opacity;
uniform float u_ambient;
uniform float u_diffuse;
uniform float u_specular;
uniform float u_power;
uniform int u_textured;
uniform int u_has_normals;
uniform int u_cutout;
uniform int u_mode;          // 0 lit, 1 x-ray (instance colour, rim), 2 pick id, 3 ghost outline
uniform sampler2D u_tex;
uniform sampler2D u_detail;   // Standard shader detail albedo (x2), e.g. rust on rims
uniform int u_has_detail;
uniform vec2 u_detail_scale;
uniform sampler2D u_detail_mask;  // where the detail shows (alpha), e.g. rust patches on body panels
uniform int u_has_detail_mask;
in vec3 v_pos;
in vec3 v_norm;
in vec2 v_uv;
flat in vec4 v_tint;
flat in vec4 v_id;
out vec4 f_color;
""" + _light_consts() + """
void main() {
    if (u_mode == 2) { f_color = vec4(v_id.rgb, 1.0); return; }
    vec3 n = u_has_normals != 0 ? normalize(v_norm) : normalize(cross(dFdx(v_pos), dFdy(v_pos)));
    vec3 to_eye = normalize(u_eye - v_pos);
    if (dot(n, to_eye) < 0.0) n = -n;            // two-sided lighting
    if (u_mode == 3) {       // ghost: mostly the silhouette, faces nearly clear
        float rim = 1.0 - abs(dot(n, to_eye));
        f_color = vec4(v_tint.rgb, u_opacity * (0.06 + 0.94 * rim * rim * rim));
        return;
    }
    if (u_mode == 1) {
        float rim = 1.0 - abs(dot(n, to_eye));
        f_color = vec4(mix(v_tint.rgb, vec3(1.0), 0.35 * rim * rim), u_opacity * (0.6 + 0.4 * rim));
        return;
    }
    vec3 col = mix(u_color, v_tint.rgb, v_tint.a);
    vec4 base = vec4(col, u_opacity);
    if (u_textured != 0) {
        vec4 t = texture(u_tex, v_uv);
        base = vec4(t.rgb * col, t.a * u_opacity);
        if (u_cutout != 0 && t.a < 0.5) discard;
        if (u_has_detail != 0) {
            float m = u_has_detail_mask != 0 ? texture(u_detail_mask, v_uv).a : 1.0;
            base.rgb *= mix(vec3(1.0), texture(u_detail, v_uv * u_detail_scale).rgb * 2.0, m);
        }
    }
    float diff = 0.0, spec = 0.0;
    for (int i = 0; i < 5; i++) {
        vec3 l = -L_DIR[i];
        float nl = max(dot(n, l), 0.0);
        diff += L_INT[i] * nl;
        if (nl > 0.0) spec += L_INT[i] * pow(max(dot(reflect(-l, n), to_eye), 0.0), u_power);
    }
    vec3 rgb = base.rgb * (u_ambient + u_diffuse * diff) + vec3(u_specular * spec);
    f_color = vec4(min(rgb, vec3(1.0)), base.a);
}
"""

_BG_VS = """#version 330
out float v_t;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    v_t = p.y * 0.5;
    gl_Position = vec4(p * 2.0 - 1.0, 0.999, 1.0);
}
"""

_BG_FS = """#version 330
uniform vec3 u_bottom;
uniform vec3 u_top;
in float v_t;
out vec4 f_color;
void main() { f_color = vec4(mix(u_bottom, u_top, clamp(v_t, 0.0, 1.0)), 1.0); }
"""

THEMES = {
    "dark": {"sky_top": (0.13, 0.15, 0.18), "sky_bottom": (0.05, 0.06, 0.07), "floor": (0.16, 0.17, 0.19)},
    "light": {"sky_top": (0.93, 0.94, 0.96), "sky_bottom": (0.78, 0.80, 0.83), "floor": (0.70, 0.71, 0.73)},
}
DEFAULT_GHOST = (1.0, 0.15, 0.1)


# ---------------------------------------------------------------------------- scene data

class MeshData:
    """CPU side of a mesh: raw bytes, uploaded to the GPU on first draw (by any renderer)."""

    def __init__(self, key, v, n=None, uv=None, subs=()):
        """v, n: float32 bytes (xyz), uv: float32 bytes (uv) or None; subs: uint32 index bytes
        per submesh (triangles). Submeshes share the vertices and one index buffer."""
        self.key, self.v, self.n, self.uv = key, v, n, uv
        self.index = b"".join(subs)
        self.subs, off = [], 0
        for s in subs:
            self.subs.append((off, len(s) // 4))
            off += len(s)
        self.vertices = len(v) // 12
        a = array("f")
        a.frombytes(v)
        if len(a):
            xs, ys, zs = a[0::3], a[1::3], a[2::3]
            self.lo, self.hi = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
        else:
            self.lo = self.hi = (0.0, 0.0, 0.0)


def _load_mwt(path):
    """A game cache texture (.mwt) onto the GPU: DXT levels as they are (no decoding), RGBA8 with
    mips made by the GPU. Returns (QOpenGLTexture, cutout, bytes on the GPU)."""
    from game_cache import formats
    h, blob = formats.read_texture(path)
    w, ht, fmt, levels = h["width"], h["height"], h["format"], h["levels"]
    T = QtGui.QOpenGLTexture
    if fmt == "RGBA8":
        img = QtGui.QImage(bytes(blob[:levels[0]]), w, ht, w * 4, QtGui.QImage.Format_RGBA8888).copy()
        tex = T(img, T.GenerateMipMaps)
        size = w * ht * 4 * 4 // 3
    else:
        tex = T(T.Target2D)
        tex.setFormat(T.RGB_DXT1 if fmt == "DXT1" else T.RGBA_DXT5)
        tex.setSize(w, ht)
        tex.setMipLevels(len(levels))
        tex.allocateStorage()
        off = 0
        for i, n in enumerate(levels):
            tex.setCompressedData(i, n, bytes(blob[off:off + n]))
            off += n
        tex.setMipBaseLevel(0)
        tex.setMipMaxLevel(len(levels) - 1)
        size = off
    tex.setMinMagFilters(T.LinearMipMapLinear if (fmt == "RGBA8" or len(levels) > 1) else T.Linear, T.Linear)
    tex.setMaximumAnisotropy(8.0)
    tex.setWrapMode(T.Repeat)
    return tex, bool(h.get("cutout")), size


class Material:
    def __init__(self, color=(0.8, 0.8, 0.8), texture=None, opacity=1.0, specular=0.2, power=20.0,
                 ambient=0.0, diffuse=1.0, glass=False, detail=None, detail_scale=(1.0, 1.0), detail_mask=None):
        self.color, self.texture, self.opacity = tuple(color), texture, float(opacity)
        self.detail, self.detail_scale, self.detail_mask = detail, tuple(detail_scale), detail_mask
        self.specular, self.power = float(specular), float(max(power, 1.0))
        self.ambient, self.diffuse, self.glass = float(ambient), float(diffuse), glass

    def key(self):
        """Materials with the same key draw the same: one batch for all their objects."""
        return (tuple(self.color), self.texture, self.opacity, self.specular, self.power,
                self.ambient, self.diffuse, self.glass, self.detail, self.detail_scale, self.detail_mask)


class _Watched:
    """Setting a display attribute bumps a counter, so renderers rebuild their draw lists."""
    generation = 0
    _WATCH = frozenset(("visible", "highlight", "ghost", "matrix", "material", "group", "pos",
                        "color", "size"))

    def __setattr__(self, name, value):
        object.__setattr__(self, name, value)
        if name in self._WATCH:
            _Watched.generation += 1


class Obj(_Watched):
    """One submesh placed in the world. tags: anything the layer above wants (slot, part, ...)."""
    _next = 1

    def __init__(self, mesh, sub, matrix, material, group="", **tags):
        self.mesh, self.sub, self.matrix, self.material = mesh, sub, matrix, material
        self.group, self.tags = group, tags
        self.visible, self.highlight, self.ghost = True, None, False
        self.id = Obj._next
        Obj._next += 1
        self._bounds()

    def set_matrix(self, matrix):
        self.matrix = matrix
        self._bounds()

    def _bounds(self):
        matrix, mesh = self.matrix, self.mesh
        corners = [M.point(matrix, c) for c in M.bbox_corners(mesh.lo, mesh.hi)]
        self.lo = tuple(min(c[i] for c in corners) for i in range(3))
        self.hi = tuple(max(c[i] for c in corners) for i in range(3))
        self.center = tuple((self.lo[i] + self.hi[i]) / 2 for i in range(3))


class Marker(_Watched):
    """A sphere over everything. px: radius in screen pixels (same size at any zoom);
    without px, size is the radius in metres."""

    def __init__(self, pos, color=(1.0, 0.2, 0.15), size=0.012, px=None, low=False, **tags):
        """low: an "all is well" dot; a click on it loses to marked parts and other markers."""
        self.pos, self.color, self.size, self.px, self.tags = tuple(pos), tuple(color), size, px, tags
        self.low = low
        self.id = Obj._next
        Obj._next += 1


class _Floor:
    id = 0
    center = (0.0, 0.0, 0.0)
    tags = {}


def sphere_mesh(rings=10, segs=16):
    v, idx = array("f"), array("I")
    for r in range(rings + 1):
        t = math.pi * r / rings
        for s in range(segs + 1):
            p = 2 * math.pi * s / segs
            v.extend((math.sin(t) * math.cos(p), math.cos(t), math.sin(t) * math.sin(p)))
    for r in range(rings):
        for s in range(segs):
            a, b = r * (segs + 1) + s, (r + 1) * (segs + 1) + s
            idx.extend((a, b, a + 1, a + 1, b, b + 1))
    return MeshData("mwe3d:sphere", v.tobytes(), v.tobytes(), None, [idx.tobytes()])


def disc_mesh(radius, y, n=96):
    v, nr, idx = array("f", (0.0, y, 0.0)), array("f", (0.0, 1.0, 0.0)), array("I")
    for i in range(n):
        a = 2 * math.pi * i / n
        v.extend((math.cos(a) * radius, y, math.sin(a) * radius))
        nr.extend((0.0, 1.0, 0.0))
        idx.extend((0, 1 + (i + 1) % n, 1 + i))
    return MeshData(f"mwe3d:floor:{y}", v.tobytes(), nr.tobytes(), None, [idx.tobytes()])


class Scene:
    def __init__(self):
        self.objs, self.markers = [], []
        self.hidden_groups = set()
        self.fade = 1.0               # < 1: objects of fade_groups (all when None) turn see-through
        self.fade_groups = None
        self.floor_y = None           # a floor disc under the scene, or None
        self.theme = "dark"
        self.xray_opacity = 0.8
        self.ghost_opacity = 0.9      # missing parts: a light outline, the parts behind stay readable

    def add(self, obj):
        self.objs.append(obj)
        return obj

    def shown(self):
        return [o for o in self.objs if o.visible and o.group not in self.hidden_groups]

    def bounds(self, objs=None):
        objs = [o for o in (objs if objs is not None else self.shown()) if not o.ghost] or objs or []
        if not objs:
            return (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0)
        return (tuple(min(o.lo[i] for o in objs) for i in range(3)),
                tuple(max(o.hi[i] for o in objs) for i in range(3)))

    def signature(self):
        """Changes whenever what is drawn changes (cheap: no walk over the objects)."""
        return (_Watched.generation, id(self.objs), len(self.objs), id(self.markers), len(self.markers),
                frozenset(self.hidden_groups), self.fade < 0.999,
                frozenset(self.fade_groups) if self.fade_groups is not None else None,
                self.floor_y, self.theme)


class Camera:
    """Turntable camera: orbit centre, distance, yaw/pitch (degrees), vertical view angle."""

    def __init__(self):
        self.target, self.dist, self.yaw, self.pitch, self.fov = (0.0, 0.3, 0.0), 6.0, 35.0, 20.0, 30.0

    @property
    def eye(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        d = (math.cos(p) * math.sin(y), math.sin(p), math.cos(p) * math.cos(y))
        return tuple(self.target[i] + d[i] * self.dist for i in range(3))

    @property
    def up(self):
        """Screen up: turns with the pitch, so the camera can go over the top and underneath."""
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        return (-math.sin(p) * math.sin(y), math.cos(p), -math.sin(p) * math.cos(y))

    def basis(self):
        f = M.norm(M.sub(self.target, self.eye))
        r = M.norm(M.cross(f, self.up))
        return f, r, M.cross(r, f)

    def frame(self, lo, hi):
        self.target = tuple((lo[i] + hi[i]) / 2 for i in range(3))
        radius = max(0.05, 0.5 * math.dist(lo, hi))
        self.dist = radius / math.sin(math.radians(self.fov) / 2) * 0.8

    def vp(self, aspect):
        near = min(max(self.dist * 0.02, 0.005), 0.5)
        return M.mul(M.perspective(self.fov, aspect, near, self.dist + 30.0), M.look_at(self.eye, self.target, self.up))


# ---------------------------------------------------------------------------- renderer

def _instance(matrix, tint, pid):
    """24 floats: matrix columns, tint rgba, pick id as rgba."""
    m = matrix
    return (m[0][0], m[1][0], m[2][0], m[3][0], m[0][1], m[1][1], m[2][1], m[3][1],
            m[0][2], m[1][2], m[2][2], m[3][2], m[0][3], m[1][3], m[2][3], m[3][3],
            tint[0], tint[1], tint[2], tint[3],
            (pid & 255) / 255.0, ((pid >> 8) & 255) / 255.0, ((pid >> 16) & 255) / 255.0, 1.0)


class _Batch:
    """One instanced draw call: same mesh, submesh, material; matrix/colour/id per instance."""
    __slots__ = ("mesh", "sub", "mat", "things", "data", "vao", "buf", "center")

    def __init__(self, mesh, sub, mat):
        self.mesh, self.sub, self.mat, self.things = mesh, sub, mat, []
        self.data, self.vao, self.buf, self.center = array("f"), None, None, (0.0, 0.0, 0.0)


PASSES = ("floor", "opaque", "marked", "clear", "faded", "ghost", "markers", "markers_low", "markers_px")


class Renderer:
    """GPU side. One per OpenGL context; call every method with that context current."""

    def __init__(self):
        self.ready = False
        self._meshes, self._textures = {}, {}
        self._sphere = sphere_mesh()
        self._sig, self._passes, self._batches = None, None, []
        self._u = {}
        self.timer = None
        self.stats = {}
        self.rebuilds = 0
        self.rebuild_ms = 0.0
        self.gl_info = ""

    def init_gl(self):
        ctx = QtGui.QOpenGLContext.currentContext()
        gl.load(ctx)
        self.prog = self._program(_VS, _FS, ATTRS)
        self.bg = self._program(_BG_VS, _BG_FS, {})
        self.bg_vao = QtGui.QOpenGLVertexArrayObject()
        self.bg_vao.create()
        self.loc = {n: self.prog.uniformLocation(n) for n in (
            "u_vp", "u_eye", "u_color", "u_opacity", "u_ambient", "u_diffuse", "u_specular",
            "u_power", "u_textured", "u_has_normals", "u_cutout", "u_mode", "u_tex", "u_screen",
            "u_detail", "u_has_detail", "u_detail_scale", "u_detail_mask", "u_has_detail_mask")}
        try:
            self.timer = gl.GpuTimer()
        except Exception:
            self.timer = None
        fmt = ctx.format()
        self.gl_info = f"OpenGL {fmt.majorVersion()}.{fmt.minorVersion()}"
        self.ready = True

    @staticmethod
    def _program(vs, fs, attrs):
        p = QtGui.QOpenGLShaderProgram()
        if not p.addShaderFromSourceCode(QtGui.QOpenGLShader.Vertex, vs) or \
           not p.addShaderFromSourceCode(QtGui.QOpenGLShader.Fragment, fs):
            raise RuntimeError("mwe3d shader: " + p.log())
        for name, loc in attrs.items():
            p.bindAttributeLocation(name, loc)
        if not p.link():
            raise RuntimeError("mwe3d shader link: " + p.log())
        return p

    def release(self):
        """Free the GPU objects (context current)."""
        self._free_batches()
        for g in self._meshes.values():
            for b in g["bufs"]:
                b.destroy()
        for t in self._textures.values():
            if t[0] is not None:
                t[0].destroy()
        self._meshes, self._textures = {}, {}

    # ---------------------------------------------------------------- uploads
    def _gpu(self, mesh):
        g = self._meshes.get(mesh.key)
        if g is not None:
            return g
        attrs, bufs, size = [], [], 0
        for loc, data, n in ((0, mesh.v, 3), (1, mesh.n, 3), (2, mesh.uv, 2)):
            if data:
                b = QtGui.QOpenGLBuffer(QtGui.QOpenGLBuffer.VertexBuffer)
                b.create()
                b.bind()
                b.allocate(data, len(data))
                b.release()
                attrs.append((loc, b, n))
                bufs.append(b)
                size += len(data)
        ib = QtGui.QOpenGLBuffer(QtGui.QOpenGLBuffer.IndexBuffer)
        ib.create()
        ib.bind()
        ib.allocate(mesh.index, len(mesh.index))
        ib.release()
        bufs.append(ib)
        size += len(mesh.index)
        g = self._meshes[mesh.key] = {"attrs": attrs, "ib": ib, "bufs": bufs, "bytes": size,
                                      "n": bool(mesh.n), "uv": bool(mesh.uv)}
        return g

    def _texture(self, path):
        t = self._textures.get(path)
        if t is None and str(path).endswith(".mwt"):
            try:
                t = self._textures[path] = _load_mwt(path)
            except (OSError, ValueError, KeyError) as e:
                print(f"mwe3d: texture {path}: {e}")
                t = self._textures[path] = (None, False, 0)
        if t is None:
            img = QtGui.QImage(path)
            if img.isNull():
                self._textures[path] = t = (None, False, 0)
                return t
            img = img.convertToFormat(QtGui.QImage.Format_RGBA8888).mirrored()
            raw = img.constBits().asstring(img.sizeInBytes())
            alpha = raw[3::4]
            cutout = len(alpha.translate(None, bytes(range(250, 256)))) > 0.001 * len(alpha)
            tex = QtGui.QOpenGLTexture(img, QtGui.QOpenGLTexture.GenerateMipMaps)
            tex.setMinMagFilters(QtGui.QOpenGLTexture.LinearMipMapLinear, QtGui.QOpenGLTexture.Linear)
            tex.setMaximumAnisotropy(8.0)
            tex.setWrapMode(QtGui.QOpenGLTexture.Repeat)
            self._textures[path] = t = (tex, cutout, img.width() * img.height() * 4 * 4 // 3)
        return t

    def _upload_batch(self, b):
        g = self._gpu(b.mesh)
        if b.mat.texture and g["uv"]:
            self._texture(b.mat.texture)
        if b.mat.detail and g["uv"]:
            self._texture(b.mat.detail)
            if b.mat.detail_mask:
                self._texture(b.mat.detail_mask)
        p = self.prog
        p.bind()
        vao = QtGui.QOpenGLVertexArrayObject()
        vao.create()
        vao.bind()
        have = set()
        for loc, buf, n in g["attrs"]:
            buf.bind()
            p.enableAttributeArray(loc)
            p.setAttributeBuffer(loc, gl.GL_FLOAT, 0, n, 0)
            have.add(loc)
        for loc in (0, 1, 2):
            if loc not in have:
                p.disableAttributeArray(loc)
        g["ib"].bind()
        data = b.data.tobytes()
        inst = QtGui.QOpenGLBuffer(QtGui.QOpenGLBuffer.VertexBuffer)
        inst.create()
        inst.bind()
        inst.allocate(data, len(data))
        for k in range(6):
            loc = 3 + k
            p.enableAttributeArray(loc)
            p.setAttributeBuffer(loc, gl.GL_FLOAT, k * 16, 4, INSTANCE_BYTES)
            gl.glVertexAttribDivisor(loc, 1)
        vao.release()
        inst.release()
        b.vao, b.buf = vao, inst

    def _free_batches(self):
        for b in self._batches:
            if b.vao is not None:
                b.vao.destroy()
                b.buf.destroy()
        self._batches, self._passes = [], None

    # ---------------------------------------------------------------- draw lists
    def _rebuild(self, scene):
        """Group the shown objects into batches per display pass (only when the scene changed)."""
        t0 = time.perf_counter()
        self._free_batches()
        self.rebuilds += 1
        fading = scene.fade < 0.999
        groups = {}

        def put(pass_name, thing, mesh, sub, mat, matrix, tint, single=False):
            key = (pass_name, thing.id) if single else (pass_name, mesh.key, sub, mat.key())
            b = groups.get(key)
            if b is None:
                b = groups[key] = _Batch(mesh, sub, mat)
                b.center = thing.center if single else (0.0, 0.0, 0.0)
            b.things.append(thing)
            b.data.extend(_instance(matrix, tint, thing.id))

        none = (0.0, 0.0, 0.0, 0.0)
        for o in scene.shown():
            m = o.material
            if o.ghost:
                put("ghost", o, o.mesh, o.sub, m, o.matrix, tuple(o.highlight or DEFAULT_GHOST) + (1.0,))
            elif o.highlight is not None:
                put("marked", o, o.mesh, o.sub, m, o.matrix, tuple(o.highlight) + (0.75,))
            elif fading and (scene.fade_groups is None or o.group in scene.fade_groups):
                put("faded", o, o.mesh, o.sub, m, o.matrix, none, single=True)
            elif m.glass or m.opacity < 0.999:
                put("clear", o, o.mesh, o.sub, m, o.matrix, none, single=True)
            else:
                put("opaque", o, o.mesh, o.sub, m, o.matrix, none)
        marker_mat = Material((1, 1, 1), specular=0.4, ambient=0.35, diffuse=0.8)
        for mk in scene.markers:
            if mk.px:
                put("markers_low" if mk.low else "markers_px", mk, self._sphere, 0, marker_mat,
                    M.mul(M.translate(*mk.pos), M.scale(mk.px)), tuple(mk.color) + (1.0,))
            else:
                put("markers", mk, self._sphere, 0, marker_mat,
                    M.mul(M.translate(*mk.pos), M.scale(mk.size)), tuple(mk.color) + (1.0,))
        if scene.floor_y is not None:
            th = THEMES.get(scene.theme, THEMES["dark"])
            put("floor", _Floor, disc_mesh(4.2, scene.floor_y), 0, Material(th["floor"], specular=0.15),
                M.IDENTITY, none)
        passes = {k: [] for k in PASSES}
        for key, b in groups.items():
            self._upload_batch(b)
            passes[key[0]].append(b)
            self._batches.append(b)
        self._passes = passes
        self.rebuild_ms = (time.perf_counter() - t0) * 1000

    # ---------------------------------------------------------------- drawing
    def _uniform(self, name, value):
        if self._u.get(name) != value:
            self._u[name] = value
            if isinstance(value, tuple):
                value = QtGui.QVector2D(*value) if len(value) == 2 else QtGui.QVector3D(*value)
            self.prog.setUniformValue(self.loc[name], value)

    def _draw(self, b, mode=0, opacity=None):
        mat, g = b.mat, self._meshes[b.mesh.key]
        self._uniform("u_mode", mode)
        self._uniform("u_has_normals", int(g["n"]))
        tex, cut = None, False
        if mode == 0 and mat.texture and g["uv"]:
            tex, cut, _ = self._texture(mat.texture)
        self._uniform("u_color", mat.color)
        self._uniform("u_opacity", float(mat.opacity if opacity is None else opacity))
        self._uniform("u_textured", int(tex is not None))
        self._uniform("u_cutout", int(cut))
        # float() always: an int would go to glUniform1i, which GL refuses for a float uniform
        self._uniform("u_ambient", float(mat.ambient))
        self._uniform("u_diffuse", float(mat.diffuse))
        self._uniform("u_specular", float(mat.specular))
        self._uniform("u_power", float(max(mat.power, 1.0)))
        det = self._texture(mat.detail)[0] if (tex is not None and mat.detail) else None
        self._uniform("u_has_detail", int(det is not None))
        if det is not None:
            self._uniform("u_detail_scale", tuple(float(x) for x in mat.detail_scale))
            det.bind(1)
            mask = self._texture(mat.detail_mask)[0] if mat.detail_mask else None
            self._uniform("u_has_detail_mask", int(mask is not None))
            if mask is not None:
                mask.bind(2)
        if tex is not None:
            tex.bind(0)
        b.vao.bind()
        off, count = b.mesh.subs[b.sub]
        n = len(b.things)
        gl.draw_instanced(count, off, n)
        s = self.stats
        s["draw calls"] += 1
        s["instances"] += n
        s["triangles"] += count // 3 * n
        s["vertices"] += b.mesh.vertices * n

    def _begin(self, camera, w, h):
        gl.glViewport(0, 0, w, h)
        gl.glClearColor(0.0, 0.0, 0.0, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        self.prog.bind()
        self._u = {}
        self.prog.setUniformValue(self.loc["u_vp"], QtGui.QMatrix4x4(*M.flat(camera.vp(w / max(h, 1)))))
        self.prog.setUniformValue(self.loc["u_eye"], QtGui.QVector3D(*camera.eye))
        self.prog.setUniformValue(self.loc["u_tex"], 0)
        self.prog.setUniformValue(self.loc["u_detail"], 1)
        self.prog.setUniformValue(self.loc["u_detail_mask"], 2)
        self._uniform("u_screen", 0.0)
        # one pixel at distance 1, for markers sized in pixels
        self._px = 2 * math.tan(math.radians(camera.fov) / 2) / max(h, 1)

    def _sync(self, scene):
        sig = scene.signature()
        if sig != self._sig or self._passes is None:
            self._rebuild(scene)
            self._sig = sig
            return True
        return False

    def paint(self, scene, camera, w, h):
        """Draw into the bound framebuffer; fills self.stats."""
        if not self.ready:
            self.init_gl()
        t0 = time.perf_counter()
        self.stats = s = {"draw calls": 0, "instances": 0, "triangles": 0, "vertices": 0}
        if self.timer:
            self.timer.begin()
        rebuilt = self._sync(scene)
        th = THEMES.get(scene.theme, THEMES["dark"])
        self._begin(camera, w, h)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_BLEND)
        gl.glDisable(gl.GL_CULL_FACE)
        self.bg.bind()
        self.bg.setUniformValue("u_bottom", QtGui.QVector3D(*th["sky_bottom"]))
        self.bg.setUniformValue("u_top", QtGui.QVector3D(*th["sky_top"]))
        self.bg_vao.bind()
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        self.bg_vao.release()
        s["draw calls"] += 1
        self.prog.bind()
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthFunc(gl.GL_LEQUAL)
        P = self._passes
        eye = camera.eye
        below = scene.floor_y is not None and eye[1] < scene.floor_y
        for b in ([] if below else P["floor"]) + P["opaque"] + P["marked"]:
            self._draw(b)
        clear = P["clear"] + P["faded"]
        if below:                                 # seen from under the floor: a faint glass plate
            clear = clear + P["floor"]
        if clear or P["marked"] or P["ghost"]:
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
            gl.glColorMask(1, 1, 1, 0)           # keep the framebuffer opaque (Qt composes it)
            gl.glDepthMask(0)
            faded = set(id(b) for b in P["faded"])
            floor = set(id(b) for b in P["floor"])
            clear.sort(key=lambda b: -math.dist(b.center, eye) if id(b) not in floor else -1e9)
            for b in clear:
                op = 0.12 if id(b) in floor else b.mat.opacity * (scene.fade if id(b) in faded else 1.0)
                self._draw(b, opacity=op)
            gl.glDepthFunc(gl.GL_GREATER)         # x-ray: hidden parts of marked objects
            for b in P["marked"]:
                self._draw(b, mode=1, opacity=scene.xray_opacity)
            gl.glDisable(gl.GL_DEPTH_TEST)
            for b in P["ghost"]:
                self._draw(b, mode=3, opacity=scene.ghost_opacity)
            gl.glDepthMask(1)
            gl.glColorMask(1, 1, 1, 1)
            gl.glDisable(gl.GL_BLEND)
        gl.glDisable(gl.GL_DEPTH_TEST)
        for b in P["markers"]:                    # markers over everything
            self._draw(b)
        self._uniform("u_screen", self._px)
        for b in P["markers_low"] + P["markers_px"]:
            self._draw(b)
        self._uniform("u_screen", 0.0)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthFunc(gl.GL_LEQUAL)
        if self.timer:
            self.timer.end()
        s["cpu ms"] = (time.perf_counter() - t0) * 1000
        s["gpu ms"] = self.timer.ms if self.timer else None
        s["rebuilt"] = rebuilt
        s["rebuild ms"] = self.rebuild_ms
        s["rebuilds"] = self.rebuilds
        s["batches"] = len(self._batches)
        s["objects"] = len(scene.objs)
        s["shown"] = sum(len(b.things) for k in ("opaque", "marked", "clear", "faded", "ghost")
                         for b in P[k])
        s["markers"] = len(scene.markers)
        s["floor"] = "see-through (camera below)" if below else ("on" if P["floor"] else "off")
        s["meshes"] = len(self._meshes)
        s["textures"] = sum(1 for t in self._textures.values() if t[0] is not None)
        s["gpu MB"] = (sum(g["bytes"] for g in self._meshes.values())
                       + sum(len(b.data) * 4 for b in self._batches)
                       + sum(t[2] for t in self._textures.values())) / 1048576

    def pick(self, scene, camera, w, h, x, y):
        """The Obj or Marker under pixel (x, y from the top), or None. Renders ids into an FBO."""
        if not self.ready:
            self.init_gl()
        self._sync(scene)
        fmt = QtGui.QOpenGLFramebufferObjectFormat()    # (PyQt5's w, h, attachment overload
        fmt.setAttachment(QtGui.QOpenGLFramebufferObject.Depth)   # makes an invalid FBO)
        fbo = QtGui.QOpenGLFramebufferObject(w, h, fmt)
        fbo.bind()
        keep = self.stats
        self.stats = {"draw calls": 0, "instances": 0, "triangles": 0, "vertices": 0}
        self._begin(camera, w, h)
        gl.glDisable(gl.GL_BLEND)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthFunc(gl.GL_LEQUAL)
        P = self._passes
        for b in P["opaque"] + P["clear"] + P["faded"]:
            self._draw(b, mode=2)
        gl.glClear(gl.GL_DEPTH_BUFFER_BIT)   # then "all is well" dots
        self._uniform("u_screen", self._px * 1.5)
        for b in P["markers_low"]:
            self._draw(b, mode=2)
        self._uniform("u_screen", 0.0)
        gl.glClear(gl.GL_DEPTH_BUFFER_BIT)   # marked parts are seen through everything: they win
        for b in P["marked"] + P["ghost"]:
            self._draw(b, mode=2)
        gl.glClear(gl.GL_DEPTH_BUFFER_BIT)   # markers win over parts
        for b in P["markers"]:
            self._draw(b, mode=2)
        self._uniform("u_screen", self._px * 1.5)     # a little easier to hit than to see
        for b in P["markers_px"]:
            self._draw(b, mode=2)
        # a block around the cursor: small marked things (a loose bolt is a few pixels) are
        # found when the click is near them, not only exactly on them
        r = self.pick_radius
        cx, cy = int(x), int(h - 1 - y)
        x0, y0 = max(0, cx - r), max(0, cy - r)
        bw, bh = min(w, cx + r + 1) - x0, min(h, cy + r + 1) - y0
        block = gl.read_pixels(x0, y0, bw, bh) if bw > 0 and bh > 0 else b""
        fbo.release()
        self.stats = keep
        things = {t.id: t for b in self._batches for t in b.things}
        centre, best = None, None
        for i in range(0, len(block), 4):
            pid = block[i] | (block[i + 1] << 8) | (block[i + 2] << 16)
            t = things.get(pid) if pid else None
            if t is None:
                continue
            px, py = x0 + (i // 4) % bw, y0 + (i // 4) // bw
            d = (px - cx) ** 2 + (py - cy) ** 2
            if d == 0:
                centre = t
            if self.pick_prefer(t) and (best is None or d < best[0]):
                best = (d, t)
        return best[1] if best else centre

    pick_radius = 6

    @staticmethod
    def pick_prefer(thing):
        """Things a click near them (within pick_radius) still hits: small marked objects."""
        if isinstance(thing, Marker):
            return True
        return thing.highlight is not None and thing.tags.get("small", False)
