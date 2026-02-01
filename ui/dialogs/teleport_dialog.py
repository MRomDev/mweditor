from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QComboBox, QHBoxLayout, QLineEdit, QCheckBox, QPushButton, QMessageBox

class TeleportDialog(QDialog):
    """Dialog for teleporting objects"""

    def __init__(self, files_data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Teleport Object")
        self.setFixedSize(350, 280)
        self.files_data = files_data
        
        # Load custom locations from mwe.ini
        self.locations = {}
        self.load_locations()

        # Prepare transform items
        self.transform_items = {} # Display Name -> Data Dict
        self.populate_transform_items()

        self.init_ui()

    def load_locations(self):
        try:
            with open("mwe.ini", "r", encoding="utf-8") as f:
                lines = f.readlines()
                section = None
                for line in lines:
                    line = line.strip()
                    if not line or line.startswith("//"): continue
                    if line.startswith('#"'):
                        section = line[2:-1]
                        continue
                    
                    if section == "Locations":
                        parts = [p for p in line.split('"') if p.strip()]
                        if len(parts) >= 2:
                            self.locations[parts[0]] = parts[1] # "x, y, z"
        except FileNotFoundError:
            pass

    def populate_transform_items(self):
        # Scan all files for TRANSFORM items
        for filename, data_dict in self.files_data.items():
            for key, item in data_dict.items():
                if item.get("type") == "TRANSFORM":
                    # Use a clean name
                    display_name = key
                    if display_name.lower().endswith("transform"):
                         display_name = display_name[:-9]
                    
                    # Ensure uniqueness if needed, or just overwrite/append suffix
                    # For now assume unique enough or okay to overwrite (simple approach)
                    self.transform_items[display_name] = item

    def init_ui(self):
        layout = QVBoxLayout()
        
        # 1. Select Object to Teleport
        layout.addWidget(QLabel("Object to Teleport:"))
        self.object_combo = QComboBox()
        self.object_combo.setEditable(True) # Allow searching by typing
        self.object_combo.addItems(sorted(self.transform_items.keys()))
        layout.addWidget(self.object_combo)

        # 2. Select Target Location
        layout.addWidget(QLabel("Target Location:"))
        self.target_combo = QComboBox()
        self.target_combo.setEditable(True)
        
        # Populate Target: Special + Locations + Objects
        targets = ["Player (default)", "Custom (Manual Input)"]
        targets.extend([f"[Location] {k}" for k in sorted(self.locations.keys())])
        targets.extend([f"[Object] {k}" for k in sorted(self.transform_items.keys())])
        
        self.target_combo.addItems(targets)
        self.target_combo.currentIndexChanged.connect(self.on_target_changed)
        layout.addWidget(self.target_combo)
        
        # 3. Coordinates Input (for confirmation or manual)
        coord_layout = QHBoxLayout()
        self.input_x = QLineEdit("0.0")
        self.input_y = QLineEdit("0.0")
        self.input_z = QLineEdit("0.0")
        coord_layout.addWidget(QLabel("X:"))
        coord_layout.addWidget(self.input_x)
        coord_layout.addWidget(QLabel("Y:"))
        coord_layout.addWidget(self.input_y)
        coord_layout.addWidget(QLabel("Z:"))
        coord_layout.addWidget(self.input_z)
        layout.addLayout(coord_layout)

        # 4. Height offset
        offset_layout = QHBoxLayout()
        self.offset_input = QLineEdit("0.0")
        offset_layout.addWidget(QLabel("Height offset (+Y):"))
        offset_layout.addWidget(self.offset_input)
        layout.addLayout(offset_layout)

        # 5. Keep rotation
        # self.keep_rotation = QCheckBox("Keep original rotation")
        # layout.addWidget(self.keep_rotation)

        # Buttons
        button_layout = QHBoxLayout()
        apply_btn = QPushButton("Teleport")
        apply_btn.clicked.connect(self.apply_teleport)
        button_layout.addWidget(apply_btn)

        discard_btn = QPushButton("Cancel")
        discard_btn.clicked.connect(self.reject)
        button_layout.addWidget(discard_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def on_target_changed(self):
        txt = self.target_combo.currentText()
        
        x, y, z = 0.0, 0.0, 0.0
        
        if txt.startswith("[Location] "):
            loc_name = txt[11:]
            if loc_name in self.locations:
                try:
                    coords = [float(val.strip()) for val in self.locations[loc_name].split(',')]
                    x = coords[0]
                    if len(coords) > 2:
                        y = coords[1]
                        z = coords[2]
                    else:
                        z = coords[1] # X, Z format? Assume game uses X,Y,Z usually
                except:
                    pass
        elif txt.startswith("[Object] "):
            obj_name = txt[9:]
            if obj_name in self.transform_items:
                t = self.transform_items[obj_name]["value"]
                x, y, z = t.pos.x, t.pos.y, t.pos.z
        elif txt == "Player (default)":
             # Try to find player transform
             # This is tricky because player is in default file usually
             # We can search self.transform_items for "player"
             if "player" in self.transform_items:
                 t = self.transform_items["player"]["value"]
                 x, y, z = t.pos.x, t.pos.y, t.pos.z
        
        self.input_x.setText(str(x))
        self.input_y.setText(str(y))
        self.input_z.setText(str(z))

    def apply_teleport(self):
        obj_name = self.object_combo.currentText()
        if obj_name not in self.transform_items:
            # Maybe user typed something?
            # Identify exact match
            pass
        
        if obj_name in self.transform_items:
            try:
                tx = float(self.input_x.text())
                ty = float(self.input_y.text())
                tz = float(self.input_z.text())
                offset = float(self.offset_input.text())
                
                # Apply
                item_data = self.transform_items[obj_name]
                t = item_data["value"]
                
                t.pos.x = tx
                t.pos.y = ty + offset
                t.pos.z = tz
                
                QMessageBox.information(self, "Success", f"Teleported {obj_name} to ({tx}, {t.pos.y}, {tz})")
                self.accept()
            except ValueError:
                QMessageBox.warning(self, "Error", "Invalid coordinates or offset")
        else:
             QMessageBox.warning(self, "Error", "Selected object not found")
