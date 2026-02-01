from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTextEdit, QHBoxLayout, QPushButton

class StringEditDialog(QDialog):
    """Діалог редагування масиву/рядка"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Array")
        self.setFixedSize(901, 581)  # 515*1.75, 332*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Text editor
        self.text_edit = QTextEdit()
        layout.addWidget(self.text_edit)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        apply_btn = QPushButton("Apply")
        apply_btn.clicked.connect(self.accept)
        button_layout.addWidget(apply_btn)

        discard_btn = QPushButton("Discard")
        discard_btn.clicked.connect(self.reject)
        button_layout.addWidget(discard_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)
