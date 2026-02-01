from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTableWidget, QLabel, QHBoxLayout, QPushButton

class ContainerDialog(QDialog):
    """Діалог редагування контейнера"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Array")
        self.setFixedSize(901, 581)  # 515*1.75, 332*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Container list
        self.container_list = QTableWidget()
        self.container_list.setColumnCount(3)
        self.container_list.setHorizontalHeaderLabels(["Index", "Type", "Value"])
        layout.addWidget(self.container_list)

        # Info label
        info_label = QLabel(
            "Click on an entry to modify it, then hit set. To add or remove entries, click on the index.")
        layout.addWidget(info_label)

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
