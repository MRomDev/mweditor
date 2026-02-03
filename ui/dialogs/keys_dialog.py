from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QPushButton

class KeysDialog(QDialog):
    """Діалог керування ключами"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Keys")
        self.setFixedSize(359, 331)  # 205*1.75, 189*1.75
        self.keys = ["bachglotz", "gifu", "home", "rivett"]
        self.key_states = {}
        if isinstance(parent, dict):
            # If data passed directly (not parent widget)
             self.key_states = parent
        
        self.init_ui()

    def set_data(self, data):
        """Set keys state data"""
        self.key_states = data
        self.refresh_list()

    def get_data(self):
        """Return updated dict"""
        return self.key_states

    def init_ui(self):
        """Initialize UI components"""
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)

        # Keys list
        from PyQt5.QtWidgets import QListWidget, QListWidgetItem
        from PyQt5.QtCore import Qt

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        
        # Populate
        self.refresh_list()
        self.list_widget.itemChanged.connect(self.on_item_changed)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        ok_btn = QPushButton("OK")
        ok_btn.setFixedWidth(80)
        ok_btn.clicked.connect(self.accept)
        button_layout.addWidget(ok_btn)

        discard_btn = QPushButton("Discard")
        discard_btn.setFixedWidth(80)
        discard_btn.clicked.connect(self.reject)
        button_layout.addWidget(discard_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def refresh_list(self):
        from PyQt5.QtWidgets import QListWidgetItem
        from PyQt5.QtCore import Qt
        
        self.list_widget.clear()
        for key_name in self.keys:
            item = QListWidgetItem(key_name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            
            # Check state
            is_checked = self.key_states.get(key_name, False)
            item.setCheckState(Qt.Checked if is_checked else Qt.Unchecked)
            
            self.list_widget.addItem(item)

    def on_item_changed(self, item):
        from PyQt5.QtCore import Qt
        key = item.text()
        self.key_states[key] = (item.checkState() == Qt.Checked)

