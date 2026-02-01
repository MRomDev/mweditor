from PyQt5.QtWidgets import QDialog, QHBoxLayout, QTableWidget, QVBoxLayout, QGroupBox, QLabel, QGridLayout, QPushButton
from PyQt5.QtCore import Qt

class BoltsDialog(QDialog):
    """Діалог роботи з болтами"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Bolts")
        self.setFixedSize(891, 480)  # 509*1.75, 274*1.75
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Left side - bolt list
        self.bolt_list = QTableWidget()
        self.bolt_list.setColumnCount(3)
        self.bolt_list.setHorizontalHeaderLabels(["Part", "Bolts", "Status"])
        main_layout.addWidget(self.bolt_list, 1)

        # Right side - info and actions
        right_layout = QVBoxLayout()

        # Bolt Overview
        bolt_group = QGroupBox("Bolt Overview:")
        bolt_layout = QVBoxLayout()
        self.bolt_info1 = QLabel("")
        self.bolt_info2 = QLabel("")
        self.bolt_info3 = QLabel("")
        bolt_layout.addWidget(self.bolt_info1)
        bolt_layout.addWidget(self.bolt_info2)
        bolt_layout.addWidget(self.bolt_info3)
        bolt_group.setLayout(bolt_layout)
        right_layout.addWidget(bolt_group)

        # Part Overview
        part_group = QGroupBox("Part Overview:")
        part_layout = QVBoxLayout()
        self.part_info1 = QLabel("")
        self.part_info2 = QLabel("")
        self.part_info3 = QLabel("")
        self.part_info4 = QLabel("")
        part_layout.addWidget(self.part_info1)
        part_layout.addWidget(self.part_info2)
        part_layout.addWidget(self.part_info3)
        part_layout.addWidget(self.part_info4)
        part_group.setLayout(part_layout)
        right_layout.addWidget(part_group)

        # Actions
        actions_group = QGroupBox("Actions:")
        actions_layout = QGridLayout()

        fix_loose_btn = QPushButton("Fix loose bolts")
        actions_layout.addWidget(fix_loose_btn, 0, 0)

        loosen_btn = QPushButton("Loosen all bolts")
        actions_layout.addWidget(loosen_btn, 0, 1)

        repair_btn = QPushButton("Repair all parts")
        actions_layout.addWidget(repair_btn, 1, 0)

        bodywork_btn = QPushButton("Repair bodywork")
        actions_layout.addWidget(bodywork_btn, 1, 1)

        stuck_btn = QPushButton("Fix stuck parts")
        actions_layout.addWidget(stuck_btn, 2, 0)

        wiring_btn = QPushButton("Install wiring")
        actions_layout.addWidget(wiring_btn, 2, 1)

        note_label = QLabel("Repairing parts doesn't affect wear. See maintenance tab.")
        note_label.setAlignment(Qt.AlignRight)
        actions_layout.addWidget(note_label, 3, 0, 1, 2)

        actions_group.setLayout(actions_layout)
        right_layout.addWidget(actions_group)

        right_layout.addStretch()
        main_layout.addLayout(right_layout)

        self.setLayout(main_layout)
