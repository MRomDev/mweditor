from PyQt5.QtWidgets import QDialog, QVBoxLayout, QGroupBox, QLineEdit, QHBoxLayout, QPushButton

class VectorDialog(QDialog):
    """Діалог редагування вектора"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Vector")
        self.setFixedSize(565, 165)  # 323*1.75, 94*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Vector
        vector_group = QGroupBox("Vector ( x , y , z )")
        vector_layout = QVBoxLayout()
        self.vector_input = QLineEdit()
        vector_layout.addWidget(self.vector_input)
        vector_group.setLayout(vector_layout)
        layout.addWidget(vector_group)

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
