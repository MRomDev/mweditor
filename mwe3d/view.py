"""mwe3d widgets: View (interactive QOpenGLWidget) and render_image (offscreen, no window)."""
import collections
import math
import time

from PyQt5 import QtCore, QtGui, QtWidgets

from .renderer import Camera, Renderer, Scene


def surface_format(samples=8):
    fmt = QtGui.QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QtGui.QSurfaceFormat.CoreProfile)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(samples)
    fmt.setSwapInterval(0)       # no vsync cap: the stats show what the engine can do
    return fmt


class View(QtWidgets.QOpenGLWidget):
    """Orbit (left drag), pan (middle or Shift+left), zoom (wheel / right drag),
    click: clicked(obj, global pos); double-click: picked(obj) and the camera centres on it.
    F3: debug statistics.
    Draws only when something changes, unless continuous (benchmark / spin)."""
    max_fps = 60             # redraws per second at most, for every view (MWE: Options > 3D)
    picked = QtCore.pyqtSignal(object)
    clicked = QtCore.pyqtSignal(object, QtCore.QPoint)     # single click (no drag): obj or None, global pos

    def __init__(self, scene=None, parent=None):
        super().__init__(parent)
        self.setFormat(surface_format())
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.scene = scene or Scene()
        self.camera = Camera()
        self.renderer = Renderer()
        self._last, self._mode = None, None
        self.frame_ms = 0.0
        self._frames = collections.deque(maxlen=5000)
        self.spin = 0.0                      # degrees per second while continuous
        self.free_orbit = False              # True: no pitch limit (turn over the top / underneath)
        self._cont = QtCore.QTimer(self, interval=0)        # update() keeps it to max_fps
        self._cont.setTimerType(QtCore.Qt.PreciseTimer)
        self._cont.timeout.connect(self._tick)
        self._t_tick = None
        self._stats = QtWidgets.QLabel(self)
        self._stats.setStyleSheet("QLabel { background: rgba(0,0,0,165); color: #e8e8e8; padding: 6px;"
                                  " font-family: Consolas, monospace; font-size: 9pt; }")
        self._stats.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self._stats.move(8, 8)
        self._stats.hide()
        self._stats_timer = QtCore.QTimer(self, interval=250)
        self._stats_timer.timeout.connect(self._show_stats)
        self._t_paint = 0.0
        self._pending = QtCore.QTimer(self, singleShot=True)
        self._pending.setTimerType(QtCore.Qt.PreciseTimer)   # Windows' coarse timers tick every ~16 ms
        self._pending.timeout.connect(self._redraw)

    # ---------------------------------------------------------------- frame rate cap
    def update(self):
        """Redraw, at most max_fps times a second (a drag asks far more often than that)."""
        if self._pending.isActive():
            return
        wait = self._t_paint + 1.0 / max(1, self.max_fps) - time.perf_counter()
        if wait > 0.002:                     # a frame due within 2 ms is drawn now
            self._pending.start(int(wait * 1000) + 1)
        else:
            self._redraw()

    def _redraw(self):
        super().update()

    # ---------------------------------------------------------------- GL
    def initializeGL(self):
        self.renderer.init_gl()
        self.context().aboutToBeDestroyed.connect(self._free)

    def _free(self):
        self.makeCurrent()
        self.renderer.release()
        self.doneCurrent()

    def _size(self):
        dpr = self.devicePixelRatioF()
        return max(1, int(self.width() * dpr)), max(1, int(self.height() * dpr)), dpr

    def paintGL(self):
        self._t_paint = time.perf_counter()
        w, h, _ = self._size()
        self.renderer.paint(self.scene, self.camera, w, h)
        self.frame_ms = self.renderer.stats.get("cpu ms", 0.0)
        self._frames.append(time.perf_counter())

    def fps(self):
        """Frames actually drawn during the last second."""
        now = time.perf_counter()
        return sum(1 for t in self._frames if now - t <= 1.0)

    def frame_all(self, objs=None):
        self.camera.frame(*self.scene.bounds(objs))
        self.update()

    def pick(self, x, y):
        w, h, dpr = self._size()
        self.makeCurrent()
        hit = self.renderer.pick(self.scene, self.camera, w, h, x * dpr, y * dpr)
        self.doneCurrent()
        return hit

    # ---------------------------------------------------------------- continuous / stats
    def set_continuous(self, on, spin=None):
        """Redraw as fast as possible (and turn the camera by spin deg/s): for benchmarks."""
        if spin is not None:
            self.spin = spin
        self._t_tick = None
        self._cont.setInterval(max(1, int(1000 / max(1, self.max_fps))))   # no busy loop under the cap
        self._cont.start() if on else self._cont.stop()

    def _tick(self):
        now = time.perf_counter()
        if self._t_tick is not None and self.spin:
            self.camera.yaw += self.spin * (now - self._t_tick)
        self._t_tick = now
        self.update()

    def set_stats_visible(self, on):
        self._stats.setVisible(on)
        self._stats_timer.start() if on else self._stats_timer.stop()
        if on:
            self._show_stats()

    def stats_text(self):
        s, r = self.renderer.stats, self.renderer
        if not s:
            return "no frame yet"
        gpu = f"{s['gpu ms']:.2f}" if s.get("gpu ms") is not None else "n/a"
        mode = "continuous" if self._cont.isActive() else "on change"
        return "\n".join((
            f"mwe3d  {r.gl_info}  ({mode})",
            (f"FPS         {self.fps():>7}" if self._cont.isActive() else
             f"frames/s    {self.fps():>7}   (draws only on change)")
            + f"   limit ~{1000 / max(s['cpu ms'], 0.01):.0f} by CPU",
            f"CPU frame   {s['cpu ms']:>7.2f} ms",
            f"GPU frame   {gpu:>7} ms",
            f"draw calls  {s['draw calls']:>7}",
            f"batches     {s['batches']:>7}",
            f"instances   {s['instances']:>7}",
            f"triangles   {s['triangles']:>7,}",
            f"vertices    {s['vertices']:>7,}",
            f"objects     {s['shown']:>7} shown of {s['objects']}",
            f"markers     {s['markers']:>7}   floor {s.get('floor', '-')}",
            f"meshes      {s['meshes']:>7}   textures {s['textures']}",
            f"GPU memory  {s['gpu MB']:>7.1f} MB",
            f"rebuilds    {s['rebuilds']:>7}   last {s['rebuild ms']:.1f} ms",
        ))

    def _show_stats(self):
        self._stats.setText(self.stats_text())
        self._stats.adjustSize()

    def keyPressEvent(self, e):
        if e.key() == QtCore.Qt.Key_F3:
            self.set_stats_visible(not self._stats.isVisible())
        else:
            super().keyPressEvent(e)

    # ---------------------------------------------------------------- mouse
    def mousePressEvent(self, e):
        self._last = self._down = e.pos()
        b, mods = e.button(), e.modifiers()
        if b == QtCore.Qt.MiddleButton or (b == QtCore.Qt.LeftButton and mods & QtCore.Qt.ShiftModifier):
            self._mode = "pan"
        elif b == QtCore.Qt.LeftButton:
            self._mode = "orbit"
        elif b == QtCore.Qt.RightButton:
            self._mode = "zoom"

    def mouseMoveEvent(self, e):
        if self._last is None or self._mode is None:
            return
        dx, dy = e.x() - self._last.x(), e.y() - self._last.y()
        self._last = e.pos()
        c = self.camera
        if self._mode == "orbit":
            upside_down = math.cos(math.radians(c.pitch)) < 0
            c.yaw += dx * 0.4 if upside_down else -dx * 0.4     # drag follows the mouse either way up
            if self.free_orbit:                                  # all the way round (a part on its own)
                c.pitch = (c.pitch + dy * 0.4 + 180.0) % 360.0 - 180.0
            else:                                                # a car stays above its floor
                c.pitch = max(-89.0, min(89.0, c.pitch + dy * 0.4))
        elif self._mode == "pan":
            _, r, u = c.basis()
            k = 2 * c.dist * math.tan(math.radians(c.fov) / 2) / max(self.height(), 1)
            c.target = tuple(c.target[i] - r[i] * dx * k + u[i] * dy * k for i in range(3))
        else:
            c.dist = max(0.05, c.dist * (1.01 ** dy))
        self.update()

    def mouseReleaseEvent(self, e):
        down, self._last, self._mode = getattr(self, "_down", None), None, None
        if e.button() == QtCore.Qt.LeftButton and down is not None and \
                (e.pos() - down).manhattanLength() <= 3 and self.receivers(self.clicked):
            self.clicked.emit(self.pick(e.x(), e.y()), e.globalPos())

    def wheelEvent(self, e):
        self.camera.dist = max(0.05, self.camera.dist * 0.88 ** (e.angleDelta().y() / 120.0))
        self.update()

    def mouseDoubleClickEvent(self, e):
        if e.button() != QtCore.Qt.LeftButton:
            return
        hit = self.pick(e.x(), e.y())
        if hit is not None:
            self.camera.target = getattr(hit, "center", None) or hit.pos
            self.update()
        self.picked.emit(hit)


def render_image(scene, camera, w, h, samples=8):
    """QImage of the scene, without a window (previews, thumbnails, exports)."""
    surf = QtGui.QOffscreenSurface()
    surf.setFormat(surface_format(0))
    surf.create()
    ctx = QtGui.QOpenGLContext()
    ctx.setFormat(surface_format(0))
    if not ctx.create() or not ctx.makeCurrent(surf):
        raise RuntimeError("mwe3d: no OpenGL 3.3 context")
    try:
        fmt = QtGui.QOpenGLFramebufferObjectFormat()
        fmt.setAttachment(QtGui.QOpenGLFramebufferObject.Depth)
        fmt.setSamples(samples)
        ms = QtGui.QOpenGLFramebufferObject(w, h, fmt)
        ms.bind()
        r = Renderer()
        r.paint(scene, camera, w, h)
        ms.release()
        out = QtGui.QOpenGLFramebufferObject(w, h)
        QtGui.QOpenGLFramebufferObject.blitFramebuffer(out, ms)
        img = out.toImage()
        r.release()
        return img
    finally:
        ctx.doneCurrent()
