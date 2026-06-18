from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QCheckBox,
    QTreeWidget, QTreeWidgetItem, QPushButton, QMenu, QProgressBar, QMessageBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QCursor
from ui.dialogs.teleport_dialog import TeleportDialog
from ui.dialogs.report_generator_dialog import ReportGeneratorDialog
from ui.config_manager import ConfigManager

class PartsReviewDialog(QDialog):
    """Dialog for reviewing part wear and teleporting them"""

    def __init__(self, files_data, parent=None):
        super().__init__(parent)
        self.files_data = files_data
        self.config_manager = ConfigManager()
        self.setWindowTitle("Parts Review")
        self.resize(800, 600)

        # Load preset locations from config
        self.locations = {}
        self.load_locations()

        self.init_ui()
        self.populate_tree()

    def load_locations(self):
        items = self.config_manager.get_locations()
        for item in items:
            self.locations[item["name"]] = item["coords"]

    def init_ui(self):
        layout = QVBoxLayout()

        # 1. Search Bar
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search Part:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Type to filter parts...")
        self.search_input.textChanged.connect(self.filter_tree)
        search_layout.addWidget(self.search_input)

        self.hide_100_checkbox = QCheckBox("Hide 100% Condition")
        self.hide_100_checkbox.stateChanged.connect(self.filter_tree)
        search_layout.addWidget(self.hide_100_checkbox)

        layout.addLayout(search_layout)

        # 2. Tree Widget
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Part Name", "Wear", "Progress"])
        self.tree.setColumnWidth(0, 400)
        self.tree.setColumnWidth(1, 100)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_context_menu)
        layout.addWidget(self.tree)

        # 3. Bottom controls
        bottom_layout = QHBoxLayout()
        info_lbl = QLabel("Right-click on a part to teleport it.")
        bottom_layout.addWidget(info_lbl)
        bottom_layout.addStretch()

        report_btn = QPushButton("Generate Report")
        report_btn.clicked.connect(self.generate_report)
        bottom_layout.addWidget(report_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        bottom_layout.addWidget(close_btn)
        layout.addLayout(bottom_layout)

        self.setLayout(layout)

    def process_vin_data(self, key):
        # Match logic from MaintenanceTab
        global_id = ""
        local_id = ""
        clean_key = key
        if key.lower().endswith("wea"):
            clean_key = key[:-3]

        if key.upper().startswith("VIN"):
            if len(clean_key) >= 7 and clean_key[6].isalpha():
                split_idx = 7
            else:
                split_idx = 6
            global_id = clean_key[:split_idx]
            local_id = clean_key[split_idx:]
        else:
            idx = len(clean_key)
            while idx > 0 and clean_key[idx-1].isdigit():
                idx -= 1
            global_id = clean_key[:idx]
            local_id = clean_key[idx:]
        return global_id, local_id

    def translate_name(self, prefix):
        if hasattr(self.parent(), 'translate_vin'):
            return self.parent().translate_vin(prefix)
        return prefix

    def find_transform_item(self, prefix):
        for filename, file_data in self.files_data.items():
            for key in file_data:
                # Check case-insensitively
                if key.lower() in [f"{prefix.lower()}pos", f"{prefix.lower()}transform"]:
                    if file_data[key].get("type") == "TRANSFORM":
                        return file_data[key]
        return None

    def populate_tree(self):
        self.tree.clear()
        
        # 1. Collect all wear items
        groups = {} # {global_id: [(part_key, current_val, filename)]}
        
        for filename, file_data in self.files_data.items():
            for key, item in file_data.items():
                if key.lower().endswith("wea"):
                    try:
                        val = float(item.get("value", 0))
                    except:
                        val = 0.0
                    prefix = key[:-3]
                    global_id, local_id = self.process_vin_data(prefix)
                    
                    if global_id not in groups:
                        groups[global_id] = []
                    groups[global_id].append((key, val, filename, prefix, local_id))
        
        # 2. Build tree nodes
        sorted_groups = sorted(groups.keys(), key=lambda g: self.translate_name(g).lower())
        
        for g_id in sorted_groups:
            items = groups[g_id]
            
            # Translate group name
            g_name = self.translate_name(g_id)
            
            if len(items) == 1:
                # Single item - show directly as top level leaf node
                key, val, fname, prefix, local_id = items[0]
                item_node = QTreeWidgetItem(self.tree)
                self.setup_item_node(item_node, g_name, key, val, prefix)
            else:
                # Multiple items - group them
                group_node = QTreeWidgetItem(self.tree)
                group_node.setText(0, g_name)
                # Sort child items by local_id (e.g. a, b, c, 1, 2)
                sorted_items = sorted(items, key=lambda x: x[4])
                for key, val, fname, prefix, local_id in sorted_items:
                    child_node = QTreeWidgetItem(group_node)
                    # For child nodes, show name with local id (e.g. "Piston a")
                    child_name = self.translate_name(prefix)
                    self.setup_item_node(child_node, child_name, key, val, prefix)
                    
        self.tree.expandAll()

    def setup_item_node(self, node, display_name, key, val, prefix):
        node.setText(0, display_name)
        node.setText(1, f"{val:.1f}")
        node.setData(0, Qt.UserRole, key) # Store the raw wear key

        # Create progress bar
        pbar = QProgressBar()
        pbar.setFixedHeight(12)
        
        # Calculate percentage (0 to 100)
        percentage = 0
        if "oilfiltr" in prefix.lower():
            percentage = int((99 - val) / 99 * 100)
        else:
            percentage = int(val / 99 * 100)
        percentage = max(0, min(100, percentage))
        
        pbar.setValue(percentage)
        
        # Styling
        if percentage < 30:
            pbar.setStyleSheet("QProgressBar::chunk { background-color: red; }")
        elif percentage < 70:
            pbar.setStyleSheet("QProgressBar::chunk { background-color: orange; }")
        else:
            pbar.setStyleSheet("QProgressBar::chunk { background-color: green; }")
            
        self.tree.setItemWidget(node, 2, pbar)

    def filter_tree(self):
        text = self.search_input.text().lower()
        hide_100 = self.hide_100_checkbox.isChecked()
        for i in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(i)
            if parent.childCount() > 0:
                parent_match = text in parent.text(0).lower()
                any_child_visible = False
                for j in range(parent.childCount()):
                    child = parent.child(j)
                    child_match = text in child.text(0).lower()
                    pbar = self.tree.itemWidget(child, 2)
                    is_100 = pbar.value() == 100 if pbar else False
                    
                    if (parent_match or child_match) and not (hide_100 and is_100):
                        child.setHidden(False)
                        any_child_visible = True
                    else:
                        child.setHidden(True)
                parent.setHidden(not any_child_visible)
                if any_child_visible and text:
                    parent.setExpanded(True)
            else:
                match = text in parent.text(0).lower()
                pbar = self.tree.itemWidget(parent, 2)
                is_100 = pbar.value() == 100 if pbar else False
                
                if match and not (hide_100 and is_100):
                    parent.setHidden(False)
                else:
                    parent.setHidden(True)

    def show_context_menu(self, point):
        item = self.tree.itemAt(point)
        if not item:
            return

        part_key = item.data(0, Qt.UserRole)
        if not part_key:
            return

        prefix = part_key[:-3]
        transform_item = self.find_transform_item(prefix)

        menu = QMenu(self)
        title_action = menu.addAction(f"Part: {item.text(0)}")
        title_action.setEnabled(False)
        menu.addSeparator()

        if transform_item:
            teleport_player_action = menu.addAction("Teleport to Player (+0.5m Y)")

            # Submenu for locations
            locations_menu = menu.addMenu("Teleport to Location")
            loc_actions = {}
            for loc_name in sorted(self.locations.keys()):
                loc_actions[locations_menu.addAction(loc_name)] = loc_name

            open_teleport_dialog_action = menu.addAction("Open in Teleport Dialog...")
            show_on_map_action = menu.addAction("Show on Map")

            action = menu.exec_(self.tree.mapToGlobal(point))

            if action == teleport_player_action:
                self.teleport_to_player(prefix)
            elif action == open_teleport_dialog_action:
                self.open_in_teleport_dialog(prefix)
            elif action == show_on_map_action:
                self.show_on_map(prefix)
            elif action in loc_actions:
                loc_name = loc_actions[action]
                self.teleport_to_location(prefix, loc_name)
        else:
            no_trans_action = menu.addAction("No transform coordinates found for this item")
            no_trans_action.setEnabled(False)
            menu.exec_(self.tree.mapToGlobal(point))

    def show_on_map(self, prefix):
        transform_item_data = self.find_transform_item(prefix)
        if transform_item_data:
            transform_key = None
            for filename, file_data in self.files_data.items():
                for key, item in file_data.items():
                    if key.lower() in [f"{prefix.lower()}pos", f"{prefix.lower()}transform"] and item == transform_item_data:
                        transform_key = key
                        break
                if transform_key:
                    break
            
            if transform_key:
                if hasattr(self.parent(), 'show_map_dialog'):
                    self.parent().show_map_dialog(focus_transform_key=transform_key)

    def teleport_to_player(self, prefix):
        player_transform = None
        for filename, file_data in self.files_data.items():
            for key, item in file_data.items():
                if key.lower() in ["player", "playertransform"] and item.get("type") == "TRANSFORM":
                    player_transform = item["value"]
                    break
            if player_transform:
                break

        if not player_transform:
            QMessageBox.warning(self, "Error", "Player transform coordinates not found in loaded save files.")
            return

        item_transform_data = self.find_transform_item(prefix)
        if not item_transform_data:
            QMessageBox.warning(self, "Error", f"Transform data not found for {prefix}")
            return

        t = item_transform_data["value"]
        t.pos.x = player_transform.pos.x
        t.pos.y = player_transform.pos.y + 0.5
        t.pos.z = player_transform.pos.z

        QMessageBox.information(self, "Success", f"Teleported {self.translate_name(prefix)} to Player position.")
        if hasattr(self.parent(), 'update_list'):
            self.parent().update_list()

    def teleport_to_location(self, prefix, loc_name):
        coords_str = self.locations.get(loc_name)
        if not coords_str:
            return

        try:
            coords = [float(val.strip()) for val in coords_str.split(',')]
            x = coords[0]
            y = coords[1] if len(coords) > 2 else 0.0
            z = coords[2] if len(coords) > 2 else coords[1]
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to parse location coordinates for {loc_name}.")
            return

        item_transform_data = self.find_transform_item(prefix)
        if not item_transform_data:
            QMessageBox.warning(self, "Error", f"Transform data not found for {prefix}")
            return

        t = item_transform_data["value"]
        t.pos.x = x
        t.pos.y = y + 0.2
        t.pos.z = z

        QMessageBox.information(self, "Success", f"Teleported {self.translate_name(prefix)} to {loc_name}.")
        if hasattr(self.parent(), 'update_list'):
            self.parent().update_list()

    def open_in_teleport_dialog(self, prefix):
        dialog = TeleportDialog(self.files_data, self.parent())
        dialog.object_combo.setCurrentText(prefix)
        if dialog.exec_() == QDialog.Accepted:
            if hasattr(self.parent(), 'update_list'):
                self.parent().update_list()

    def generate_report(self):
        dialog = ReportGeneratorDialog(self.files_data, self)
        dialog.exec_()
