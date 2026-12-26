import configparser
import math
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, 
                             QGraphicsEllipseItem, QWidget, QTreeWidget, QTreeWidgetItem,
                             QCheckBox, QPushButton, QSplitter, QMenu, QGraphicsItem, QToolTip)
from PyQt5.QtCore import Qt, pyqtSignal, QPointF, QRectF
from PyQt5.QtGui import QPixmap, QPen, QBrush, QColor, QWheelEvent, QTransform, QPainter, QCursor
from ..data_group import DataGroup
from ..config_manager import ConfigManager
from .teleport_dialog import TeleportDialog
from ..world_map import install_map, setup_map_view, zoom_map_view, clamp_map_view

class MapGraphicsView(QGraphicsView):
    item_right_clicked = pyqtSignal(object, QPointF) # data, proper_pos

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self._zoom = 0
        setup_map_view(self)

    def wheelEvent(self, event: QWheelEvent):
        zoom_map_view(self, 1.25 if event.angleDelta().y() > 0 else 0.8)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        clamp_map_view(self)

    def contextMenuEvent(self, event):
        # Determine if we clicked on an item or empty space
        item = self.itemAt(event.pos())
        scene_pos = self.mapToScene(event.pos())
        
        if item and item.data(0):
            # Clicked on existing map item -> Teleport IT
            self.item_right_clicked.emit(item.data(0), scene_pos)
        else:
            # Clicked on empty space -> Teleport SOMETHING HERE
            self.item_right_clicked.emit(None, scene_pos)
            super().contextMenuEvent(event)

class MapDialog(QDialog):
    def __init__(self, files_data, parent=None, focus_transform_key=None):
        super().__init__(parent)
        self.setWindowTitle("Map")
        self.setGeometry(100, 100, 1280, 720)
        self.files_data = files_data
        self.focus_transform_key = focus_transform_key
        
        self.scene = QGraphicsScene()
        self.view = MapGraphicsView()
        self.view.setScene(self.scene)
        self.view.item_right_clicked.connect(self.on_map_item_right_click)
        
        # Game <-> map coordinates come from ui.world_map (set in load_map_image)
        self.map_geo = None
        self._fitted = False
        self._focus_pos = None

        # Data holders
        self.category_items = {
            "CARPARTS": [],
            "REST": [],
            "LANDMARKS": []
        }
        self.markers = {} # key -> QGraphicsItem
        self.config_manager = ConfigManager()
        self.data_group = DataGroup() 

        self.init_ui()
        self.load_map_image()
        self.process_data()
        self.create_markers()

    def init_ui(self):
        layout = QHBoxLayout(self)
        
        # Splitter
        splitter = QSplitter(Qt.Horizontal)
        
        # Left: Map View
        map_container = QWidget()
        map_layout = QVBoxLayout(map_container)
        map_layout.setContentsMargins(0, 0, 0, 0)
        map_layout.addWidget(self.view)
        
        # Coordinate Label
        self.coord_label = QLabel("X: 0.0  Y: 0.0  Z: 0.0")
        self.coord_label.setStyleSheet("background-color: rgba(0,0,0,150); color: white; padding: 5px;")
        map_layout.addWidget(self.coord_label)
        
        self.view.setMouseTracking(True)
        self.view.viewport().installEventFilter(self)

        splitter.addWidget(map_container)

        # Right: Control Panel
        controls = QWidget()
        ctrl_layout = QVBoxLayout(controls)
        
        ctrl_layout.addWidget(QLabel("<b>Categories</b>"))
        
        # Tree Widget for visibility
        self.tree = QTreeWidget()
        self.tree.setHeaderLabel("Select Items")
        self.tree.itemChanged.connect(self.on_tree_item_changed)
        ctrl_layout.addWidget(self.tree)
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_all = QPushButton("Select All")
        btn_all.clicked.connect(self.select_all)
        btn_none = QPushButton("Select None")
        btn_none.clicked.connect(self.select_none)
        btn_layout.addWidget(btn_all)
        btn_layout.addWidget(btn_none)
        ctrl_layout.addLayout(btn_layout)
        
        splitter.addWidget(controls)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)
        
        layout.addWidget(splitter)

    def eventFilter(self, source, event):
        if source == self.view.viewport() and event.type() == event.MouseMove:
            pos = event.pos()
            scene_pos = self.view.mapToScene(pos)
            rx, rz = self.pixel_to_real(scene_pos.x(), scene_pos.y())
            
            # 1. Update Coords
            self.coord_label.setText(f"X: {rx:.1f}  Z: {rz:.1f}")

            # 2. Hover Logic: Find items near cursor
            # Use configurable hover merge distance (radius in pixels)
            merge_dist = float(self.config_manager.get_setting("hover_merge_distance", 5.0))
            
            # Create a search rectangle
            rect = QRectF(pos.x() - merge_dist, pos.y() - merge_dist, 
                          merge_dist * 2, merge_dist * 2)
            
            items = self.view.items(rect.toRect())
            names = []
            for item in items:
                # Check if it is a marker (has data)
                if item.data(0):
                    names.append(item.data(0)["name"])
            
            # Deduplicate and limit
            names = list(set(names))
            if names:
                if len(names) > 30: 
                    text = "\n".join(names[:30]) + f"\n... (+{len(names)-30} more)"
                else:
                    text = "\n".join(names)
                
                QToolTip.showText(source.mapToGlobal(pos), text, source)
            else:
                 QToolTip.hideText()

        return super().eventFilter(source, event)

    def load_map_image(self):
        # Built-in map, or a better one from a plugin (see ui/world_map.py)
        self.map_geo, self.map_item, error = install_map(self.scene)
        if error:
            self.scene.addText(f"Failed to load the map: {error}")

    def showEvent(self, event):
        super().showEvent(event)
        if not self._fitted:
            self._fitted = True
            self.view.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
            if self._focus_pos:
                self.view.scale(6, 6)
                self.view.centerOn(*self._focus_pos)

    def process_data(self):
        # 1. Landmarks from ConfigManager
        locations = self.config_manager.get_locations()
        for loc in locations:
             if loc.get("visible", "1") == "1":
                 try:
                     coords = [float(x.strip()) for x in loc["coords"].split(',')]
                     if len(coords) >= 3:
                         # Game uses x, y, z. We need x, z
                         self.category_items["LANDMARKS"].append({
                             "name": loc["name"],
                             "x": coords[0],
                             "y": coords[1],
                             "z": coords[2],
                             "type": "LANDMARK"
                         })
                 except ValueError:
                     pass

        # 2. Carparts and Rest
        for filename, file_data in self.files_data.items():
            is_carparts = "carpart" in filename.lower()
            category = "CARPARTS" if is_carparts else "REST"
            
            for key, data in file_data.items():
                if data.get("type") == "TRANSFORM":
                    t = data["value"] # Transform object
                    display_name = key
                    if display_name.lower().endswith("transform"):
                         display_name = display_name[:-9]
                    
                    # Localize
                    display_name_loc = self.data_group.translate_vin(display_name)

                    self.category_items[category].append({
                        "name": display_name_loc,
                        "x": t.pos.x,
                        "y": t.pos.y,
                        "z": t.pos.z,
                        "type": "ITEM",
                        "obj": data,
                        "key": key
                    })

    def create_markers(self):
        self.tree.clear()
        
        # Define styles from ConfigManager
        size_landmarks = int(self.config_manager.get_setting("marker_size_landmarks", 12))
        size_carparts = int(self.config_manager.get_setting("marker_size_carparts", 10))
        size_rest = int(self.config_manager.get_setting("marker_size_rest", 8))

        styles = {
            "CARPARTS": (Qt.yellow, size_carparts),
            "REST": (Qt.cyan, size_rest),
            "LANDMARKS": (Qt.green, size_landmarks)
        }
        
        focused_marker_pos = None

        for cat, items in self.category_items.items():
            parent = QTreeWidgetItem(self.tree)
            parent.setText(0, cat)
            parent.setFlags(parent.flags() | Qt.ItemIsTristate | Qt.ItemIsUserCheckable)
            parent.setCheckState(0, Qt.Unchecked)
            
            color, size = styles.get(cat, (Qt.white, 5))
            
            for item_data in items:
                # Create tree item
                node = QTreeWidgetItem(parent)
                node.setText(0, item_data["name"])
                node.setFlags(node.flags() | Qt.ItemIsUserCheckable)
                
                # Create map marker
                px, py = self.real_to_pixel(item_data["x"], item_data["z"], item_data.get("y", 0.0))
                
                # constant size on screen at any zoom
                marker = QGraphicsEllipseItem(-size/2, -size/2, size, size)
                marker.setPos(px, py)
                marker.setFlag(QGraphicsItem.ItemIgnoresTransformations)
                marker.setBrush(QBrush(color))
                marker.setPen(QPen(Qt.black, 1))
                marker.setFlag(QGraphicsItem.ItemIsSelectable)
                marker.setToolTip(item_data["name"])
                marker.setData(0, item_data) # Store data
                
                # Check if this is the focused item
                is_focused = False
                if self.focus_transform_key and item_data.get("key") and item_data.get("key").lower() == self.focus_transform_key.lower():
                    is_focused = True
                    focused_marker_pos = (px, py)
                
                if is_focused:
                    node.setCheckState(0, Qt.Checked)
                    marker.setVisible(True)
                    parent.setExpanded(True)
                else:
                    node.setCheckState(0, Qt.Unchecked)
                    marker.setVisible(False)
                
                self.scene.addItem(marker)
                
                node.setData(0, Qt.UserRole, marker)
                self.markers[id(node)] = marker

        if focused_marker_pos:
            self._focus_pos = focused_marker_pos      # applied in showEvent after fitting

    def on_tree_item_changed(self, item, column):
        # Update visibility based on check state
        visible = (item.checkState(0) == Qt.Checked)
        
        # If it's a leaf node (has marker data)
        marker = item.data(0, Qt.UserRole)
        if marker:
            marker.setVisible(visible)
    
    def select_all(self):
        root = self.tree.invisibleRootItem()
        for i in range(root.childCount()):
            root.child(i).setCheckState(0, Qt.Checked)

    def select_none(self):
        root = self.tree.invisibleRootItem()
        for i in range(root.childCount()):
            root.child(i).setCheckState(0, Qt.Unchecked)

    def real_to_pixel(self, x, z, y=0.0):
        return self.map_geo.real_to_pixel(x, z, y)

    def pixel_to_real(self, px, py):
        return self.map_geo.pixel_to_real(px, py)

    def on_map_item_right_click(self, data, pos):
        # Calculate real world coordinates of the click
        rx, rz = self.pixel_to_real(pos.x(), pos.y())
        
        if data and data["type"] == "ITEM":
            menu = QMenu(self)
            action_teleport_it = menu.addAction(f"Teleport '{data['name']}' Here")
            
            action = menu.exec_(QCursor.pos())
            
            if action == action_teleport_it:
                 t = data["obj"]["value"]
                 t.pos.x = rx
                 t.pos.z = rz
        
        elif data is None:
            # Clicked empty space
            menu = QMenu(self)
            action_teleport_obj = menu.addAction(f"Teleport Object Here ({rx:.1f}, {rz:.1f})")
            
            action = menu.exec_(QCursor.pos())
            
            if action == action_teleport_obj:
                dialog = TeleportDialog(self.files_data, self)
                dialog.target_combo.setCurrentText("Custom (Manual Input)")
                dialog.input_x.setText(str(rx))
                dialog.input_z.setText(str(rz))
                
                if dialog.exec_() == QDialog.Accepted:
                    pass
