from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QPushButton,
    QTabWidget, QWidget, QGroupBox, QDoubleSpinBox, QLineEdit, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QSplitter, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
    QGraphicsEllipseItem, QGraphicsItem, QToolTip, QScrollArea, QFrame,
    QComboBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QPointF, QRectF
from PyQt5.QtGui import QColor, QFont, QPixmap, QBrush, QPen, QPainter
from es2reader import Vector3, Transform
from utils import resource_path

class RuleBlockWidget(QFrame):
    """A visual 'Scratch-like' condition row block"""
    removed = pyqtSignal(object)

    def __init__(self, fields_config, parent=None):
        super().__init__(parent)
        self.fields_config = fields_config
        self.init_ui()

    def init_ui(self):
        self.setObjectName("RuleBlockFrame")
        self.setFrameShape(QFrame.StyledPanel)
        self.setFrameShadow(QFrame.Raised)
        
        # Styled via global application stylesheet
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)

        # 1. Field ComboBox
        self.combo_field = QComboBox()
        for field_key, field_data in self.fields_config.items():
            self.combo_field.addItem(field_data["label"], field_key)
        self.combo_field.currentIndexChanged.connect(self.on_field_changed)
        layout.addWidget(self.combo_field)

        # 2. Operator ComboBox
        self.combo_operator = QComboBox()
        self.combo_operator.setMinimumWidth(110)
        layout.addWidget(self.combo_operator)

        # 3. Dynamic Value Input Container
        self.input_container = QHBoxLayout()
        self.input_container.setContentsMargins(0, 0, 0, 0)
        self.value_widget = None
        layout.addLayout(self.input_container)

        # 4. Remove Button
        self.btn_remove = QPushButton("✖")
        self.btn_remove.setToolTip("Remove Condition")
        self.btn_remove.setStyleSheet("""
            QPushButton {
                color: #dc3545;
                font-weight: bold;
                border: none;
                background-color: transparent;
                font-size: 14px;
                padding: 2px 6px;
            }
            QPushButton:hover {
                color: #b02a37;
                background-color: #e9ecef;
                border-radius: 4px;
            }
        """)
        self.btn_remove.clicked.connect(lambda: self.removed.emit(self))
        layout.addWidget(self.btn_remove)

        # Trigger initial setup
        self.on_field_changed(0)

    def on_field_changed(self, index):
        field_key = self.combo_field.currentData()
        field_data = self.fields_config.get(field_key)
        if not field_data:
            return

        # Configure operators based on field type
        self.combo_operator.clear()
        if field_data["type"] == "number":
            self.combo_operator.addItems(["=", ">", "<", ">=", "<="])
        elif field_data["type"] == "string":
            self.combo_operator.addItems(["contains", "starts with", "ends with", "="])

        # Remove old value widget
        if self.value_widget:
            self.input_container.removeWidget(self.value_widget)
            self.value_widget.deleteLater()
            self.value_widget = None

        # Create new value widget based on type
        if field_data["type"] == "number":
            spin = QDoubleSpinBox()
            spin.setRange(-1000000.0, 1000000.0)
            spin.setValue(0.0)
            
            # Smart default values
            if field_key == "WEA":
                spin.setValue(99.0)
            elif field_key == "AID":
                spin.setValue(0.0)
                
            self.value_widget = spin
        elif field_data["type"] == "string":
            line = QLineEdit()
            line.setPlaceholderText("type search pattern...")
            self.value_widget = line

        self.input_container.addWidget(self.value_widget)

    def get_rule(self):
        """Returns tuple (field_key, operator, value)"""
        field_key = self.combo_field.currentData()
        operator = self.combo_operator.currentText()
        if isinstance(self.value_widget, QDoubleSpinBox):
            value = self.value_widget.value()
        else:
            value = self.value_widget.text()
        return field_key, operator, value

    def match(self, prefix, carparts_data):
        field_key = self.combo_field.currentData()
        operator = self.combo_operator.currentText()
        field_data = self.fields_config.get(field_key)
        if not field_data:
            return False

        field_val = field_data["getter"](prefix, carparts_data)
        if field_val is None:
            return False

        if field_data["type"] == "number":
            try:
                f_val = float(field_val)
                if isinstance(self.value_widget, QDoubleSpinBox):
                    r_val = float(self.value_widget.value())
                else:
                    r_val = float(self.value_widget.text())
                
                if operator == "=":
                    return abs(f_val - r_val) < 1e-5
                elif operator == ">":
                    return f_val > r_val
                elif operator == "<":
                    return f_val < r_val
                elif operator == ">=":
                    return f_val >= r_val
                elif operator == "<=":
                    return f_val <= r_val
            except (ValueError, TypeError):
                return False
        elif field_data["type"] == "string":
            f_str = str(field_val).lower()
            if isinstance(self.value_widget, QLineEdit):
                r_str = self.value_widget.text().lower()
            else:
                r_str = str(self.value_widget.value()).lower()
            
            if operator == "contains":
                return r_str in f_str
            elif operator == "starts with":
                return f_str.startswith(r_str)
            elif operator == "ends with":
                return f_str.endswith(r_str)
            elif operator == "=":
                return f_str == r_str
        return False

    def get_matched_reasons(self, prefix, carparts_data):
        if self.match(prefix, carparts_data):
            field_key = self.combo_field.currentData()
            operator = self.combo_operator.currentText()
            field_data = self.fields_config.get(field_key)
            if field_data:
                field_lbl = field_data["label"]
                if isinstance(self.value_widget, QDoubleSpinBox):
                    r_val = self.value_widget.value()
                else:
                    r_val = self.value_widget.text()
                return [f"{field_lbl} {operator} {r_val}"]
        return []


class RuleGroupWidget(QFrame):
    """A visual logic group block containing rules or nested groups"""
    removed = pyqtSignal(object)

    def __init__(self, fields_config, is_root=False, parent=None):
        super().__init__(parent)
        self.fields_config = fields_config
        self.is_root = is_root
        self.children_widgets = []
        self.init_ui()

    def init_ui(self):
        self.setObjectName("RuleGroupFrame")
        self.setFrameShape(QFrame.StyledPanel)
        self.setFrameShadow(QFrame.Raised)
        
        # Base layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        # Header Row
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        lbl_match = QLabel("Match:")
        lbl_match.setStyleSheet("font-weight: bold;")
        header_layout.addWidget(lbl_match)

        self.combo_logic = QComboBox()
        self.combo_logic.addItem("ALL conditions (AND)", "AND")
        self.combo_logic.addItem("ANY condition (OR)", "OR")
        self.combo_logic.currentIndexChanged.connect(self.on_logic_changed)
        header_layout.addWidget(self.combo_logic)
        header_layout.addStretch()

        if not self.is_root:
            self.btn_remove = QPushButton("✖ Delete Group")
            self.btn_remove.setStyleSheet("""
                QPushButton {
                    color: #dc3545;
                    font-weight: bold;
                    border: 1px solid #dc3545;
                    border-radius: 4px;
                    background-color: transparent;
                    padding: 2px 8px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    color: white;
                    background-color: #dc3545;
                }
            """)
            self.btn_remove.clicked.connect(lambda: self.removed.emit(self))
            header_layout.addWidget(self.btn_remove)

        main_layout.addLayout(header_layout)

        # Content area for child rules/groups
        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(20, 4, 0, 4) # Indentation for nesting!
        self.content_layout.setSpacing(6)
        main_layout.addWidget(self.content_widget)

        # Footer Row (Buttons to add children)
        footer_layout = QHBoxLayout()
        footer_layout.setContentsMargins(20, 0, 0, 0)
        
        self.btn_add_rule = QPushButton("➕ Add Condition")
        self.btn_add_rule.clicked.connect(self.add_rule)
        footer_layout.addWidget(self.btn_add_rule)

        self.btn_add_group = QPushButton("➕ Add Sub-Group")
        self.btn_add_group.clicked.connect(self.add_subgroup)
        footer_layout.addWidget(self.btn_add_group)
        footer_layout.addStretch()

        main_layout.addLayout(footer_layout)
        
        # Apply style sheet
        self.update_style()

    def update_style(self):
        # Determine style based on logic type
        is_and = self.combo_logic.currentData() == "AND" if hasattr(self, 'combo_logic') else True
        
        # Check active theme from QApplication instance properties
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance()
        theme = app.property("theme_name") if app else "Dark"
        
        if theme == "Light":
            bg_color = "#f8f9fa" if self.is_root else "#f1f3f5"
            border_color = "#007bff" if is_and else "#fd7e14" # Blue vs Orange
            border_mid = "#dee2e6"
            text_color = "#495057"
            btn_bg = "#f1f3f5"
            btn_border = "#ced4da"
            btn_hover = "#e9ecef"
            btn_text = "#18181b"
        else:
            bg_color = "#18181b" if self.is_root else "#202024"
            border_color = "#3b82f6" if is_and else "#f97316" # Blue vs Orange
            border_mid = "#27272a"
            text_color = "#f4f4f5"
            btn_bg = "#27272a"
            btn_border = "#3f3f46"
            btn_hover = "#3f3f46"
            btn_text = "#f4f4f5"
            
        # Set stylesheet
        self.setStyleSheet(f"""
            #RuleGroupFrame {{
                background-color: {bg_color};
                border: 1px solid {border_mid};
                border-left: 5px solid {border_color};
                border-radius: 6px;
                padding: 4px;
            }}
            QLabel {{
                color: {text_color};
            }}
        """)
        
        # Apply style to add buttons
        btn_style = f"""
            QPushButton {{
                background-color: {btn_bg};
                border: 1px solid {btn_border};
                color: {btn_text};
                font-weight: bold;
                padding: 4px 10px;
                font-size: 11px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: {btn_hover};
            }}
        """
        self.btn_add_rule.setStyleSheet(btn_style)
        self.btn_add_group.setStyleSheet(btn_style)

    def on_logic_changed(self, index):
        self.update_style()

    def add_rule(self):
        block = RuleBlockWidget(self.fields_config, self)
        block.removed.connect(self.remove_child)
        self.content_layout.addWidget(block)
        self.children_widgets.append(block)

    def add_subgroup(self):
        subgroup = RuleGroupWidget(self.fields_config, is_root=False, parent=self)
        subgroup.removed.connect(self.remove_child)
        self.content_layout.addWidget(subgroup)
        self.children_widgets.append(subgroup)

    def remove_child(self, child):
        self.content_layout.removeWidget(child)
        child.deleteLater()
        if child in self.children_widgets:
            self.children_widgets.remove(child)

    def match(self, prefix, carparts_data):
        if not self.children_widgets:
            return True # If group is empty, default to True so it behaves neutrally
            
        results = [child.match(prefix, carparts_data) for child in self.children_widgets]
        is_and = (self.combo_logic.currentData() == "AND")
        if is_and:
            return all(results)
        else:
            return any(results)

    def get_matched_reasons(self, prefix, carparts_data):
        reasons = []
        for child in self.children_widgets:
            reasons.extend(child.get_matched_reasons(prefix, carparts_data))
        return reasons



class CrosshairItem(QGraphicsItem):
    """Visual marker for custom distance reference point"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations)
        self.setZValue(100.0)  # Draw on top

    def boundingRect(self):
        return QRectF(-15, -15, 30, 30)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(Qt.red), 2.5))
        painter.drawLine(-12, 0, 12, 0)
        painter.drawLine(0, -12, 0, 12)
        painter.drawEllipse(-4, -4, 8, 8)


class MapGraphicsView(QGraphicsView):
    """Subclass of QGraphicsView to handle zooming and rubber band selection"""
    doubleClicked = pyqtSignal(QPointF)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)

    def wheelEvent(self, event):
        if event.angleDelta().y() > 0:
            factor = 1.25
        else:
            factor = 0.8
        self.scale(factor, factor)

    def mouseDoubleClickEvent(self, event):
        scene_pos = self.mapToScene(event.pos())
        self.doubleClicked.emit(scene_pos)
        super().mouseDoubleClickEvent(event)


class WorldCleanerDialog(QDialog):
    """World Cleaner dialog with Scratch-like deletion rules constructor"""

    def __init__(self, files_data=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("World Cleaner")
        self.resize(1250, 750)
        self.files_data = files_data if files_data is not None else {}
        self.map_markers = []
        self.scene = QGraphicsScene()
        self.rule_blocks = []
        self.reference_point = None
        self.ref_marker = None

        # Extensible Fields Registry
        self.available_fields = {
            "WEA": {
                "label": "Wear (WEA)",
                "type": "number",
                "getter": lambda prefix, data: float(data.get(f"{prefix}WEA", {}).get("value", 0)) if f"{prefix}WEA" in data else None
            },
            "AID": {
                "label": "Assembly Status (AID)",
                "type": "number",
                "getter": lambda prefix, data: self._parse_aid(data.get(f"{prefix}AID", {}).get("value", 0))
            },
            "Name": {
                "label": "Part Name / Prefix",
                "type": "string",
                "getter": lambda prefix, data: prefix
            },
            "Dist": {
                "label": "Distance to Ref Point",
                "type": "number",
                "getter": lambda prefix, data: self._calculate_distance_to_ref(prefix, data)
            }
        }

        # Add dynamic suffixes requested by user with their correct types from the dump
        self.available_fields["D1"] = {
            "label": "D1",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}D1", {}).get("value"))
        }
        self.available_fields["D2"] = {
            "label": "D2",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}D2", {}).get("value"))
        }
        self.available_fields["D3"] = {
            "label": "D3",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}D3", {}).get("value"))
        }
        self.available_fields["DT1"] = {
            "label": "DT1",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}DT1", {}).get("value"))
        }
        self.available_fields["DT2"] = {
            "label": "DT2",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}DT2", {}).get("value"))
        }
        self.available_fields["DA1"] = {
            "label": "DA1",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}DA1", {}).get("value"))
        }
        self.available_fields["DA2"] = {
            "label": "DA2",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}DA2", {}).get("value"))
        }
        self.available_fields["DA3"] = {
            "label": "DA3",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}DA3", {}).get("value"))
        }
        self.available_fields["T"] = {
            "label": "T",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}T", {}).get("value"))
        }
        self.available_fields["PT"] = {
            "label": "PT",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}PT", {}).get("value"))
        }
        self.available_fields["MT"] = {
            "label": "MT",
            "type": "number",
            "getter": lambda prefix, data: self._safe_float(data.get(f"{prefix}MT", {}).get("value"))
        }
        self.available_fields["CC"] = {
            "label": "CC",
            "type": "string",
            "getter": lambda prefix, data: str(data.get(f"{prefix}CC", {}).get("value", "")) if f"{prefix}CC" in data else None
        }

        self.init_ui()
        self.load_map_image()

    def _safe_float(self, val):
        if val is None:
            return None
        try:
            return float(val)
        except (ValueError, TypeError):
            return None

    def _parse_aid(self, aid_val):
        try:
            if isinstance(aid_val, str) and "int(" in aid_val:
                return int(aid_val.replace("int(", "").replace(")", "").strip())
            return int(aid_val)
        except:
            return 0

    def get_file_data(self, key_substring):
        for filename, file_data in self.files_data.items():
            if key_substring.lower() in filename.lower():
                return file_data
        return None

    def find_part_transform_key(self, carparts_data, prefix):
        prefix_lower = prefix.lower()
        for key in carparts_data.keys():
            k_lower = key.lower()
            if k_lower == f"{prefix_lower}transform" or k_lower == f"{prefix_lower}pos":
                return key
        return None

    def _calculate_distance_to_ref(self, prefix, carparts_data):
        if not hasattr(self, 'reference_point') or self.reference_point is None:
            return None
        trans_key = self.find_part_transform_key(carparts_data, prefix)
        if trans_key and trans_key in carparts_data:
            t = carparts_data[trans_key]["value"]
            if hasattr(t, 'pos'):
                x, z = t.pos.x, t.pos.z
                rx, rz = self.reference_point
                import math
                return math.sqrt((x - rx) ** 2 + (z - rz) ** 2)
        return None

    def set_reference_point(self, scene_pos):
        rx, rz = self.pixel_to_real(scene_pos.x(), scene_pos.y())
        self.reference_point = (rx, rz)
        
        if not hasattr(self, 'ref_marker') or self.ref_marker is None:
            self.ref_marker = CrosshairItem()
            self.scene.addItem(self.ref_marker)
        
        self.ref_marker.setPos(scene_pos)
        self.lbl_ref_point.setText(f"{rx:.1f}, {rz:.1f}")
        self.btn_clear_ref.setEnabled(True)
        self.lbl_status.setText(f"Set reference point to X: {rx:.1f}, Z: {rz:.1f}")

    def clear_reference_point(self):
        self.reference_point = None
        if hasattr(self, 'ref_marker') and self.ref_marker is not None:
            self.scene.removeItem(self.ref_marker)
            self.ref_marker = None
        self.lbl_ref_point.setText("None")
        self.btn_clear_ref.setEnabled(False)
        self.lbl_status.setText("Cleared reference point.")

    def init_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # Styled via global application stylesheet

        # Splitter to divide Controls and Map
        splitter = QSplitter(Qt.Horizontal)

        # ----------------------------------------------------
        # Left Panel: Controls and Results Table
        # ----------------------------------------------------
        left_container = QWidget()
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Info Header
        info_header = QLabel("Stack condition blocks in the constructor to filter and delete uninstalled car parts. Select items on the map or in the table to exclude them.")
        info_header.setStyleSheet("font-size: 13px; font-weight: bold; margin-bottom: 5px;")
        info_header.setWordWrap(True)
        left_layout.addWidget(info_header)

        # Tabs Configuration
        self.tabs = QTabWidget()

        # Tab 1: Car Parts (carparts.txt) - Rules Constructor
        carparts_tab = QWidget()
        carparts_layout = QVBoxLayout(carparts_tab)

        rules_group = QGroupBox("Deletion Rules Constructor")
        rules_group_layout = QVBoxLayout(rules_group)

        # Rules Scroll Area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setMinimumHeight(250)
        self.scroll_area.setStyleSheet("background-color: transparent;")
        
        self.root_group = RuleGroupWidget(self.available_fields, is_root=True, parent=self)
        self.scroll_area.setWidget(self.root_group)
        rules_group_layout.addWidget(self.scroll_area)

        carparts_layout.addWidget(rules_group)

        # Safety override - Force Delete
        safety_group = QGroupBox("Safety Override")
        safety_layout = QVBoxLayout(safety_group)

        self.check_force_installed = QCheckBox("Force delete installed parts (AID >= 1)")
        self.check_force_installed.setStyleSheet("color: #dc3545; font-weight: bold;")
        self.check_force_installed.stateChanged.connect(self.on_force_installed_changed)
        safety_layout.addWidget(self.check_force_installed)

        safety_lbl = QLabel("WARNING: Installed parts are protected by default to prevent Satsuma bugs.")
        safety_lbl.setStyleSheet("color: #6c757d; font-size: 11px; font-style: italic; margin-left: 20px;")
        safety_layout.addWidget(safety_lbl)

        carparts_layout.addWidget(safety_group)
        carparts_layout.addStretch()

        self.tabs.addTab(carparts_tab, "Car Parts (carparts)")

        # Tab 2: Spawned Items (items2.txt) [DEACTIVATED]
        items_tab = QWidget()
        items_layout = QVBoxLayout(items_tab)
        items_layout.addWidget(QLabel("This tab is currently deactivated."))
        self.tabs.addTab(items_tab, "Spawned Items (items2) [Deactivated]")

        # Tab 3: World & Player (savefile.txt) [DEACTIVATED]
        world_tab = QWidget()
        world_layout = QVBoxLayout(world_tab)
        world_layout.addWidget(QLabel("This tab is currently deactivated."))
        self.tabs.addTab(world_tab, "World & Save (savefile) [Deactivated]")

        # Deactivate tabs completely
        self.tabs.setTabEnabled(1, False)
        self.tabs.setTabEnabled(2, False)

        left_layout.addWidget(self.tabs)

        # Results Table Group
        results_group = QGroupBox("Items Selected for Removal")
        results_layout = QVBoxLayout(results_group)

        self.results_table = QTableWidget()
        self.results_table.setColumnCount(5)
        self.results_table.setHorizontalHeaderLabels(["", "Category", "Name / Key", "Details", "Proposed Action"])
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.results_table.setAlternatingRowColors(True)
        self.results_table.itemChanged.connect(self.on_table_item_changed)

        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)

        results_layout.addWidget(self.results_table)

        # Selection Buttons
        select_buttons_layout = QHBoxLayout()
        self.btn_select_all = QPushButton("Select All")
        self.btn_select_all.clicked.connect(self.select_all_items)
        select_buttons_layout.addWidget(self.btn_select_all)

        self.btn_deselect_all = QPushButton("Deselect All")
        self.btn_deselect_all.clicked.connect(self.deselect_all_items)
        select_buttons_layout.addWidget(self.btn_deselect_all)
        select_buttons_layout.addStretch()

        results_layout.addLayout(select_buttons_layout)
        left_layout.addWidget(results_group)

        # Summary/Status Area
        self.lbl_status = QLabel("Ready to analyze save files...")
        self.lbl_status.setStyleSheet("color: #6c757d; font-style: italic; margin-top: 5px;")
        left_layout.addWidget(self.lbl_status)

        # Actions Layout
        actions_layout = QHBoxLayout()

        self.btn_scan = QPushButton("Analyze Save")
        self.btn_scan.setStyleSheet("font-weight: bold;")
        self.btn_scan.clicked.connect(self.scan_save)
        actions_layout.addWidget(self.btn_scan)

        self.btn_clean = QPushButton("Perform Deletion")
        self.btn_clean.setStyleSheet("background-color: #dc3545; color: white; font-weight: bold;")
        self.btn_clean.clicked.connect(self.perform_cleanup)
        actions_layout.addWidget(self.btn_clean)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        actions_layout.addWidget(self.btn_cancel)

        left_layout.addLayout(actions_layout)
        splitter.addWidget(left_container)

        # ----------------------------------------------------
        # Right Panel: Interactive Map View
        # ----------------------------------------------------
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Map Toolbar
        map_toolbar = QHBoxLayout()
        map_toolbar.addWidget(QLabel("<b>Map Navigation:</b>"))

        self.btn_select_mode = QPushButton("Select Mode (Box)")
        self.btn_select_mode.setStyleSheet("background-color: #007bff; color: white; font-weight: bold;")
        self.btn_select_mode.clicked.connect(self.set_select_mode)
        map_toolbar.addWidget(self.btn_select_mode)

        self.btn_pan_mode = QPushButton("Pan Mode")
        self.btn_pan_mode.clicked.connect(self.set_pan_mode)
        map_toolbar.addWidget(self.btn_pan_mode)

        self.btn_uncheck_map = QPushButton("Uncheck Selected on Map")
        self.btn_uncheck_map.setStyleSheet("background-color: transparent; border: 1px solid #dc3545; color: #dc3545;")
        self.btn_uncheck_map.clicked.connect(self.uncheck_selected_map_items)
        map_toolbar.addWidget(self.btn_uncheck_map)
        
        # Reference Point controls in map toolbar
        map_toolbar.addSpacing(10)
        map_toolbar.addWidget(QLabel("<b>Ref:</b>"))
        self.lbl_ref_point = QLabel("None")
        self.lbl_ref_point.setStyleSheet("color: #3b82f6; font-weight: bold;")
        map_toolbar.addWidget(self.lbl_ref_point)

        self.btn_clear_ref = QPushButton("Clear Ref")
        self.btn_clear_ref.setEnabled(False)
        self.btn_clear_ref.setStyleSheet("""
            QPushButton {
                padding: 4px 8px;
                font-size: 11px;
            }
        """)
        self.btn_clear_ref.clicked.connect(self.clear_reference_point)
        map_toolbar.addWidget(self.btn_clear_ref)
        
        map_toolbar.addStretch()

        right_layout.addLayout(map_toolbar)

        # Map Graphics View
        self.view = MapGraphicsView(self)
        self.view.setScene(self.scene)
        self.view.setMouseTracking(True)
        self.view.viewport().installEventFilter(self)
        self.view.doubleClicked.connect(self.set_reference_point)
        right_layout.addWidget(self.view)

        # Coordinate Label
        self.coord_label = QLabel("X: 0.0  Z: 0.0")
        self.coord_label.setStyleSheet("background-color: rgba(0,0,0,150); color: white; padding: 5px;")
        right_layout.addWidget(self.coord_label)

        splitter.addWidget(right_container)

        # Set Splitter Stretch
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 4)

        main_layout.addWidget(splitter)

        # Insert first default rule block
        self.root_group.add_rule()

    def on_force_installed_changed(self, state):
        """Strict warning check to prevent accidental selection of Force Delete"""
        if state == Qt.Checked:
            # Revert state temporarily
            self.check_force_installed.blockSignals(True)
            self.check_force_installed.setCheckState(Qt.Unchecked)
            self.check_force_installed.blockSignals(False)

            reply = QMessageBox.warning(
                self, "WARNING: DANGER ZONE",
                "Force deleting installed parts (AID >= 1) WILL break your vehicle (Satsuma) in game, "
                "leading to missing components or save game corruption.\n\n"
                "Do you really want to enable this option?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.check_force_installed.blockSignals(True)
                self.check_force_installed.setCheckState(Qt.Checked)
                self.check_force_installed.blockSignals(False)

    def set_select_mode(self):
        self.view.setDragMode(QGraphicsView.RubberBandDrag)
        self.btn_select_mode.setStyleSheet("background-color: #007bff; color: white; font-weight: bold;")
        self.btn_pan_mode.setStyleSheet("")

    def set_pan_mode(self):
        self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        self.btn_pan_mode.setStyleSheet("background-color: #007bff; color: white; font-weight: bold;")
        self.btn_select_mode.setStyleSheet("")

    def load_map_image(self):
        try:
            image_path = resource_path("map_mwc.png")
            pixmap = QPixmap(image_path)
            if not pixmap.isNull():
                self.map_item = self.scene.addPixmap(pixmap)
                self.scene.setSceneRect(QRectF(pixmap.rect()))
            else:
                self.scene.addText(f"Failed to load map_mwc.png from {image_path}")
        except Exception as e:
            self.scene.addText(f"Error: {e}")

    def real_to_pixel(self, x, z):
        SCALE_X = 5.17175
        OFFSET_X = -1859.11
        SCALE_Z = -5.22278
        OFFSET_Z = 1823.45
        px = (x - OFFSET_X) / SCALE_X
        py = (z - OFFSET_Z) / SCALE_Z
        return px, py

    def pixel_to_real(self, px, py):
        SCALE_X = 5.17175
        OFFSET_X = -1859.11
        SCALE_Z = -5.22278
        OFFSET_Z = 1823.45
        rx = SCALE_X * px + OFFSET_X
        rz = SCALE_Z * py + OFFSET_Z
        return rx, rz

    def eventFilter(self, source, event):
        if source == self.view.viewport() and event.type() == event.MouseMove:
            pos = event.pos()
            scene_pos = self.view.mapToScene(pos)
            rx, rz = self.pixel_to_real(scene_pos.x(), scene_pos.y())
            self.coord_label.setText(f"X: {rx:.1f}  Z: {rz:.1f}")

            # Hover Tooltip for markers
            merge_dist = 6.0
            rect = QRectF(pos.x() - merge_dist, pos.y() - merge_dist, 
                          merge_dist * 2, merge_dist * 2)
            items = self.view.items(rect.toRect())
            names = []
            for item in items:
                if item.data(0):
                    names.append(item.data(0)["key"])
            names = list(set(names))
            if names:
                QToolTip.showText(source.mapToGlobal(pos), "\n".join(names), source)
            else:
                 QToolTip.hideText()
        return super().eventFilter(source, event)

    def select_all_items(self):
        self.results_table.blockSignals(True)
        for i in range(self.results_table.rowCount()):
            item = self.results_table.item(i, 0)
            if item:
                item.setCheckState(Qt.Checked)
        self.results_table.blockSignals(False)
        self.refresh_all_markers()

    def deselect_all_items(self):
        self.results_table.blockSignals(True)
        for i in range(self.results_table.rowCount()):
            item = self.results_table.item(i, 0)
            if item:
                item.setCheckState(Qt.Unchecked)
        self.results_table.blockSignals(False)
        self.refresh_all_markers()

    def uncheck_selected_map_items(self):
        selected_markers = self.scene.selectedItems()
        if not selected_markers:
            return

        self.results_table.blockSignals(True)
        unchecked_count = 0

        for marker in selected_markers:
            item_data = marker.data(0)
            if not item_data:
                continue
            
            for row in range(self.results_table.rowCount()):
                chk_item = self.results_table.item(row, 0)
                if chk_item:
                    row_data = chk_item.data(Qt.UserRole)
                    if row_data and row_data["raw_key"] == item_data["raw_key"]:
                        chk_item.setCheckState(Qt.Unchecked)
                        unchecked_count += 1
                        break
        
        self.results_table.blockSignals(False)
        self.refresh_all_markers()

        if unchecked_count > 0:
            self.lbl_status.setText(f"Unchecked {unchecked_count} items via map selection.")

    def on_table_item_changed(self, item):
        if item.column() == 0:
            is_checked = item.checkState() == Qt.Checked
            item_data = item.data(Qt.UserRole)
            for marker in self.map_markers:
                m_data = marker.data(0)
                if m_data and m_data["raw_key"] == item_data["raw_key"]:
                    color = Qt.yellow if is_checked else Qt.gray
                    marker.setBrush(QBrush(color))
                    break

    def refresh_all_markers(self):
        for marker in self.map_markers:
            m_data = marker.data(0)
            if not m_data:
                continue
            is_checked = False
            for row in range(self.results_table.rowCount()):
                chk_item = self.results_table.item(row, 0)
                if chk_item:
                    row_data = chk_item.data(Qt.UserRole)
                    if row_data and row_data["raw_key"] == m_data["raw_key"]:
                        is_checked = (chk_item.checkState() == Qt.Checked)
                        break
            color = Qt.yellow if is_checked else Qt.gray
            marker.setBrush(QBrush(color))

    def populate_results_table(self, items):
        self.results_table.blockSignals(True)
        self.results_table.setRowCount(len(items))
        for i, item in enumerate(items):
            chk_item = QTableWidgetItem()
            chk_item.setCheckState(Qt.Checked)
            chk_item.setData(Qt.UserRole, item)
            self.results_table.setItem(i, 0, chk_item)

            cat_item = QTableWidgetItem(item["category"])
            cat_item.setFlags(cat_item.flags() ^ Qt.ItemIsEditable)
            self.results_table.setItem(i, 1, cat_item)

            from ui.localization import translate_vin
            translated_name = translate_vin(item["key"])
            name_item = QTableWidgetItem(translated_name)
            name_item.setToolTip(item["key"])
            name_item.setFlags(name_item.flags() ^ Qt.ItemIsEditable)
            self.results_table.setItem(i, 2, name_item)

            detail_item = QTableWidgetItem(item["details"])
            detail_item.setFlags(detail_item.flags() ^ Qt.ItemIsEditable)
            self.results_table.setItem(i, 3, detail_item)

            act_item = QTableWidgetItem(item["action"])
            act_item.setFlags(act_item.flags() ^ Qt.ItemIsEditable)
            self.results_table.setItem(i, 4, act_item)
        self.results_table.blockSignals(False)

    def create_map_markers(self, items):
        for m in self.map_markers:
            self.scene.removeItem(m)
        self.map_markers.clear()

        carparts_data = self.get_file_data("carparts") or self.get_file_data("carpart")
        if not carparts_data:
            return

        for item in items:
            prefix = item["raw_key"]
            trans_key = self.find_part_transform_key(carparts_data, prefix)
            if trans_key and trans_key in carparts_data:
                t = carparts_data[trans_key]["value"]
                try:
                    if hasattr(t, 'pos'):
                        x, z = t.pos.x, t.pos.z
                    else:
                        continue
                    
                    px, py = self.real_to_pixel(x, z)
                    size = 10
                    marker = QGraphicsEllipseItem(-size/2, -size/2, size, size)
                    marker.setPos(px, py)
                    marker.setFlag(QGraphicsItem.ItemIgnoresTransformations)
                    marker.setBrush(QBrush(Qt.yellow))
                    marker.setPen(QPen(Qt.black, 1.5))
                    marker.setFlag(QGraphicsItem.ItemIsSelectable)
                    marker.setToolTip(f"{prefix}\n({x:.1f}, {z:.1f})")
                    marker.setData(0, item)
                    self.scene.addItem(marker)
                    self.map_markers.append(marker)
                except Exception:
                    pass

    def scan_save(self):
        self.results_table.setSortingEnabled(False)
        self.results_table.setRowCount(0)

        items_found = []

        # ----------------------------------------------------
        # 1. Car Parts (carparts.txt / carpart.txt) Only
        # ----------------------------------------------------
        carparts_data = self.get_file_data("carparts") or self.get_file_data("carpart")
        if carparts_data:
            # Extract distinct part prefixes
            part_prefixes = set()
            for key in carparts_data.keys():
                k_lower = key.lower()
                if k_lower.endswith("wea"):
                    part_prefixes.add(key[:-3])
                elif k_lower.endswith("aid"):
                    part_prefixes.add(key[:-3])
                elif k_lower.endswith("blt"):
                    part_prefixes.add(key[:-3])
                elif k_lower.endswith("pos"):
                    part_prefixes.add(key[:-3])
                elif k_lower.endswith("transform"):
                    part_prefixes.add(key[:-9])

            for prefix in sorted(part_prefixes):
                # AID protection check
                aid_val = carparts_data.get(f"{prefix}AID", {}).get("value", 0)
                aid_int = self._parse_aid(aid_val)
                is_installed = (aid_int >= 1)
                
                # Check strict override
                if is_installed and not self.check_force_installed.isChecked():
                    continue  # Safety block active - skip installed parts

                # Evaluate recursively through the root group
                prefix_matched = self.root_group.match(prefix, carparts_data)

                # An empty root group should match nothing to avoid deleting everything by mistake
                if not self.root_group.children_widgets:
                    prefix_matched = False

                if prefix_matched:
                    # Format matched reasons
                    reasons = self.root_group.get_matched_reasons(prefix, carparts_data)
                    reason_str = ", ".join(reasons)
                    if is_installed:
                        reason_str += " [INSTALLED]"

                    items_found.append({
                        "category": "Car Parts",
                        "key": prefix,
                        "details": reason_str,
                        "action": "Delete Part",
                        "type": "part_delete",
                        "file_key": "carparts.txt" if "carparts.txt" in self.files_data else "carpart.txt",
                        "raw_key": prefix
                    })

        # Populate table and map
        self.populate_results_table(items_found)
        self.create_map_markers(items_found)
        self.results_table.setSortingEnabled(True)

        if len(items_found) > 0:
            self.lbl_status.setText(f"Analysis complete: found {len(items_found)} items matching constructor rules.")
            self.lbl_status.setStyleSheet("color: green; font-weight: bold; margin-top: 5px;")
        else:
            self.lbl_status.setText("Scan completed. No items matching active rules found.")
            self.lbl_status.setStyleSheet("color: #6c757d; font-style: italic; margin-top: 5px;")

    def perform_cleanup(self):
        checked_items = []
        for i in range(self.results_table.rowCount()):
            item = self.results_table.item(i, 0)
            if item and item.checkState() == Qt.Checked:
                checked_items.append(item.data(Qt.UserRole))

        if not checked_items:
            QMessageBox.information(self, "No Selection", "No items selected for deletion.")
            return

        confirm = QMessageBox.question(
            self, "Confirm Deletion",
            f"Are you sure you want to delete the {len(checked_items)} selected items?\n"
            "This will modify the active editor memory. Remember to 'Save All' afterwards to write changes to disk.",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm != QMessageBox.Yes:
            return

        deleted_count = 0
        modified_files = set()

        for item in checked_items:
            file_key = item["file_key"]
            raw_key = item["raw_key"]
            action_type = item["type"]

            data_dict = self.files_data.get(file_key)
            if not data_dict:
                continue

            modified_files.add(file_key)

            if action_type == "part_delete":
                # Final safety override verify
                aid_val = data_dict.get(f"{raw_key}AID", {}).get("value", 0)
                aid_int = self._parse_aid(aid_val)

                if aid_int >= 1 and not self.check_force_installed.isChecked():
                    continue  # Safety block active - skip installed parts

                part_prefix_lower = raw_key.lower()
                # Delete all keys starting with raw_key (the part prefix)
                keys_to_delete = [k for k in data_dict.keys() if k.lower().startswith(part_prefix_lower)]
                for k in keys_to_delete:
                    data_dict.pop(k, None)
                    deleted_count += 1

        # Clear map markers
        for m in self.map_markers:
            self.scene.removeItem(m)
        self.map_markers.clear()

        summary = (
            f"Deletion Complete!\n\n"
            f"- Deleted keys/properties: {deleted_count}\n\n"
            f"Impacted save files: {', '.join(modified_files)}\n\n"
            "Please click 'Save All' in the main File menu to write these changes to disk."
        )
        QMessageBox.information(self, "Cleanup Summary", summary)

        self.results_table.setRowCount(0)
        self.accept()
