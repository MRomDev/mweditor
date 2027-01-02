"""4x4 matrix helpers in plain Python (row-major nested lists, like corris_vin's scene.json).

No numpy: a scene has a few hundred objects, so per-object math in Python costs nothing;
vertex data never passes through Python, it goes to the GPU as raw bytes.
"""
import math

IDENTITY = ((1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0))
# Unity is left-handed (Y up): mirroring X gives the right-handed space OpenGL uses
MIRROR_X = ((-1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0))


def mul(a, b):
    """a @ b for 4x4 matrices."""
    return tuple(tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] + a[i][3] * b[3][j]
                       for j in range(4)) for i in range(4))


def point(m, p):
    """m @ (x, y, z, 1) -> (x, y, z)."""
    x, y, z = p
    return tuple(m[i][0] * x + m[i][1] * y + m[i][2] * z + m[i][3] for i in range(3))


def translation(m):
    return (m[0][3], m[1][3], m[2][3])


def translate(x, y, z):
    return ((1.0, 0.0, 0.0, x), (0.0, 1.0, 0.0, y), (0.0, 0.0, 1.0, z), (0.0, 0.0, 0.0, 1.0))


def scale(s):
    return ((s, 0.0, 0.0, 0.0), (0.0, s, 0.0, 0.0), (0.0, 0.0, s, 0.0), (0.0, 0.0, 0.0, 1.0))


def flat(m):
    """Row-major 16 floats (what QMatrix4x4(*flat) takes)."""
    return [float(v) for r in m for v in r]


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    ln = math.sqrt(dot(a, a)) or 1.0
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def look_at(eye, target, up=(0.0, 1.0, 0.0)):
    f = norm(sub(target, eye))
    s = cross(f, up)
    if dot(s, s) < 1e-18:
        s = cross(f, (0.0, 0.0, 1.0))
    s = norm(s)
    u = cross(s, f)
    return ((s[0], s[1], s[2], -dot(s, eye)), (u[0], u[1], u[2], -dot(u, eye)),
            (-f[0], -f[1], -f[2], dot(f, eye)), (0.0, 0.0, 0.0, 1.0))


def perspective(fovy_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fovy_deg) / 2)
    return ((f / aspect, 0.0, 0.0, 0.0), (0.0, f, 0.0, 0.0),
            (0.0, 0.0, (far + near) / (near - far), 2 * far * near / (near - far)),
            (0.0, 0.0, -1.0, 0.0))


def bbox_corners(lo, hi):
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
