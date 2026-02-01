from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QLineEdit, QHBoxLayout, QPushButton, QCheckBox, QWidget

class AmisOrderDialog(QDialog):
    """Amis Order Dialog"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Amis Order")
        # Size adjusted for style (approx 170x130 DLU * 1.75)
        self.setFixedSize(300, 230)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Price field
        layout.addWidget(QLabel("Price:"))
        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("Enter price (int)")
        self.price_input.textChanged.connect(self.check_inputs)
        layout.addWidget(self.price_input)

        # Items field
        layout.addWidget(QLabel("Items (comma separated IDs):"))
        self.items_input = QLineEdit()
        self.items_input.setPlaceholderText("e.g. FSPOILERb, FSPOILERa, HOODa")
        self.items_input.textChanged.connect(self.check_inputs)
        layout.addWidget(self.items_input)

        # Immediate Delivery Checkbox
        self.instant_cb = QCheckBox("Instant Delivery")
        self.instant_cb.setChecked(True)
        self.instant_cb.stateChanged.connect(self.toggle_delivery_mode)
        layout.addWidget(self.instant_cb)

        # Coordinates Group (Visible if Instant)
        self.coords_widget = QWidget()
        c_layout = QHBoxLayout(self.coords_widget)
        c_layout.setContentsMargins(0, 0, 0, 0)
        self.input_x = QLineEdit("0.0")
        self.input_y = QLineEdit("0.0")
        self.input_z = QLineEdit("0.0")
        c_layout.addWidget(QLabel("X:"))
        c_layout.addWidget(self.input_x)
        c_layout.addWidget(QLabel("Y:"))
        c_layout.addWidget(self.input_y)
        c_layout.addWidget(QLabel("Z:"))
        c_layout.addWidget(self.input_z)
        layout.addWidget(self.coords_widget)

        # Time Group (Visible if Not Instant)
        self.time_widget = QWidget()
        t_layout = QHBoxLayout(self.time_widget)
        t_layout.setContentsMargins(0, 0, 0, 0)
        self.input_time = QLineEdit("0.0")
        t_layout.addWidget(QLabel("Delivery Time (float):"))
        t_layout.addWidget(self.input_time)
        layout.addWidget(self.time_widget)
        
        # Initial state
        self.toggle_delivery_mode()

        # Spacer
        layout.addStretch()

        # Buttons
        button_layout = QHBoxLayout()

        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setEnabled(False)  # Initially disabled
        self.apply_btn.clicked.connect(self.accept)
        button_layout.addWidget(self.apply_btn)

        discard_btn = QPushButton("Discard")
        discard_btn.clicked.connect(self.reject)
        button_layout.addWidget(discard_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def toggle_delivery_mode(self):
        is_instant = self.instant_cb.isChecked()
        self.coords_widget.setVisible(is_instant)
        self.time_widget.setVisible(not is_instant)

    def check_inputs(self):
        """Enable Apply button if both fields are not empty"""
        price_text = self.price_input.text().strip()
        items_text = self.items_input.text().strip()

        # Check if fields are not empty
        if price_text and items_text:
            self.apply_btn.setEnabled(True)
        else:
            self.apply_btn.setEnabled(False)

    def get_data(self):
        """Return entered data"""
        return {
            "price": self.price_input.text(),
            "items": self.items_input.text(),
            "instant": self.instant_cb.isChecked(),
            "x": self.input_x.text(),
            "y": self.input_y.text(),
            "z": self.input_z.text(),
            "time": self.input_time.text()
        }
