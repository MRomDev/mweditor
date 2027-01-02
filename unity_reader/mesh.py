"""Mesh geometry of Unity 5.0 (uncompressed meshes, as My Winter Car has them) without numpy.

decode(mesh_fields) -> Geometry with little-endian bytes ready for the GPU:
    positions / normals: float32 xyz, uv0: float32 uv (None if the mesh has none),
    submeshes: [uint32 triangle indices] (strips and quads turned into triangle lists).
"""
import struct
from array import array

# Unity 5.0 channels: 0 vertex, 1 normal, 2 color, 3 uv0, 4 uv1, 5 uv2, 6 uv3, 7 tangent
VERTEX, NORMAL, COLOR, UV0, UV1, UV2, UV3, TANGENT = range(8)
# channel formats before 2017: 0 float, 1 half, 2 color (4 bytes), 3 byte
_COMPONENT_SIZE = {0: 4, 1: 2, 2: 1, 3: 1}
_TRIANGLES, _STRIP, _QUADS = 0, 1, 2


class MeshDecodeError(Exception):
    pass


class Geometry:
    __slots__ = ("name", "vertex_count", "positions", "normals", "uv0", "colors", "submeshes", "bounds")

    def __init__(self, name, vertex_count):
        self.name, self.vertex_count = name, vertex_count
        self.positions = self.normals = self.uv0 = self.colors = None
        self.submeshes = []
        self.bounds = None


def _streams(channels, vertex_count):
    """Stream offsets and strides, as Unity 5.0 lays them out (streams 16-byte aligned)."""
    out, offset = [], 0
    for s in range(1 + max(c["stream"] for c in channels)):
        stride = 0
        for c in channels:
            if c["stream"] == s and c["dimension"] > 0:
                dim = 4 if c["format"] == 2 else (c["dimension"] & 0xF)
                stride += dim * _COMPONENT_SIZE[c["format"]]
        out.append((offset, stride))
        offset += vertex_count * stride
        offset = (offset + 15) & ~15
    return out


def _channel(data, n, stream, ch):
    """One channel as a flat array (floats for float/half formats, bytes for colours)."""
    s_off, stride = stream
    fmt = ch["format"]
    dim = 4 if fmt == 2 else (ch["dimension"] & 0xF)
    base = s_off + ch["offset"]
    if base + (n - 1) * stride + dim * _COMPONENT_SIZE[fmt] > len(data):
        raise MeshDecodeError("vertex data shorter than its channels")
    if fmt == 0 and base % 4 == 0 and stride % 4 == 0:
        mv = memoryview(data).cast("B")[: (len(data) // 4) * 4].cast("f")
        step, first = stride // 4, base // 4
        out = array("f", bytes(4 * n * dim))
        for d in range(dim):
            out[d::dim] = array("f", mv[first + d: first + d + step * (n - 1) + 1: step])
        return out
    if fmt in (0, 1):
        code, size = ("f", 4) if fmt == 0 else ("e", 2)
        st = struct.Struct(f"<{dim}{code}")
        out = array("f")
        for v in range(n):
            out.extend(st.unpack_from(data, base + v * stride))
        return out
    out = bytearray(n * dim)                                  # colour / byte channels
    for v in range(n):
        p = base + v * stride
        out[v * dim:(v + 1) * dim] = data[p:p + dim]
    return out


def _le(a):
    import sys
    if sys.byteorder != "little":
        a = array(a.typecode, a)
        a.byteswap()
    return a.tobytes()


def decode(m):
    """Geometry of a Mesh read by SerializedFile.read()."""
    if m.get("m_MeshCompression"):
        raise MeshDecodeError(f"{m.get('m_Name')}: compressed meshes are not supported")
    vd = m["m_VertexData"]
    n = vd["m_VertexCount"]
    g = Geometry(m["m_Name"], n)
    aabb = m.get("m_LocalAABB")
    if aabb:
        c, e = aabb["m_Center"], aabb["m_Extent"]
        g.bounds = ((c["x"] - e["x"], c["y"] - e["y"], c["z"] - e["z"]),
                    (c["x"] + e["x"], c["y"] + e["y"], c["z"] + e["z"]))
    if n == 0:
        return g
    chans = vd["m_Channels"]
    streams = _streams(chans, n)
    data = vd["m_DataSize"]
    for idx, attr in ((VERTEX, "positions"), (NORMAL, "normals"), (UV0, "uv0"), (COLOR, "colors")):
        if idx < len(chans) and chans[idx]["dimension"] > 0:
            ch = chans[idx]
            vals = _channel(data, n, streams[ch["stream"]], ch)
            dim = 4 if ch["format"] == 2 else (ch["dimension"] & 0xF)
            if attr == "uv0" and dim > 2:                      # keep u, v
                vals = array("f", (x for i, x in enumerate(vals) if i % dim < 2))
            if attr in ("positions", "normals") and dim != 3:
                raise MeshDecodeError(f"{g.name}: {attr} with {dim} components")
            setattr(g, attr, _le(vals) if isinstance(vals, array) else bytes(vals))
    ib = m["m_IndexBuffer"]
    idx16 = array("H")
    idx16.frombytes(ib[: len(ib) // 2 * 2])
    import sys
    if sys.byteorder != "little":
        idx16.byteswap()
    for sm in m["m_SubMeshes"]:
        first, count, topo = sm["firstByte"] // 2, sm["indexCount"], sm["topology"]
        seg = idx16[first:first + count]
        if topo == _TRIANGLES:
            tris = array("I", seg[: len(seg) // 3 * 3])
        elif topo == _STRIP:
            tris = array("I")
            for i in range(len(seg) - 2):
                a, b, c = seg[i], seg[i + 1], seg[i + 2]
                if a == b or a == c or b == c:
                    continue
                tris.extend((b, a, c) if i & 1 else (a, b, c))
        elif topo == _QUADS:
            tris = array("I")
            for i in range(0, len(seg) - 3, 4):
                a, b, c, d = seg[i:i + 4]
                tris.extend((a, b, c, a, c, d))
        else:
            tris = array("I")                                   # lines / points: nothing to draw
        g.submeshes.append(_le(tris))
    return g
