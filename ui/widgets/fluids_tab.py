from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, 
    QPushButton, QGridLayout, QInputDialog
)
from PyQt5.QtCore import Qt

class FluidsTab(QWidget):
    """Fluids Tab"""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Left side - Fluids list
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
            "Click on a value to edit it.\n\n"
            "Capacities (from the game):\n"
            "- Fuel tank: 54 L, fuel cell: 19 L\n"
            "- Engine oil: 3.7 L. Less oil = more engine wear all the time,"
            " so keep it full.\n"
            "- Oil contamination: 0 (fresh) - 100. Dirty oil makes the engine wear"
            " a little faster (about +10% at 100). The oil filter stops cleaning"
            " when it is full of dirt.\n"
            "- Coolant: 8.5 L. More coolant cools better; under 70 C the"
            " thermostat stays closed, over 95 C the engine overheats.\n"
            "- Brake fluid: 1.0 L per master cylinder\n"
            "- Gearbox oil (ATF): 6.3 L\n"
            "\nValues above the capacity are cut to it by the game."
        )
        info_label.setWordWrap(True)
        info_label.setAlignment(Qt.AlignTop)
        right_layout.addWidget(info_label)
        
        main_layout.addLayout(right_layout, 1)

        self.setLayout(main_layout)

    def populate_list(self):
        # Name, Key, Good Range (min, max) or None
        fluids = [
            ("Fuel level", "FuelLevel", (1.0, 54.0)),
            ("Fuel cell level", "FuelCellLevel", (1.0, 19.0)),
            ("Engine oil level", "OilLevel", (3.0, 3.7)),
            ("Engine oil contamination", "OilCondition", (0.0, 50.0)),
            ("Coolant level", "CoolantLevel", (7.0, 8.5)),
            ("Brake fluid", "BrakeFluid", (0.8, 1.0)),
            ("Gearbox oil (ATF)", "ATFluid", (5.5, 6.3)),
        ]

        for row, (name, key, good_range) in enumerate(fluids):
            self.add_fluid_item(row, name, key, good_range)

    def add_fluid_item(self, row, name, key, good_range):
        # Name
        self.grid_layout.addWidget(QLabel(name), row, 0)
        
        # Status Label
        status_lbl = QLabel()
        status_lbl.setAlignment(Qt.AlignCenter)
        self.grid_layout.addWidget(status_lbl, row, 1)

        # Value Button (Editable)
        current_val = self.get_value(key)
        # print(f"{key}: {current_val}")
        val_btn = QPushButton(str(round(float(current_val), 3)))
        val_btn.setStyleSheet("text-align: left; padding: 2px;")
        val_btn.clicked.connect(lambda: self.edit_value(key, val_btn, status_lbl, good_range))
        self.grid_layout.addWidget(val_btn, row, 2)
        
        # Set initial status
        self.update_status(current_val, status_lbl, good_range)

    def update_status(self, value, label, good_range):
        if good_range is None:
            label.setText("") # Empty text for disabled status
            label.setStyleSheet("")
            return

        try:
            val = float(value)
            min_v, max_v = good_range
            if min_v <= val <= max_v:
                label.setText("Good")
                label.setStyleSheet("background-color: green; color: white; padding: 2px;")
            else:
                label.setText("Bad")
                label.setStyleSheet("background-color: red; color: white; padding: 2px;")
        except:
            label.setText("Unknown")
            label.setStyleSheet("background-color: gray; color: white;")

    def get_value(self, key):
        if key == "FuelLevel":
            return self.get_fuel_level()
        if key == "FuelCellLevel":
            return self.get_fuel_cell_level()
        elif key == "OilLevel":
            return self.get_oil_level()
        elif key == "OilCondition":
            return self.get_oil_condition()
        elif key == "CoolantLevel":
            return self.get_coolant_level()
        elif key == "BrakeFluid":
            return self.get_brake_fluid()
        elif key == "ATFluid":
            return self.get_at_fluid()
        return 0

    def get_fuel_level(self):
        fueltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin204")]
        for key in fueltanks:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DAT"]["value"])
                return self.data[f"{key}DAT"]["value"]
        return 0
    
    def get_fuel_cell_level(self):
        fueltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("fuelcell190")]
        for key in fueltanks:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DAT"]["value"])
                return self.data[f"{key}DAT"]["value"]
        return 0

    def get_oil_level(self):
        oiltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin106")]
        for key in oiltanks:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DT2"]["value"])
                return self.data[f"{key}DT2"]["value"]
        return 0

    def get_oil_condition(self):
        oiltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin106")]
        for key in oiltanks:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DT1"]["value"])
                return self.data[f"{key}DT1"]["value"]
        return 0

    def get_coolant_level(self):
        coolanttanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin201") or key.lower().startswith("radiator"))]
        for key in coolanttanks:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DAT"]["value"])
                return self.data[f"{key}DAT"]["value"]
        return 0

    def get_brake_fluid(self):
        brakefluidtanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin206") or key.lower().startswith("vin220"))]
        for key in brakefluidtanks:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DT1"]["value"])
                return self.data[f"{key}DT1"]["value"]
        return 0

    def get_at_fluid(self):
        atfluidtanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin136")]
        for key in atfluidtanks:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DT2"]["value"])
                return self.data[f"{key}DT2"]["value"]
        return 0

    def set_value(self, key, value):
        if key == "FuelLevel":
            fueltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin204")]
            for key in fueltanks:
                if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                    self.data[f"{key}DAT"]["value"] = value
        if key == "FuelCellLevel":
            fueltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("fuelcell190")]
            for key in fueltanks:
                if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                    self.data[f"{key}DAT"]["value"] = value
        if key == "OilLevel":
            oiltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin106")]
            for key in oiltanks:
                if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                    self.data[f"{key}DT2"]["value"] = value
        if key == "OilCondition":
            oiltanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin106")]
            for key in oiltanks:
                if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                    self.data[f"{key}DT1"]["value"] = value
        if key == "CoolantLevel":
            coolanttanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin201") or key.lower().startswith("radiator"))]
            for key in coolanttanks:
                if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                    self.data[f"{key}DAT"]["value"] = value
        if key == "BrakeFluid":
            brakefluidtanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin206") or key.lower().startswith("vin220"))]
            for key in brakefluidtanks:
                if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                    self.data[f"{key}DT1"]["value"] = value
        if key == "ATFluid":
            atfluidtanks = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin136")]
            for key in atfluidtanks:
                if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                    self.data[f"{key}DT2"]["value"] = value

    def edit_value(self, key, button, status_label, good_range):
        current_val = self.get_value(key)
        
        new_val, ok = QInputDialog.getDouble(self, "Edit Value", f"Enter new value for {key}:", float(current_val), 0, 10000, 3)
        if ok:
            self.set_value(key, new_val)
            button.setText(str(round(new_val, 3)))
            self.update_status(new_val, status_label, good_range)
