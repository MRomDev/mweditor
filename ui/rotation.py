"""Quaternion <-> Euler angles the way Unity does it (the game is a Unity game).

Unity's Quaternion.Euler(x, y, z) rotates z degrees around Z, then x around X, then y
around Y:  q = Qy * Qx * Qz.  euler_from_quat() is the inverse (same as
Quaternion.eulerAngles, angles in 0..360).
"""

import math


def _mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def quat_from_euler(x, y, z):
    """Degrees -> (x, y, z, w)."""
    hx, hy, hz = (math.radians(v) / 2 for v in (x, y, z))
    qx = (math.sin(hx), 0.0, 0.0, math.cos(hx))
    qy = (0.0, math.sin(hy), 0.0, math.cos(hy))
    qz = (0.0, 0.0, math.sin(hz), math.cos(hz))
    return _mul(_mul(qy, qx), qz)


def euler_from_quat(qx, qy, qz, qw):
    """(x, y, z, w) -> degrees (x, y, z), each in 0..360 like Unity."""
    n = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw) or 1.0
    qx, qy, qz, qw = qx / n, qy / n, qz / n, qw / n
    # rotation matrix elements needed for R = Ry * Rx * Rz
    m12 = 2 * (qy * qz - qx * qw)
    sx = max(-1.0, min(1.0, -m12))
    x = math.asin(sx)
    if abs(sx) < 0.9999999999:
        m02 = 2 * (qx * qz + qy * qw)
        m22 = 1 - 2 * (qx * qx + qy * qy)
        m10 = 2 * (qx * qy + qz * qw)
        m11 = 1 - 2 * (qx * qx + qz * qz)
        y = math.atan2(m02, m22)
        z = math.atan2(m10, m11)
    else:
        # pitch exactly +-90 deg: only y -+ z is defined; put it all into y (z = 0).
        # With cos(x) = 0: R00 = cos(y -+ z), R20 = -sin(y -+ z)
        m00 = 1 - 2 * (qy * qy + qz * qz)
        m20 = 2 * (qx * qz - qy * qw)
        y = math.atan2(-m20, m00)
        z = 0.0
    out = []
    for a in (x, y, z):
        d = math.degrees(a) % 360.0
        out.append(0.0 if d > 359.9995 else d)     # -0.0000001 deg shows as 0, not 360
    return tuple(out)
