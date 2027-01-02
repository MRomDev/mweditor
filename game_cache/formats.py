"""File formats of the game cache: meshes (.mwm) and textures (.mwt), readable without numpy/PIL.

Both: 4-byte magic, uint32 little-endian header length, a UTF-8 JSON header, then the blobs the
header points to (offsets from the start of the blob area). Bytes go to the GPU as they are.

.mwm header: {"name", "vertices", "bounds", "v": [off, len], "n": [off, len] | null,
              "uv": [off, len] | null, "subs": [[off, index count], ...]}
    v, n: float32 xyz; uv: float32 uv; subs: uint32 triangle indices. Unity space (left-handed).
.mwt header: {"name", "width", "height", "format": "DXT1" | "DXT5" | "RGBA8", "cutout": bool | null,
              "levels": [byte size of each mip level]}   (one level for RGBA8: the GPU makes mips)
    rows bottom-up (as OpenGL expects); the levels follow each other, biggest first.
"""
import json
import os
import struct

MESH_MAGIC, TEX_MAGIC = b"MWM1", b"MWT1"


def _write(path, magic, header, blobs):
    head = json.dumps(header, separators=(",", ":")).encode("utf-8")
    tmp = str(path) + ".tmp"
    with open(tmp, "wb") as f:
        f.write(magic + struct.pack("<I", len(head)) + head)
        for b in blobs:
            f.write(b)
    os.replace(tmp, path)


def _read(path, magic):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != magic:
        raise ValueError(f"{path}: not a {magic.decode()} file")
    n = struct.unpack_from("<I", data, 4)[0]
    header = json.loads(data[8:8 + n].decode("utf-8"))
    return header, memoryview(data)[8 + n:]


def write_mesh(path, geo):
    blobs, off, header = [], 0, {"name": geo.name, "vertices": geo.vertex_count, "bounds": geo.bounds}

    def add(b):
        nonlocal off
        if not b:
            return None
        blobs.append(b)
        r = [off, len(b)]
        off += len(b)
        return r
    header["v"] = add(geo.positions)
    header["n"] = add(geo.normals) if geo.normals and len(geo.normals) == len(geo.positions or b"") else None
    header["uv"] = add(geo.uv0) if geo.uv0 and len(geo.uv0) * 3 == len(geo.positions or b"") * 2 else None
    header["subs"] = []
    for s in geo.submeshes:
        r = add(s)
        header["subs"].append([r[0], len(s) // 4] if r else [off, 0])
    _write(path, MESH_MAGIC, header, blobs)


def read_mesh(path):
    """(header, blob memoryview): slices header["v"] etc. of the blob area."""
    return _read(path, MESH_MAGIC)


def write_texture(path, name, width, height, fmt, levels, cutout=None):
    """levels: bytes of level 0, or a list of the mip levels (biggest first)."""
    if isinstance(levels, (bytes, bytearray, memoryview)):
        levels = [bytes(levels)]
    _write(path, TEX_MAGIC, {"name": name, "width": width, "height": height, "format": fmt,
                             "cutout": cutout, "levels": [len(x) for x in levels]}, levels)


def read_texture(path):
    return _read(path, TEX_MAGIC)
