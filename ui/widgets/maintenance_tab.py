from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame, 
    QProgressBar, QPushButton, QGridLayout, QMessageBox, QInputDialog
)
from PyQt5.QtCore import Qt
from ui.localization import translate_vin
class MaintenanceTab(QWidget):
    """Maintenance Tab"""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.widgets = {} # Store widgets to update them later
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Left side - Maintenance list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        self.grid_layout = QGridLayout(scroll_content)
        self.grid_layout.setAlignment(Qt.AlignTop)
        self.grid_layout.setVerticalSpacing(0)
        self.grid_layout.setHorizontalSpacing(10)

        self.populate_list()

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll, 2)

        # Right side - Info
        right_layout = QVBoxLayout()
        info_label = QLabel(
            "Click a value to modify, then press set to apply the change or press fix "
            "to set it to a recommended value.\n\n"
            "This tab displays the condition of various parts.\n"
            "Fluids have been moved to the 'Fluids' tab.\n"
            "Tuning values have been moved to the 'Tuning' tab."
        )
        info_label.setWordWrap(True)
        info_label.setAlignment(Qt.AlignTop)
        right_layout.addWidget(info_label)
        
        main_layout.addLayout(right_layout, 1)

        self.setLayout(main_layout)

    def refresh(self):
        """Updates the list"""
        # Clear existing layout
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        
        self.populate_list()

    def populate_list(self):
        allwithwea = [key[:-3] for key in self.data.keys() if key.lower().endswith("wea")]
        result = {}
        i = 0
        for key in allwithwea:
            if int((self.data[f"{key}WEA"]["value"]) < 99 or "rim" in key.lower()) and f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                result[key] = {"wear": self.data[f"{key}WEA"]["value"], "aid": self.data[f"{key}AID"]["value"]}
                translated_name = translate_vin(key)
                if "oilfiltr" in key.lower():
                    self.add_maintenance_item(i, translated_name, key, 99, 0, True)
                else:
                    self.add_maintenance_item(i, translated_name, key, 0, 99, True)
                i += 1

    def number_map(self, x, in_min, in_max, out_min, out_max):
        return (x - in_min) * (out_max - out_min) / (in_max - in_min) + out_min

    def get_value(self, key):
        """Helper to safely get value from data"""
        if f"{key}WEA" in self.data:
            return self.data[f"{key}WEA"].get("value", 0)
        return 0

    def set_value(self, key, value):
        """Helper to safely set value in data"""
        if f"{key}WEA" in self.data:
            self.data[f"{key}WEA"]["value"] = value
        else:
             # Create if not exists (simple float type)
             self.data[f"{key}WEA"] = {"value": value, "type": "FLOAT"}

    def add_maintenance_item(self, row, name, key, min_val, max_val, has_fix):
        # Value from data
        current_val = self.get_value(key)
        
        try:
            current_val = float(current_val)
        except:
            current_val = 0.0

        # Calculate percentage (simple logic)
        # Special case for OilContamination where lower is better? 
        # Actually usually 100 means good condition in these editors unless verified. 
        # Let's assume standard "Level" logic: current / max * 100
        
        percentage = 0
        #if max_val > 0:
        #    percentage = int((current_val / max_val) * 100)
        percentage = int(self.number_map(current_val, min_val, max_val, 0, 100))

        #print(f"Current value: {name} - {current_val}")
        #print(f"Min value: {min_val}")
        #print(f"Max value: {max_val}")
        #print(f"Percentage: {percentage}")
        # Name
        self.grid_layout.addWidget(QLabel(name), row, 0)
        
        # Progress Bar
        pbar = QProgressBar()
        pbar.setFixedHeight(12)  # Reduced height
        pbar.setValue(percentage)
        self.update_pbar_style(pbar, percentage)
        self.grid_layout.addWidget(pbar, row, 1)
        
        # Value Label (Clickable-ish)
        val_lbl = QPushButton(str(round(current_val, 3)))
        val_lbl.setFlat(True)
        val_lbl.clicked.connect(lambda: self.edit_value(key, pbar, val_lbl, max_val))
        self.grid_layout.addWidget(val_lbl, row, 2)
        
        # Fix Button
        if has_fix:
            btn = QPushButton("fix")
            btn.setFixedWidth(40)
            btn.setFixedHeight(20) # Reduced height
            btn.clicked.connect(lambda: self.fix_item(key, max_val, pbar, val_lbl))
            self.grid_layout.addWidget(btn, row, 3)

    def update_pbar_style(self, pbar, percentage):
        if percentage < 30:
            pbar.setStyleSheet("QProgressBar::chunk { background-color: red; }")
        elif percentage < 70:
            pbar.setStyleSheet("QProgressBar::chunk { background-color: orange; }")
        else:
            pbar.setStyleSheet("QProgressBar::chunk { background-color: green; }")

    def fix_item(self, key, target_val, pbar, val_lbl):
        """Sets the item to its target value"""
        self.set_value(key, target_val)
        
        # Update UI
        val_lbl.setText(str(target_val))
        pbar.setValue(100)
        self.update_pbar_style(pbar, 100)
        
        # Optional: Feedback?
        # print(f"Fixed {key} to {target_val}")

    def edit_value(self, key, pbar, val_lbl, max_val):
        """Allows manual editing of the value"""
        current_val = self.get_value(key)
        new_val, ok = QInputDialog.getDouble(self, "Edit Value", f"Enter new value for {key}:", float(current_val), 0, 10000, 3)
        if ok:
            self.set_value(key, new_val)
            val_lbl.setText(str(round(new_val, 3)))
            
            percentage = 0
            if max_val > 0:
                percentage = int((new_val / max_val) * 100)
            percentage = min(100, max(0, percentage))
            
            pbar.setValue(percentage)
            self.update_pbar_style(pbar, percentage)

    def add_status_item(self, row, name, status, value):
        # Name
        self.grid_layout.addWidget(QLabel(name), row, 0)
        
        # Status Label
        lbl = QLabel(status)
        lbl.setStyleSheet("background-color: green; color: white; padding: 2px;")
        lbl.setAlignment(Qt.AlignCenter)
        self.grid_layout.addWidget(lbl, row, 1)
        
        # Value
        self.grid_layout.addWidget(QLabel(str(value)), row, 2)
    
