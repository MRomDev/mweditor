from PyQt5.QtWidgets import QWidget, QHBoxLayout, QTableWidget, QVBoxLayout, QGroupBox, QLabel, QGridLayout, QPushButton, QHeaderView, QTableWidgetItem, QAbstractItemView
from PyQt5.QtCore import Qt, pyqtSignal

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
            'vin116': 'camshaft sprocket',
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

class BoltsWidget(QWidget):
    """Bolts Widget"""
    
    data_changed = pyqtSignal()

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.init_ui()
        self.populate_table()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Left side - bolt list
        self.bolt_list = QTableWidget()
        self.bolt_list.setColumnCount(5)
        self.bolt_list.setHorizontalHeaderLabels(["Part name", "Bolts", "Damaged", "Installed", "Stuck"])
        self.bolt_list.setEditTriggers(QAbstractItemView.NoEditTriggers) # Make read-only
        header = self.bolt_list.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        main_layout.addWidget(self.bolt_list, 1)

        # Right side - info and actions
        right_layout = QVBoxLayout()

        # Bolt Overview
        bolt_group = QGroupBox("Bolt Overview:")
        bolt_layout = QVBoxLayout()
        self.bolt_info1 = QLabel("Total Bolts: 0")
        self.bolt_info2 = QLabel("Fastened Bolts: 0")
        self.bolt_info3 = QLabel("Loose Bolts: 0")
        bolt_layout.addWidget(self.bolt_info1)
        bolt_layout.addWidget(self.bolt_info2)
        bolt_layout.addWidget(self.bolt_info3)
        bolt_group.setLayout(bolt_layout)
        right_layout.addWidget(bolt_group)

        # Part Overview
        part_group = QGroupBox("Part Overview:")
        part_layout = QVBoxLayout()
        self.part_info1 = QLabel("Installed Parts: 0 / 0")
        self.part_info2 = QLabel("Fixed Parts: 0")
        self.part_info3 = QLabel("Loose Parts: 0")
        self.part_info4 = QLabel("Damaged Parts: 0")
        self.part_info5 = QLabel("Stuck Parts: 0")
        part_layout.addWidget(self.part_info1)
        part_layout.addWidget(self.part_info2)
        part_layout.addWidget(self.part_info3)
        part_layout.addWidget(self.part_info4)
        part_layout.addWidget(self.part_info5)
        part_group.setLayout(part_layout)
        right_layout.addWidget(part_group)

        # Actions
        actions_group = QGroupBox("Actions:")
        actions_layout = QGridLayout()

        fix_loose_btn = QPushButton("Fix loose bolts")
        fix_loose_btn.clicked.connect(self.fix_loose_bolts)
        actions_layout.addWidget(fix_loose_btn, 0, 0)

        loosen_btn = QPushButton("Loosen all bolts")
        loosen_btn.clicked.connect(self.loosen_bolts)
        actions_layout.addWidget(loosen_btn, 0, 1)

        # Removed unused buttons as requested
        # repair_btn, bodywork_btn, stuck_btn, wiring_btn removed

        note_label = QLabel("Repairing parts doesn't affect wear. See maintenance tab.")
        note_label.setAlignment(Qt.AlignRight)
        note_label.setWordWrap(True)
        actions_layout.addWidget(note_label, 3, 0, 1, 2)

        actions_group.setLayout(actions_layout)
        right_layout.addWidget(actions_group)

        right_layout.addStretch()
        main_layout.addLayout(right_layout)

        self.setLayout(main_layout)
    def fix_loose_bolts(self):
        """Fixes loose bolts"""
        allwithblt = [key[:-3] for key in self.data.keys() if key.lower().endswith("blt")]
        #bolts_data = []
        for key in allwithblt:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                for i, val in enumerate(self.data[f'{key}BLT']['value']):
                    self.data[f'{key}BLT']['value'][i] = "int(8)"
        self.populate_table()
        self.data_changed.emit()

    def loosen_bolts(self):
        """Loosens all bolts"""
        allwithblt = [key[:-3] for key in self.data.keys() if key.lower().endswith("blt")]
        for key in allwithblt:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                for i, val in enumerate(self.data[f'{key}BLT']['value']):
                    self.data[f'{key}BLT']['value'][i] = "int(0)"
        self.populate_table()
        self.data_changed.emit()
    def populate_table(self):
        """Populate table with data"""
        # Need to iterate data and find relevant keys
        # For example, we just add a few rows to match screenshot visually
        allwithblt = [key[:-3] for key in self.data.keys() if key.lower().endswith("blt")]
        bolts_data = []
        for key in allwithblt:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(f"{key} has {len(self.data[f'{key}BLT']['value'])} bolts")
                global_id, local_id = self.process_vin_data(key)
                bolts_size = len(self.data[f'{key}BLT']['value'])
                bolted_bolts_size = self.get_bolted_bolts(self.data[f'{key}BLT']['value'])
                all_bolted = "✓" if bolted_bolts_size == bolts_size else "✗"
                if global_id.lower() in vin_items:
                    bolts_data.append((f"{vin_items[global_id.lower()]} {local_id}", f"{bolted_bolts_size}/{bolts_size}", "-", all_bolted, "-"))
                    #self.add_maintenance_item(i, f"{vin_items[global_id.lower()]} {local_id}", key, 0, 99, True)
                else:
                    #if "oilfiltr" in key.lower():
                    #self.add_maintenance_item(i, f"{global_id} {local_id}", key, 99, 0, True)
                    bolts_data.append((f"{global_id} {local_id}", f"{bolted_bolts_size}/{bolts_size}", "-", all_bolted, "-"))
                    #else:
                        #self.add_maintenance_item(i, f"{global_id} {local_id}", key, 0, 99, True)
        mock_data = [
            ("airfilter", "2/2", "-", "✓", "-"),
            ("alternator", "3/3", "-", "✓", "-"),
            ("amplifier", "2/2", "-", "✓", "-"),
            ("backpanel", "-", "-", "-", "-"),
            ("block", "3/3", "-", "✓", "-"),
        ]

        self.bolt_list.setRowCount(len(bolts_data))
        for i, (name, bolts, damaged, installed, stuck) in enumerate(bolts_data):
            self.bolt_list.setItem(i, 0, QTableWidgetItem(name))
            self.bolt_list.setItem(i, 1, QTableWidgetItem(bolts))
            self.bolt_list.setItem(i, 2, QTableWidgetItem(damaged))
            self.bolt_list.setItem(i, 3, QTableWidgetItem(installed))
            self.bolt_list.setItem(i, 4, QTableWidgetItem(stuck))
    def get_bolted_bolts(self, bolts_data):
        bolted_bolts = 0
        for bolt in bolts_data:
            if bolt.lower() == "int(8)":
                bolted_bolts += 1
        return bolted_bolts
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