"""The few raw OpenGL calls Qt's classes do not wrap, through ctypes (no PyOpenGL).

Windows: the OpenGL 1.1 entry points in opengl32.dll dispatch to the current context's driver,
which is all these are. Shaders, buffers, VAOs, textures and FBOs go through PyQt5's QOpenGL*.
"""
import ctypes
import sys

GL_DEPTH_BUFFER_BIT = 0x0100
GL_COLOR_BUFFER_BIT = 0x4000
GL_TRIANGLES = 0x0004
GL_LEQUAL = 0x0203
GL_GREATER = 0x0204
GL_ALWAYS = 0x0207
GL_SRC_ALPHA = 0x0302
GL_ONE_MINUS_SRC_ALPHA = 0x0303
GL_ONE = 1
GL_CULL_FACE = 0x0B44
GL_DEPTH_TEST = 0x0B71
GL_BLEND = 0x0BE2
GL_UNSIGNED_INT = 0x1405
GL_FLOAT = 0x1406
GL_MULTISAMPLE = 0x809D
GL_RGBA = 0x1908
GL_UNSIGNED_BYTE = 0x1401

if sys.platform == "win32":
    _lib = ctypes.WinDLL("opengl32")
else:                                        # not used by MWE, kept so the module imports
    import ctypes.util
    _lib = ctypes.CDLL(ctypes.util.find_library("GL") or "libGL.so.1")


def _f(name, res, *args):
    fn = getattr(_lib, name)
    fn.restype, fn.argtypes = res, list(args)
    return fn


_u, _i, _f32, _p = ctypes.c_uint, ctypes.c_int, ctypes.c_float, ctypes.c_void_p
glEnable = _f("glEnable", None, _u)
glDisable = _f("glDisable", None, _u)
glClear = _f("glClear", None, _u)
glClearColor = _f("glClearColor", None, _f32, _f32, _f32, _f32)
glViewport = _f("glViewport", None, _i, _i, _i, _i)
glDepthFunc = _f("glDepthFunc", None, _u)
glDepthMask = _f("glDepthMask", None, ctypes.c_ubyte)
glBlendFunc = _f("glBlendFunc", None, _u, _u)
glColorMask = _f("glColorMask", None, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte)
_glDrawElements = _f("glDrawElements", None, _u, _i, _u, _p)
glDrawArrays = _f("glDrawArrays", None, _u, _i, _i)
glReadPixels = _f("glReadPixels", None, _i, _i, _i, _i, _u, _u, _p)
glGetError = _f("glGetError", _u)


def draw_triangles(count, offset_bytes):
    """Indexed triangles from the bound VAO's element buffer (uint32 indices)."""
    _glDrawElements(GL_TRIANGLES, count, GL_UNSIGNED_INT, ctypes.c_void_p(offset_bytes))


def read_pixels(x, y, w, h):
    """RGBA bytes of a block of the bound framebuffer (rows from the bottom)."""
    buf = (ctypes.c_ubyte * (4 * w * h))()
    glReadPixels(x, y, w, h, GL_RGBA, GL_UNSIGNED_BYTE, buf)
    return bytes(buf)


def read_pixel(x, y):
    """RGBA bytes of one pixel of the bound framebuffer (y from the bottom)."""
    buf = (ctypes.c_ubyte * 4)()
    glReadPixels(x, y, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, buf)
    return bytes(buf)


# ---------------------------------------------------------------------------- GL 3.3 entry points
# not exported by opengl32.dll: asked from the current context (QOpenGLContext.getProcAddress)
GL_TIME_ELAPSED = 0x88BF
GL_QUERY_RESULT = 0x8866
GL_QUERY_RESULT_AVAILABLE = 0x8867

_FN = ctypes.WINFUNCTYPE if sys.platform == "win32" else ctypes.CFUNCTYPE
glVertexAttribDivisor = None
glDrawElementsInstanced = None
glGenQueries = glBeginQuery = glEndQuery = glGetQueryObjectiv = glGetQueryObjectui64v = None


def load(ctx):
    """Load the GL 3.3 functions through a current QOpenGLContext. Call once per process
    after a context is current (the pointers are the same for every context of one driver)."""
    global glVertexAttribDivisor, glDrawElementsInstanced, glGenQueries, glBeginQuery, glEndQuery
    global glGetQueryObjectiv, glGetQueryObjectui64v

    def proc(name, res, *args):
        p = ctx.getProcAddress(name.encode())
        if not p or not int(p):
            raise RuntimeError(f"mwe3d: OpenGL function {name} is missing (OpenGL 3.3 needed)")
        return _FN(res, *args)(int(p))

    glVertexAttribDivisor = proc("glVertexAttribDivisor", None, _u, _u)
    glDrawElementsInstanced = proc("glDrawElementsInstanced", None, _u, _i, _u, _p, _i)
    glGenQueries = proc("glGenQueries", None, _i, ctypes.POINTER(_u))
    glBeginQuery = proc("glBeginQuery", None, _u, _u)
    glEndQuery = proc("glEndQuery", None, _u)
    glGetQueryObjectiv = proc("glGetQueryObjectiv", None, _u, _u, ctypes.POINTER(_i))
    glGetQueryObjectui64v = proc("glGetQueryObjectui64v", None, _u, _u, ctypes.POINTER(ctypes.c_uint64))


def draw_instanced(count, offset_bytes, instances):
    glDrawElementsInstanced(GL_TRIANGLES, count, GL_UNSIGNED_INT, ctypes.c_void_p(offset_bytes), instances)


class GpuTimer:
    """GPU time of a frame, read a few frames later so the CPU never waits for the GPU."""

    def __init__(self, n=4):
        ids = (_u * n)()
        glGenQueries(n, ids)
        self.ids, self.i, self.started, self.ms = list(ids), 0, set(), 0.0

    def begin(self):
        glBeginQuery(GL_TIME_ELAPSED, self.ids[self.i])

    def end(self):
        glEndQuery(GL_TIME_ELAPSED)
        self.started.add(self.ids[self.i])
        self.i = (self.i + 1) % len(self.ids)
        q = self.ids[self.i]                      # the oldest query: most likely finished
        if q in self.started:
            ok = _i(0)
            glGetQueryObjectiv(q, GL_QUERY_RESULT_AVAILABLE, ctypes.byref(ok))
            if ok.value:
                ns = ctypes.c_uint64(0)
                glGetQueryObjectui64v(q, GL_QUERY_RESULT, ctypes.byref(ns))
                self.ms = ns.value / 1e6
                self.started.discard(q)
