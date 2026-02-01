from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QComboBox, QSpinBox, QHBoxLayout, QPushButton

class SpawnItemDialog(QDialog):
    """Діалог спавну предметів"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Spawn item")
        self.setFixedSize(260, 266)  # 149*1.75, 152*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # What to spawn
        layout.addWidget(QLabel("What to spawn?"))
        self.what_combo = QComboBox()
        layout.addWidget(self.what_combo)

        # Where to spawn
        layout.addWidget(QLabel("Where to spawn?"))
        self.where_combo = QComboBox()
        layout.addWidget(self.where_combo)

        # Amount
        layout.addWidget(QLabel("How many to spawn?"))
        self.amount_input = QSpinBox()
        self.amount_input.setMinimum(1)
        self.amount_input.setMaximum(999)
        layout.addWidget(self.amount_input)

        # Buttons
        button_layout = QHBoxLayout()

        apply_btn = QPushButton("Apply")
        apply_btn.setEnabled(False)
        apply_btn.clicked.connect(self.accept)
        button_layout.addWidget(apply_btn)

        discard_btn = QPushButton("Discard")
        discard_btn.clicked.connect(self.reject)
        button_layout.addWidget(discard_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)
