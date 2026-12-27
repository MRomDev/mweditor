"""Small map window with one point: opened by the [Map] button of the entries table."""

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QBrush, QColor, QPen
from PyQt5.QtWidgets import QDialog, QGraphicsScene, QLabel, QVBoxLayout

from ..world_map import install_map
from .map_dialog import MapGraphicsView

START_ZOOM = 6          # times the whole-map view


class MiniMapDialog(QDialog):
    def __init__(self, title, pos, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Map - {title}")
        self.resize(560, 480)
        x, y, z = pos
        self.scene = QGraphicsScene(self)
        self.view = MapGraphicsView()
        self.view.setScene(self.scene)
        geo, _item, error = install_map(self.scene)
        if error:
            self.scene.addText(f"Failed to load the map: {error}")
        self._px, self._py = geo.real_to_pixel(x, z, y)

        # marker: a ring that keeps its size on screen, with a dot in the middle
        r = 9
        ring = self.scene.addEllipse(-r, -r, 2 * r, 2 * r, QPen(QColor("#ffffff"), 2),
                                     QBrush(QColor(220, 60, 61, 200)))
        ring.setFlag(ring.ItemIgnoresTransformations, True)
        ring.setPos(self._px, self._py)
        ring.setZValue(10)
        ring.setToolTip(f"{title}\nX {x:.1f}  Y {y:.1f}  Z {z:.1f}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)
        label = QLabel(f"  X {x:.1f}   Y {y:.1f}   Z {z:.1f}   (wheel: zoom, drag: move)")
        label.setStyleSheet("padding: 4px;")
        lay.addWidget(label)
        self._fitted = False

    def showEvent(self, event):
        super().showEvent(event)
        if not self._fitted:
            self._fitted = True
            QTimer.singleShot(0, self._focus)      # after the layout has sized the view

    def _focus(self):
        self.view.resetTransform()
        self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
        self.view.scale(START_ZOOM, START_ZOOM)
        self.view.centerOn(self._px, self._py)
