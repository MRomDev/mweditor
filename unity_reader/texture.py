"""Texture2D of Unity 5.0 without PIL or numpy.

level0(tex) -> Image: the biggest mip level, either still compressed (DXT1/DXT5: the GPU decodes
them itself, glCompressedTexImage2D) or as RGBA8 bytes. Rows are bottom-up, as Unity stores them
and as OpenGL expects them. to_rgba() decodes DXT in pure Python (previews, the cross-check).
"""
import struct

ALPHA8, ARGB4444, RGB24, RGBA32, ARGB32, RGB565, DXT1, DXT5, RGBA4444, BGRA32 = 1, 2, 3, 4, 5, 7, 10, 12, 13, 14
NAMES = {ALPHA8: "Alpha8", ARGB4444: "ARGB4444", RGB24: "RGB24", RGBA32: "RGBA32", ARGB32: "ARGB32",
         RGB565: "RGB565", DXT1: "DXT1", DXT5: "DXT5", RGBA4444: "RGBA4444", BGRA32: "BGRA32"}
_BPP = {ALPHA8: 1, ARGB4444: 2, RGB24: 3, RGBA32: 4, ARGB32: 4, RGB565: 2, RGBA4444: 2, BGRA32: 4}


class TextureError(Exception):
    pass


class Image:
    __slots__ = ("name", "width", "height", "format", "data", "compressed")

    def __init__(self, name, width, height, fmt, data, compressed):
        self.name, self.width, self.height, self.format = name, width, height, fmt
        self.data, self.compressed = data, compressed

    def __repr__(self):
        return f"<Image {self.name} {self.width}x{self.height} {NAMES.get(self.format, self.format)}>"


def level0_size(w, h, fmt):
    if fmt in (DXT1, DXT5):
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * (8 if fmt == DXT1 else 16)
    if fmt in _BPP:
        return w * h * _BPP[fmt]
    raise TextureError(f"texture format {fmt} is not supported")


def level0(t):
    """Image of a Texture2D read by SerializedFile.read(): DXT kept compressed, others as RGBA8."""
    w, h, fmt = t["m_Width"], t["m_Height"], t["m_TextureFormat"]
    data = t["image data"]
    n = level0_size(w, h, fmt)
    if len(data) < n:
        raise TextureError(f"{t['m_Name']}: {len(data)} bytes, level 0 needs {n}")
    data = data[:n]
    if fmt in (DXT1, DXT5):
        return Image(t["m_Name"], w, h, fmt, data, True)
    return Image(t["m_Name"], w, h, RGBA32, _to_rgba8(data, w, h, fmt), False)


def level_at_most(t, max_side):
    """The biggest mip level whose sides are <= max_side (level 0 if the texture has no mips)."""
    w, h, fmt = t["m_Width"], t["m_Height"], t["m_TextureFormat"]
    data = t["image data"]
    if max(w, h) <= max_side or not t.get("m_MipMap"):
        return level0(t)
    off = 0
    while max(w, h) > max_side and (w > 1 or h > 1):
        off += level0_size(w, h, fmt)
        w, h = max(1, w // 2), max(1, h // 2)
    n = level0_size(w, h, fmt)
    if off + n > len(data):
        return level0(t)
    part = data[off:off + n]
    if fmt in (DXT1, DXT5):
        return Image(t["m_Name"], w, h, fmt, part, True)
    return Image(t["m_Name"], w, h, RGBA32, _to_rgba8(part, w, h, fmt), False)


def dxt_levels(t, max_side):
    """For DXT textures: [bytes of each mip level], starting at the biggest level whose sides
    are <= max_side, down to the smallest the file has (the GPU takes them as they are)."""
    w, h, fmt = t["m_Width"], t["m_Height"], t["m_TextureFormat"]
    if fmt not in (DXT1, DXT5):
        raise TextureError("not a DXT texture")
    data = t["image data"]
    off, out, first = 0, [], None
    # Unity 5.0 has no mip count, only m_MipMap: the chain goes down to 1x1 as far as the data goes
    mips = bool(t.get("m_MipMap"))
    while True:
        n = level0_size(w, h, fmt)
        if off + n > len(data):
            break
        if max(w, h) <= max_side:
            if first is None:
                first = (w, h)
            out.append(data[off:off + n])
        off += n
        if not mips or (w == 1 and h == 1):
            break
        w, h = max(1, w // 2), max(1, h // 2)
    if not out:
        raise TextureError(f"{t['m_Name']}: no mip level fits")
    return first, out


def dxt_has_alpha(data, fmt):
    """True if a DXT level has see-through texels (DXT1 punch-through, DXT5 alpha < 250)."""
    if fmt == DXT5:
        for p in range(0, len(data) - 15, 16):
            a0, a1 = data[p], data[p + 1]
            if a0 >= 250 and a1 >= 250:
                continue                              # every palette entry is >= 250 (or 255)
            if a0 > a1:
                pal = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
            else:
                pal = [a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
            bits = int.from_bytes(data[p + 2:p + 8], "little")
            if any(pal[(bits >> (3 * i)) & 7] < 250 for i in range(16)):
                return True
        return False
    for p in range(0, len(data) - 7, 8):
        c0 = data[p] | (data[p + 1] << 8)
        c1 = data[p + 2] | (data[p + 3] << 8)
        if c0 <= c1:
            idx = data[p + 4] | (data[p + 5] << 8) | (data[p + 6] << 16) | (data[p + 7] << 24)
            if any(((idx >> (2 * i)) & 3) == 3 for i in range(16)):
                return True
    return False


def to_rgba(img):
    """RGBA8 bytes of an Image (decodes DXT)."""
    if not img.compressed:
        return img.data
    return decode_dxt(img.data, img.width, img.height, img.format == DXT5)


# ---------------------------------------------------------------------------- uncompressed

def _to_rgba8(d, w, h, fmt):
    n = w * h
    if fmt == RGBA32:
        return bytes(d)
    out = bytearray(4 * n)
    if fmt == ARGB32:
        out[0::4], out[1::4], out[2::4], out[3::4] = d[1::4], d[2::4], d[3::4], d[0::4]
    elif fmt == BGRA32:
        out[0::4], out[1::4], out[2::4], out[3::4] = d[2::4], d[1::4], d[0::4], d[3::4]
    elif fmt == RGB24:
        out[0::4], out[1::4], out[2::4] = d[0::3], d[1::3], d[2::3]
        out[3::4] = b"\xff" * n
    elif fmt == ALPHA8:
        out[3::4] = d
    elif fmt == RGB565:
        for i, (v,) in enumerate(struct.iter_unpack("<H", d)):
            r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
            out[4 * i:4 * i + 4] = bytes((r * 255 // 31, g * 255 // 63, b * 255 // 31, 255))   # as PIL expands it
    elif fmt in (ARGB4444, RGBA4444):
        for i, (v,) in enumerate(struct.iter_unpack("<H", d)):
            n3, n2, n1, n0 = (v >> 12) & 15, (v >> 8) & 15, (v >> 4) & 15, v & 15
            a, r, g, b = (n3, n2, n1, n0) if fmt == ARGB4444 else (n0, n3, n2, n1)
            out[4 * i:4 * i + 4] = bytes((r * 17, g * 17, b * 17, a * 17))
    else:
        raise TextureError(f"texture format {fmt} is not supported")
    return bytes(out)


# ---------------------------------------------------------------------------- DXT (BC1 / BC3)

def _565(c):
    r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
    return (r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)


def decode_dxt(data, w, h, dxt5):
    out = bytearray(4 * w * h)
    bw, bh = max(1, (w + 3) // 4), max(1, (h + 3) // 4)
    bsize = 16 if dxt5 else 8
    p = 0
    for by in range(bh):
        for bx in range(bw):
            alpha = None
            if dxt5:
                a0, a1 = data[p], data[p + 1]
                bits = int.from_bytes(data[p + 2:p + 8], "little")
                if a0 > a1:
                    pal = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
                else:
                    pal = [a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
                alpha = [pal[(bits >> (3 * i)) & 7] for i in range(16)]
                q = p + 8
            else:
                q = p
            c0, c1 = data[q] | (data[q + 1] << 8), data[q + 2] | (data[q + 3] << 8)
            r0, g0, b0 = _565(c0)
            r1, g1, b1 = _565(c1)
            if c0 > c1 or dxt5:
                cols = ((r0, g0, b0, 255), (r1, g1, b1, 255),
                        ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255),
                        ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255))
            else:
                cols = ((r0, g0, b0, 255), (r1, g1, b1, 255),
                        ((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255), (0, 0, 0, 0))
            idx = data[q + 4] | (data[q + 5] << 8) | (data[q + 6] << 16) | (data[q + 7] << 24)
            for i in range(16):
                x, y = bx * 4 + (i & 3), by * 4 + (i >> 2)
                if x < w and y < h:
                    c = cols[(idx >> (2 * i)) & 3]
                    o = 4 * (y * w + x)
                    out[o:o + 3] = bytes(c[:3])
                    out[o + 3] = alpha[i] if alpha is not None else c[3]
            p += bsize
    return bytes(out)
