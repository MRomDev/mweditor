"""Reader of Unity 5.0 serialized files (format 14, no type trees), as My Winter Car ships them.

Pure Python (struct, no numpy): the object table is read at open, objects on demand. Layouts of
the classes come from layouts.py (Unity 5.0.0f4 never changes for this game); each layout is
compiled once into a chain of small reader functions.
"""
import os
import struct

from .layouts import LAYOUTS, UNITY_VERSION

_PRIM = {
    "bool": ("?", 1), "char": ("c", 1), "SInt8": ("b", 1), "UInt8": ("B", 1),
    "SInt16": ("h", 2), "short": ("h", 2), "UInt16": ("H", 2), "unsigned short": ("H", 2),
    "int": ("i", 4), "SInt32": ("i", 4), "UInt32": ("I", 4), "unsigned int": ("I", 4),
    "SInt64": ("q", 8), "long long": ("q", 8), "UInt64": ("Q", 8), "unsigned long long": ("Q", 8),
    "float": ("f", 4), "double": ("d", 8),
}
_I32 = struct.Struct("<i")


class UnityReadError(Exception):
    pass


class _Buf:
    __slots__ = ("b", "p")

    def __init__(self, data):
        self.b, self.p = data, 0

    def align(self):
        self.p = (self.p + 3) & ~3


# ---------------------------------------------------------------------------- layout compiler

def _compile(node):
    """node = (type, name, align, children) -> fn(buf) -> value."""
    typ, _name, align, kids = node
    fn = _compile_inner(typ, kids)
    if not align:
        return fn

    def aligned(buf, fn=fn):
        v = fn(buf)
        buf.align()
        return v
    return aligned


def _array_of(elem_node, align_after):
    """Reader of an Array node (size + elements); primitive arrays are read in one go."""
    etype, _n, ealign, ekids = elem_node
    if etype in _PRIM and not ealign:
        code, size = _PRIM[etype]
        if etype in ("char", "UInt8", "SInt8") or etype == "bool":
            def read(buf):
                n = _I32.unpack_from(buf.b, buf.p)[0]
                buf.p += 4
                v = bytes(buf.b[buf.p:buf.p + n])
                buf.p += n
                if align_after:
                    buf.align()
                return v
            return read
        st = {}

        def read(buf, code=code, size=size):
            n = _I32.unpack_from(buf.b, buf.p)[0]
            buf.p += 4
            s = st.get(n) or st.setdefault(n, struct.Struct(f"<{n}{code}"))
            v = s.unpack_from(buf.b, buf.p)
            buf.p += n * size
            if align_after:
                buf.align()
            return list(v)
        return read
    efn = _compile(elem_node)

    def read(buf):
        n = _I32.unpack_from(buf.b, buf.p)[0]
        if n < 0 or n > 50_000_000:
            raise UnityReadError(f"bad array size {n}")
        buf.p += 4
        v = [efn(buf) for _ in range(n)]
        if align_after:
            buf.align()
        return v
    return read


def _compile_inner(typ, kids):
    if typ in _PRIM:
        s = struct.Struct("<" + _PRIM[typ][0])
        size = s.size

        def prim(buf, s=s, size=size):
            v = s.unpack_from(buf.b, buf.p)[0]
            buf.p += size
            return v
        return prim
    if typ == "string":
        arr = kids[0]
        read = _array_of(arr[3][1], arr[2])

        def string(buf):
            return read(buf).decode("utf-8", "replace")
        return string
    if typ == "TypelessData":
        def typeless(buf):
            n = _I32.unpack_from(buf.b, buf.p)[0]
            buf.p += 4
            v = bytes(buf.b[buf.p:buf.p + n])
            buf.p += n
            return v
        return typeless
    if len(kids) == 1 and kids[0][0] == "Array":            # vector / map / set / staticvector
        arr = kids[0]
        return _array_of(arr[3][1], arr[2])
    if typ.startswith("PPtr<"):
        s = struct.Struct("<iq")

        def pptr(buf, s=s):
            v = s.unpack_from(buf.b, buf.p)
            buf.p += 12
            return v                                          # (file_id, path_id)
        return pptr
    if typ == "pair":
        a, b = _compile(kids[0]), _compile(kids[1])

        def pair(buf):
            return (a(buf), b(buf))
        return pair
    # fixed run of primitives without alignment (Vector3f, Quaternionf, AABB...): one struct
    if kids and all(k[0] in _PRIM and not k[2] and not k[3] for k in kids):
        s = struct.Struct("<" + "".join(_PRIM[k[0]][0] for k in kids))
        names = tuple(k[1] for k in kids)

        def flat(buf, s=s, names=names):
            v = s.unpack_from(buf.b, buf.p)
            buf.p += s.size
            return dict(zip(names, v))
        return flat
    fields = tuple((k[1], _compile(k)) for k in kids)

    def struct_(buf):
        return {name: fn(buf) for name, fn in fields}
    return struct_


_COMPILED = {}


def reader_for(class_id):
    fn = _COMPILED.get(class_id)
    if fn is None:
        node = LAYOUTS.get(class_id)
        if node is None:
            raise UnityReadError(f"class {class_id} has no layout")
        fn = _COMPILED[class_id] = _compile(node)
    return fn


# ---------------------------------------------------------------------------- file

CLASS_NAMES = {1: "GameObject", 4: "Transform", 21: "Material", 23: "MeshRenderer", 28: "Texture2D",
               33: "MeshFilter", 43: "Mesh", 48: "Shader", 49: "TextAsset", 114: "MonoBehaviour",
               115: "MonoScript", 137: "SkinnedMeshRenderer"}


class ObjectInfo:
    __slots__ = ("file", "path_id", "offset", "size", "type_id", "class_id")

    def __init__(self, file, path_id, offset, size, type_id, class_id):
        self.file, self.path_id, self.offset, self.size = file, path_id, offset, size
        self.type_id, self.class_id = type_id, class_id

    @property
    def type_name(self):
        return CLASS_NAMES.get(self.class_id, f"class{self.class_id}")

    def raw(self):
        return self.file.raw(self)

    def read(self):
        return self.file.read(self)

    def __repr__(self):
        return f"<{self.type_name} {self.file.name}:{self.path_id}>"


class SerializedFile:
    """One .assets / levelN file. objects: {path_id: ObjectInfo}; externals: [file name]
    (file_id N in a PPtr is externals[N-1]; 0 is this file)."""

    def __init__(self, path):
        self.path = str(path)
        self.name = os.path.basename(self.path)
        self._fh = None
        with open(self.path, "rb") as f:
            head = f.read(20)
            meta_size, file_size, version, data_offset = struct.unpack(">IIII", head[:16])
            if version != 14:
                raise UnityReadError(f"{self.name}: serialized format {version}, expected 14 (Unity 5.0)")
            if head[16] != 0:
                raise UnityReadError(f"{self.name}: big-endian files are not supported")
            meta = f.read(meta_size)
        self.version, self.data_offset, self.file_size = version, data_offset, file_size
        b = _Buf(meta)

        def i32():
            v = _I32.unpack_from(b.b, b.p)[0]
            b.p += 4
            return v

        def cstr():
            end = b.b.index(b"\0", b.p)
            v = b.b[b.p:end].decode("utf-8", "replace")
            b.p = end + 1
            return v
        self.unity_version = cstr()
        if not self.unity_version.startswith("5.0."):
            raise UnityReadError(f"{self.name}: Unity {self.unity_version}, expected {UNITY_VERSION}")
        self.platform = i32()
        self.type_tree = bool(b.b[b.p])
        b.p += 1
        if self.type_tree:
            raise UnityReadError(f"{self.name}: files with type trees are not expected here")
        self.types = []
        for _ in range(i32()):
            cid = i32()
            b.p += 32 if cid < 0 else 16                   # script id hash + type hash
            self.types.append(cid)
        self.objects = {}
        rec = struct.Struct("<qIIiHh")
        for _ in range(i32()):
            b.align()
            path_id, start, size, type_id, class_id, _script = rec.unpack_from(b.b, b.p)
            b.p += rec.size
            self.objects[path_id] = ObjectInfo(self, path_id, data_offset + start, size, type_id, class_id)
        for _ in range(i32()):                              # script types (file index, local id)
            b.p += 4
            b.align()
            b.p += 8
        self.externals = []
        for _ in range(i32()):
            cstr()
            b.p += 20                                       # guid + type
            self.externals.append(cstr())

    # -------------------------------------------------------------------- data
    def _file(self):
        if self._fh is None:
            self._fh = open(self.path, "rb")
        return self._fh

    def close(self):
        if self._fh is not None:
            self._fh.close()
            self._fh = None

    def raw(self, info):
        f = self._file()
        f.seek(info.offset)
        data = f.read(info.size)
        if len(data) != info.size:
            raise UnityReadError(f"{info!r}: file ends early")
        return data

    def read(self, info):
        """The object's fields as dicts/lists/tuples (PPtr = (file_id, path_id)).
        MonoBehaviour: the common header plus "_raw" (all bytes, for the FSM reader)."""
        data = self.raw(info)
        buf = _Buf(data)
        try:
            out = reader_for(info.class_id)(buf)
        except (struct.error, IndexError, UnicodeError) as e:
            raise UnityReadError(f"{info!r}: {e}") from None
        if info.class_id == 114:
            out["_raw"] = data
            out["_end"] = buf.p
        elif buf.p != len(data):
            raise UnityReadError(f"{info!r}: read {buf.p} of {len(data)} bytes (layout mismatch)")
        return out

    def of_class(self, class_id):
        return [o for o in self.objects.values() if o.class_id == class_id]

    def __repr__(self):
        return f"<SerializedFile {self.name} {len(self.objects)} objects>"
