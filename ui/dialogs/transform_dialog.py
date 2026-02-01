from PyQt5.QtWidgets import QDialog, QVBoxLayout, QGroupBox, QLineEdit, QHBoxLayout, QPushButton, QLabel

class TransformDialog(QDialog):
    """Діалог редагування трансформації"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Transform")
        self.setFixedSize(540, 301)  # 309*1.75, 172*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Location
        loc_group = QGroupBox("Location ( x , y , z )")
        loc_layout = QVBoxLayout()
        self.loc_input = QLineEdit()
        loc_layout.addWidget(self.loc_input)
        loc_group.setLayout(loc_layout)
        layout.addWidget(loc_group)

        # Rotation
        rot_group = QGroupBox("Rotation ( x , y , z )")
        rot_layout = QVBoxLayout()
        self.rot_input = QLineEdit()
        rot_layout.addWidget(self.rot_input)
        rot_group.setLayout(rot_layout)
        layout.addWidget(rot_group)

        # Scale
        sca_group = QGroupBox("Scale ( x , y , z )")
        sca_layout = QVBoxLayout()
        self.sca_input = QLineEdit()
        sca_layout.addWidget(self.sca_input)
        sca_group.setLayout(sca_layout)
        layout.addWidget(sca_group)

        # Layer
        layer_layout = QHBoxLayout()
        layer_layout.addWidget(QLabel("Layer:"))
        self.layer_input = QLineEdit()
        layer_layout.addWidget(self.layer_input)
        layout.addLayout(layer_layout)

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
