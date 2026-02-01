from PyQt5.QtWidgets import QDialog, QVBoxLayout, QGroupBox, QGridLayout, QCheckBox, QLineEdit, QLabel, QHBoxLayout, QPushButton

class CompareOptionsDialog(QDialog):
    """Діалог опцій порівняння"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Compare Options")
        self.setFixedSize(411, 390)  # 235*1.75, 223*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Data types to include
        types_group = QGroupBox("Data types to include")
        types_layout = QGridLayout()

        self.check_transform = QCheckBox("Transform")
        types_layout.addWidget(self.check_transform, 0, 0)

        self.check_float = QCheckBox("Float")
        types_layout.addWidget(self.check_float, 0, 1)

        self.check_string = QCheckBox("String")
        types_layout.addWidget(self.check_string, 0, 2)

        self.check_boolean = QCheckBox("Boolean")
        types_layout.addWidget(self.check_boolean, 0, 3)

        self.check_color = QCheckBox("Color")
        types_layout.addWidget(self.check_color, 1, 0)

        self.check_integer = QCheckBox("Integer")
        types_layout.addWidget(self.check_integer, 1, 1)

        self.check_vector = QCheckBox("Vector3")
        types_layout.addWidget(self.check_vector, 1, 2)

        self.check_unknown = QCheckBox("Unknown")
        types_layout.addWidget(self.check_unknown, 1, 3)

        types_group.setLayout(types_layout)
        layout.addWidget(types_group)

        # Filter
        filter_group = QGroupBox("Only compare keys with names that contain")
        filter_layout = QVBoxLayout()

        self.filter_input = QLineEdit()
        filter_layout.addWidget(self.filter_input)

        filter_layout.addWidget(QLabel("e.g. player"))

        filter_group.setLayout(filter_layout)
        layout.addWidget(filter_group)

        # Misc
        misc_group = QGroupBox("Misc")
        misc_layout = QVBoxLayout()

        self.check_containers = QCheckBox("Include container Datatypes (e.g. List etc.)")
        misc_layout.addWidget(self.check_containers)

        delta_layout = QHBoxLayout()
        delta_layout.addWidget(QLabel("Float delta threshold:"))
        self.delta_input = QLineEdit()
        delta_layout.addWidget(self.delta_input)
        misc_layout.addLayout(delta_layout)

        misc_group.setLayout(misc_layout)
        layout.addWidget(misc_group)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        compare_btn = QPushButton("Compare")
        compare_btn.clicked.connect(self.accept)
        button_layout.addWidget(compare_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)
