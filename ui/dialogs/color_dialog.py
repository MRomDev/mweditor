from PyQt5.QtWidgets import QDialog, QVBoxLayout, QGroupBox, QLineEdit, QHBoxLayout, QPushButton

class ColorDialog(QDialog):
    """Діалог редагування кольору"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Color")
        self.setFixedSize(565, 165)  # 323*1.75, 94*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Color
        color_group = QGroupBox("Color ( r , g , b , a )")
        color_layout = QVBoxLayout()
        self.color_input = QLineEdit()
        color_layout.addWidget(self.color_input)
        color_group.setLayout(color_layout)
        layout.addWidget(color_group)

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
