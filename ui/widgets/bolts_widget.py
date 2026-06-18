from PyQt5.QtWidgets import QWidget, QHBoxLayout, QTableWidget, QVBoxLayout, QGroupBox, QLabel, QGridLayout, QPushButton, QHeaderView, QTableWidgetItem, QAbstractItemView
from PyQt5.QtCore import Qt, pyqtSignal
from ui.localization import translate_vin, process_vin_data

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
        allwithblt = [key[:-3] for key in self.data.keys() if key.lower().endswith("blt")]
        bolts_data = []
        for key in allwithblt:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                translated_name = translate_vin(key)
                bolts_size = len(self.data[f'{key}BLT']['value'])
                bolted_bolts_size = self.get_bolted_bolts(self.data[f'{key}BLT']['value'])
                all_bolted = "✓" if bolted_bolts_size == bolts_size else "✗"
                bolts_data.append((translated_name, f"{bolted_bolts_size}/{bolts_size}", "-", all_bolted, "-"))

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