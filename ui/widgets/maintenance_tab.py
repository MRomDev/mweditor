from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame, 
    QProgressBar, QPushButton, QGridLayout, QMessageBox, QInputDialog
)
from PyQt5.QtCore import Qt
vin_items = {
            'fspoilera0': 'fron spoiler a',
            'fspoilerb0': 'fron spoiler b',
            'gearbox5spd': '5spd trans(b)',
            'rim13steela0': 'rim 13 steel',
            'rim14golda0': 'rim 14 gold',
            'rim14octoa0': 'rim 14 octo',
            'rim14slota0': 'rim 14 slot',
            'rim14slxa0': 'rim 14 slx',
            'rim14spokea0': 'rim 14 spoke',
            'rim14spokeua0': 'rim 14 spoke used',
            'rim14steela0': 'rim 14 steel offset',
            'rim14steelb0': 'rim 14 steel',
            'rim14turbinea0': 'rim 14 turbine',
            'rim15alloystara0': 'rim 15 alloy star',
            'rim15corrisracinga0': 'rim 15 corris racing',
            'rim15rallya0': 'rim 15 rally',
            'rspoilera0': 'rear spoiler a',
            'rspoilerb0': 'rear spoiler b',
            'rspoilerc0': 'rear spoiler c',
            'rspoilerd0': 'rear spoiler d',
            'vin101': 'engine block',
            'vin102': 'crankshaft(b)',
            'vin103': 'piston(b)',
            'vin104': 'main bearing(b)',
            'vin105': 'crankshaft pulley',
            'vin106': 'oilpan',
            'vin107': 'timing belt(b)',
            'vin108': 'timing belt cover',
            'vin109': 'auxiliary shaft sprocket',
            'vin110': 'auxiliary shaft(b)',
            'vin111': 'cylinder head',
            'vin113': '1bcarb',
            'vin114': 'exhaust manifold',
            'vin114b': 'exhaust manifold(GT)',
            'vin115': 'camshaft(b)',
            'vin117': 'rocker(b)',
            'vin118': 'rocker cover',
            'vin119': 'rear plate',
            'vin120': 'flywheel',
            'vin121': 'clutch disk(b)',
            'vin122': 'pressure plate',
            'vin123': 'clutch cover plate',
            'vin124': '4spd trans(b)',
            'vin125': 'fuel pump(b)',
            'vin126': 'water pump(b)',
            'vin127': 'water pump pulley',
            'vin128': 'thermostat housing',
            'vin129': 'thermostat(b)',
            'vin130': 'starter(b)',
            'vin131': 'distributor(b)',
            'vin132': 'oil pump(b)',
            'vin133': 'alternator(b)',
            'vin134': 'headgasket(b)',
            'vin135': 'air filter',
            'vin136': 'automatic gearbox',
            'vin137': 'fan',
            'vin138': 'flexplate',
            'vin201': 'radiator(b)',
            'vin202': 'radiator hose top',
            'vin203': 'radiator hose bottom',
            'vin204': 'fuel tank',
            'vin205': 'wiper motor(b)',
            'vin206': 'power brake(b)',
            'vin207': 'power brake lines',
            'vin208': 'clutch cable(b)',
            'vin209': 'steering rack(b)',
            'vin210': 'steering shaft',
            'vin211': 'steering column',
            'vin212': 'ignition coil(b)',
            'vin213': 'front exhaust pipe long',
            'vin213b': 'front exhaust pipe short',
            'vin214': 'rear exhaust pipe',
            'vin215': 'heater box(b)',
            'vin216': 'heater hose (inlet)',
            'vin217': 'heater hose (outlet)',
            'vin218': 'gearbox carrier',
            'vin219': 'exhaust muffler',
            'vin220': 'brake master cylinder',
            'vin221': 'brake lines',
            'vin301': 'front lower control arm',
            'vin302': 'front upper control arm',
            'vin305': 'front left brake assembly',
            'vin306': 'front right brake assembly',
            'vin307': 'front link left',
            'vin308': 'front link right',
            'vin309': 'rear lower control arm',
            'vin310': 'rear upper control arm',
            'vin311': 'rear axle',
            'vin312': 'front shock absorber(b)',
            'vin313': 'rear shock absorber(b)',
            'vin315': 'driveshaft(b)',
            'vin319': 'spring',
            'vin401': 'front left headlight',
            'vin402': 'front right headlight',
            'vin403': 'rear light right',
            'vin404': 'rear light left',
            'vin405': 'front bumper triangular steel(L)',
            'vin405b': 'front bumper with plastic(LX)',
            'vin405c': 'front bumper(GT)',
            'vin406': 'rear bumper steel(L)',
            'vin406b': 'rear bumper with plastic(LX)',
            'vin407': 'door left',
            'vin408': 'door right',
            'vin409': 'fender right',
            'vin410': 'fender left',
            'vin411': 'hood',
            'vin412': 'trunk with black line',
            'vin412b': 'trunk normal',
            'vin412c': 'trunk(GT)',
            'vin413': 'grille painted black(L)',
            'vin413b': 'grille chrome/black(LX)',
            'vin413c': 'radiator grille with triangular piece(SLX)',
            'vin413d': 'radiator grille large painted(GT)',
            'vin501': 'pedal box manual',
            'vin502': 'gear lever 4spd',
            'vin502b': 'gear lever(GT)',
            'vin503': 'hand brake lever',
            'vin504': 'steering wheel(L/LX)',
            'vin504b': 'steering wheel(SLX/GT)',
            'vin505': 'dashboard',
            'vin506': 'inst. panel(L)',
            'vin506b': 'inst. panel with clock(LX/SLX)',
            'vin506c': 'inst. panel with tacho(SLX/GT)',
            'vin507': 'radio',
            'vin508': 'dash top cover',
            'vin509': 'dash bottom cover',
            'vin510': 'column shroud left',
            'vin511': 'column shroud right',
            'vin512': 'parcel shelf',
            'vin513': 'driver seat',
            'vin513b': 'driver seat bucket',
            'vin514': 'passenger seat',
            'vin514b': 'passenger seat bucket',
            'vin515': 'rear seat bench',
            'vin516': 'rear seat back',
            'vin517': 'fresh air duct',
            'vin518': 'ventilation box',
            'vin519': 'pedal box automatic',
            'vin520': 'shifter automatic',
            'vin521': 'center console'
}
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
                global_id, local_id = self.process_vin_data(key)
                if global_id.lower() in vin_items:
                    self.add_maintenance_item(i, f"{vin_items[global_id.lower()]} {local_id}", key, 0, 99, True)
                else:
                    if "oilfiltr" in key.lower():
                        self.add_maintenance_item(i, f"{global_id} {local_id}", key, 99, 0, True)
                    else:
                        self.add_maintenance_item(i, f"{global_id} {local_id}", key, 0, 99, True)
                i += 1

    def number_map(self, x, in_min, in_max, out_min, out_max):
        return (x - in_min) * (out_max - out_min) / (in_max - in_min) + out_min

    def process_vin_data(self, key):
        global_id = ""
        local_id = ""
        clean_key = ""
        # 1. Filter: must end with "wea" (case insensitive)
        if key.lower().endswith("wea"):
            clean_key = key[:-3]
        else:
            clean_key = key
        # 2. Logic for VIN types
        if key.upper().startswith("VIN"):
            # Check if 7th char (index 6) is letter
            # First check if string has 7 chars
            if len(clean_key) >= 7 and clean_key[6].isalpha():
                split_idx = 7  # Type vin506c
                # print(1)
            else:
                split_idx = 6  # Type vin117
                # print(2)
                
            global_id = clean_key[:split_idx]
            local_id = clean_key[split_idx:]
            
        # 3. Logic for all other types (e.g. FSPOILER)
        else:
            # print(3)
            idx = len(clean_key)
            while idx > 0 and clean_key[idx-1].isdigit():
                idx -= 1
            global_id = clean_key[:idx]
            local_id = clean_key[idx:]
            
        
        return global_id, local_id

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
    
