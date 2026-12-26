"""World map for the map views (Map, Item Cleaner).

Scene coordinates are always the pixels of the built-in map (map_mwc.webp, 2 px/m), so
markers and the game <-> map conversion do not depend on which map image is shown.

A *map provider* supplies the picture. The built-in one cuts map_mwc.webp into tiles in
memory; plugins can register better ones (e.g. the HD map plugin: a tile pyramid on disk).
Pictures are drawn by TiledMapItem: it picks the zoom level that matches the view, loads
tiles in background threads and shows a coarser tile until the sharp one is ready.

Map projection (shared by every map image, see map_mwc.json):
    u = x ;  v = z*cos(tilt) + y*sin(tilt)
    px = (u - origin_x) * ppm ;  py = (v_top - v) * ppm * stretch
"""

import json
import math
import os
import threading
from collections import OrderedDict, deque

from PyQt5.QtCore import QObject, QRectF, QRunnable, QThreadPool, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt5.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem

from utils import resource_path

BUILTIN_IMAGE = "map_mwc.webp"
BUILTIN_META = "map_mwc.json"
TILE = 1024

# Used if map_mwc.json is missing (values of the shipped map).
_FALLBACK_META = {
    "width": 10600, "height": 9229, "ppm": 2.0,
    "geometry": {"origin_x": -2300.0, "v_top": 2700.487, "tilt_deg": 3,
                 "cos": 0.9986295347545738, "sin": 0.05233595624294383,
                 "stretch": 1.0013723714106464},
}


class MapGeometry:
    """Game world (x, y, z) <-> map pixels for one image resolution."""

    def __init__(self, geometry, ppm):
        self.ppm = float(ppm)
        self.origin_x = float(geometry["origin_x"])
        self.v_top = float(geometry["v_top"])
        self.cos = float(geometry.get("cos", 1.0))
        self.sin = float(geometry.get("sin", 0.0))
        self.stretch = float(geometry.get("stretch", 1.0))

    def real_to_pixel(self, x, z, y=0.0):
        px = (x - self.origin_x) * self.ppm
        py = (self.v_top - (z * self.cos + y * self.sin)) * self.ppm * self.stretch
        return px, py

    def pixel_to_real(self, px, py, y=0.0):
        """Inverse; the height of the clicked ground is unknown, so y defaults to 0
        (with the 3 degree tilt that is off by at most ~1 m)."""
        x = px / self.ppm + self.origin_x
        v = self.v_top - py / (self.ppm * self.stretch)
        z = (v - y * self.sin) / self.cos
        return x, z

    def same_projection(self, other, tol=1e-3):
        return (abs(self.origin_x - other.origin_x) < tol and abs(self.v_top - other.v_top) < tol
                and abs(self.cos - other.cos) < 1e-6 and abs(self.stretch - other.stretch) < 1e-6)


def _builtin_meta():
    try:
        with open(resource_path(BUILTIN_META), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return _FALLBACK_META


_scene_geometry = None


def scene_geometry():
    """Projection of scene coordinates (= built-in map pixels)."""
    global _scene_geometry
    if _scene_geometry is None:
        m = _builtin_meta()
        _scene_geometry = MapGeometry(m["geometry"], m["ppm"])
    return _scene_geometry


def scene_size():
    m = _builtin_meta()
    return float(m["width"]), float(m["height"])


# --------------------------------------------------------------------------------------
# Tile sources
# --------------------------------------------------------------------------------------
class TileSource:
    """levels: list of dicts {ppm, width, height, cols, rows}; level 0 is the sharpest."""
    name = "map"
    levels = []
    tile_size = TILE

    def load(self, level, row, col):
        """Return a QImage for one tile (called from worker threads)."""
        raise NotImplementedError


class FileTileSource(TileSource):
    """Tile pyramid on disk: <dir>/manifest.json + tiles/<level>/<row>_<col>.<format>."""

    def __init__(self, directory, name="HD map"):
        self.dir = directory
        self.name = name
        with open(os.path.join(directory, "manifest.json"), "r", encoding="utf-8") as f:
            self.manifest = json.load(f)
        self.levels = self.manifest["levels"]
        self.tile_size = int(self.manifest.get("tile_size", TILE))
        self.ext = self.manifest.get("format", "webp")
        self.geometry = MapGeometry(self.manifest["geometry"], self.levels[0]["ppm"])

    def load(self, level, row, col):
        return QImage(os.path.join(self.dir, "tiles", str(level), f"{row}_{col}.{self.ext}"))


class ImageTileSource(TileSource):
    """One big image (the built-in map), cut into tiles in memory with a pyramid."""

    def __init__(self, path, ppm, name="Built-in map"):
        self.name = name
        img = QImage(path)
        if img.isNull():
            raise IOError(f"cannot load {path}")
        img = img.convertToFormat(QImage.Format_RGB888)   # 3 bytes/px instead of 4
        self.images = [img]
        while max(img.width(), img.height()) > TILE:
            img = img.scaled((img.width() + 1) // 2, (img.height() + 1) // 2,
                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self.images.append(img)
        self.levels = []
        for i, im in enumerate(self.images):
            self.levels.append({"ppm": ppm / (2 ** i), "width": im.width(), "height": im.height(),
                                "cols": math.ceil(im.width() / TILE),
                                "rows": math.ceil(im.height() / TILE)})

    def load(self, level, row, col):
        im = self.images[level]
        return im.copy(col * TILE, row * TILE,
                       min(TILE, im.width() - col * TILE), min(TILE, im.height() - row * TILE))


# --------------------------------------------------------------------------------------
# Background loading (newest request first, so fast zooming does not queue up)
# --------------------------------------------------------------------------------------
class _Signals(QObject):
    loaded = pyqtSignal(object, int, int, int, QImage)   # source, level, row, col, image


class _Loader:
    def __init__(self):
        self.signals = _Signals()
        self.lock = threading.Lock()
        self.queue = deque()
        self.pool = QThreadPool()
        self.pool.setMaxThreadCount(max(2, min(6, (os.cpu_count() or 4) - 1)))

    def request(self, source, key):
        with self.lock:
            self.queue.append((source, key))
        self.pool.start(_LoadJob(self))

    def next(self):
        with self.lock:
            return self.queue.pop() if self.queue else None


class _LoadJob(QRunnable):
    def __init__(self, loader):
        super().__init__()
        self.loader = loader

    def run(self):
        job = self.loader.next()
        if job is None:
            return
        source, (level, row, col) = job
        try:
            img = source.load(level, row, col)
        except Exception:
            img = QImage()
        self.loader.signals.loaded.emit(source, level, row, col, img)


_loader = None


def _get_loader():
    global _loader
    if _loader is None:
        _loader = _Loader()
    return _loader


# --------------------------------------------------------------------------------------
# The map item
# --------------------------------------------------------------------------------------
class TiledMapItem(QGraphicsItem):
    """Draws a TileSource in scene coordinates (built-in map pixels)."""

    CACHE_BYTES = 256 * 1024 * 1024

    def __init__(self, source, scene_ppm, scene_rect):
        super().__init__()
        self.source = source
        self.scene_ppm = scene_ppm
        self.rect = scene_rect
        self.cache = OrderedDict()          # (level,row,col) -> QPixmap
        self.cache_bytes = 0
        self.pending = set()
        self.setFlag(QGraphicsItem.ItemUsesExtendedStyleOption)
        self.setZValue(-100)
        self.setCacheMode(QGraphicsItem.NoCache)
        self._loader = _get_loader()
        self._loader.signals.loaded.connect(self._on_loaded)
        # the coarsest level is one or a few tiles: always have it as a fallback
        top = len(source.levels) - 1
        for r in range(source.levels[top]["rows"]):
            for c in range(source.levels[top]["cols"]):
                self._request((top, r, c))

    def boundingRect(self):
        return self.rect

    # scene units per pixel of a level
    def _scale(self, level):
        return self.scene_ppm / self.source.levels[level]["ppm"]

    def _tile_rect(self, level, row, col):
        s, T = self._scale(level), self.source.tile_size
        lv = self.source.levels[level]
        w = min(T, lv["width"] - col * T)
        h = min(T, lv["height"] - row * T)
        return QRectF(col * T * s, row * T * s, w * s, h * s)

    def _request(self, key):
        if key in self.cache or key in self.pending:
            return
        self.pending.add(key)
        self._loader.request(self.source, key)

    def _on_loaded(self, source, level, row, col, img):
        if source is not self.source:
            return
        try:
            self.scene()                         # raises once Qt has deleted the item
        except RuntimeError:
            try:
                self._loader.signals.loaded.disconnect(self._on_loaded)
            except Exception:
                pass
            self.cache.clear()
            return
        key = (level, row, col)
        self.pending.discard(key)
        if img.isNull():
            return
        pm = QPixmap.fromImage(img)
        self.cache[key] = pm
        self.cache_bytes += pm.width() * pm.height() * 4
        top = len(self.source.levels) - 1
        while self.cache_bytes > self.CACHE_BYTES and len(self.cache) > 1:
            k, old = next(iter(self.cache.items()))
            if k[0] == top:                      # keep the fallback level
                self.cache.move_to_end(k)
                if all(kk[0] == top for kk in self.cache):
                    break
                continue
            self.cache.pop(k)
            self.cache_bytes -= old.width() * old.height() * 4
        self.update(self._tile_rect(level, row, col))

    def _pick_level(self, device_ppm):
        # coarsest level that is still at least as sharp as the screen
        best = 0
        for i, lv in enumerate(self.source.levels):
            if lv["ppm"] >= device_ppm * 0.9:
                best = i
        return best

    def paint(self, painter, option, widget=None):
        lod = QStyleOptionGraphicsItem.levelOfDetailFromTransform(painter.worldTransform())
        level = self._pick_level(self.scene_ppm * lod)
        exposed = option.exposedRect.intersected(self.rect)
        if exposed.isEmpty():
            return
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        pad = 0.6 / max(lod, 1e-6)              # hide hairline seams between tiles
        s, T = self._scale(level), self.source.tile_size
        lv = self.source.levels[level]
        c0 = max(0, int(exposed.left() / (T * s)))
        c1 = min(lv["cols"] - 1, int(exposed.right() / (T * s)))
        r0 = max(0, int(exposed.top() / (T * s)))
        r1 = min(lv["rows"] - 1, int(exposed.bottom() / (T * s)))
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                key = (level, r, c)
                rect = self._tile_rect(level, r, c)
                pm = self.cache.get(key)
                if pm is not None:
                    self.cache.move_to_end(key)
                    painter.drawPixmap(rect.adjusted(0, 0, pad, pad), pm, QRectF(pm.rect()))
                    continue
                self._request(key)
                self._draw_fallback(painter, rect, level, pad)

    def _draw_fallback(self, painter, rect, level, pad):
        """Draw the area of a missing tile from the nearest coarser cached tile."""
        T = self.source.tile_size
        for lvl in range(level + 1, len(self.source.levels)):
            s = self._scale(lvl)
            cx = rect.center().x() / (T * s)
            cy = rect.center().y() / (T * s)
            key = (lvl, int(cy), int(cx))
            pm = self.cache.get(key)
            if pm is None:
                continue
            trect = self._tile_rect(*key)
            src = QRectF((rect.left() - trect.left()) / s, (rect.top() - trect.top()) / s,
                         rect.width() / s, rect.height() / s)
            painter.drawPixmap(rect.adjusted(0, 0, pad, pad), pm, src)
            return


# --------------------------------------------------------------------------------------
# Providers
# --------------------------------------------------------------------------------------
class MapProvider:
    """Something that can put a map picture into a scene."""
    name = "map"

    def available(self):
        return True

    def create_item(self, scene_ppm, scene_rect):
        raise NotImplementedError


class TiledMapProvider(MapProvider):
    """source_factory() -> TileSource; created on first use. If the source has a
    `geometry` it must use the same projection as the built-in map."""

    def __init__(self, source_factory, name):
        self._factory = source_factory
        self._source = None
        self.name = name

    def source(self):
        if self._source is None:
            self._source = self._factory()
        return self._source

    def create_item(self, scene_ppm, scene_rect):
        src = self.source()
        geo = getattr(src, "geometry", None)
        if geo is not None and not geo.same_projection(scene_geometry()):
            raise ValueError("map projection differs from the built-in map")
        return TiledMapItem(src, scene_ppm, scene_rect)


def _builtin_source():
    m = _builtin_meta()
    return ImageTileSource(resource_path(BUILTIN_IMAGE), float(m["ppm"]))


BUILTIN_PROVIDER = TiledMapProvider(_builtin_source, "Built-in map (2 px/m)")
_providers = []       # (priority, provider)


def register_map_provider(provider, priority=10):
    _providers.append((priority, provider))
    _providers.sort(key=lambda p: -p[0])


def active_provider():
    for _, p in _providers:
        try:
            if p.available():
                return p
        except Exception:
            pass
    return BUILTIN_PROVIDER


# --------------------------------------------------------------------------------------
# Map views: zoom limits
# --------------------------------------------------------------------------------------
MAX_SCREEN_PPM = 48.0          # closest zoom: screen pixels per metre (the HD map has 8)
OUTSIDE_COLOR = "#26282b"      # what is shown around the map instead of white


def setup_map_view(view):
    """Dark background around the map (no white borders)."""
    view.setBackgroundBrush(QColor(OUTSIDE_COLOR))


def _zoom_limits(view):
    r, vp = view.sceneRect(), view.viewport().rect()
    if r.width() <= 0 or r.height() <= 0 or vp.width() <= 0 or vp.height() <= 0:
        return None
    lo = min(vp.width() / r.width(), vp.height() / r.height())   # the whole map fits the view
    hi = MAX_SCREEN_PPM / scene_geometry().ppm
    return lo, max(lo, hi)


def zoom_map_view(view, factor):
    """Scale a map view by factor, but never further out than the whole map in the view
    and never closer than MAX_SCREEN_PPM."""
    limits = _zoom_limits(view)
    cur = view.transform().m11()
    if not limits or cur <= 0:
        view.scale(factor, factor)
        return
    target = min(max(cur * factor, limits[0]), limits[1])
    if abs(target - cur) > cur * 1e-6:
        view.scale(target / cur, target / cur)


def clamp_map_view(view):
    """Bring the zoom back inside the limits (after the view was resized)."""
    zoom_map_view(view, 1.0)


def install_map(scene):
    """Add the current map picture to a QGraphicsScene.
    Returns (MapGeometry of the scene, map item or None, error text or None)."""
    geo = scene_geometry()
    w, h = scene_size()
    rect = QRectF(0, 0, w, h)
    scene.setSceneRect(rect)
    for provider in (active_provider(), BUILTIN_PROVIDER):
        try:
            item = provider.create_item(geo.ppm, rect)
            scene.addItem(item)
            return geo, item, None
        except Exception as e:
            err = f"{provider.name}: {e}"
    return geo, None, err
