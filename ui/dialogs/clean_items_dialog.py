from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QComboBox, QHBoxLayout, QPushButton

class CleanItemsDialog(QDialog):
    """Діалог очищення предметів"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Clean items")
        self.setFixedSize(264, 172)  # 151*1.75, 98*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # What to clean
        layout.addWidget(QLabel("What to clean up?"))
        self.clean_combo = QComboBox()
        layout.addWidget(self.clean_combo)

        # Info label
        self.info_label = QLabel("")
        layout.addWidget(self.info_label)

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
