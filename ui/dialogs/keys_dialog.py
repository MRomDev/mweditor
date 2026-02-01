from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QPushButton

class KeysDialog(QDialog):
    """Діалог керування ключами"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Keys")
        self.setFixedSize(359, 331)  # 205*1.75, 189*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Keys list (буде заповнюватись динамічно)
        self.keys_layout = QVBoxLayout()
        layout.addLayout(self.keys_layout)

        layout.addStretch()

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self.accept)
        button_layout.addWidget(ok_btn)

        discard_btn = QPushButton("Discard")
        discard_btn.clicked.connect(self.reject)
        button_layout.addWidget(discard_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)
