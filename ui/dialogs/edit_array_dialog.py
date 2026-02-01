from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTableWidget, QHeaderView, QAbstractItemView, QLabel, QHBoxLayout, QPushButton, QTableWidgetItem, QDialogButtonBox
from PyQt5.QtCore import Qt

class EditArrayDialog(QDialog):
    def __init__(self, initial_data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Array")
        self.resize(500, 400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)

        # Table configuration
        self.table = QTableWidget(0, 1) # Single column: Value
        self.table.setHorizontalHeaderLabels(["Value"])
        self.table.verticalHeader().setVisible(True) # Show row numbers (indices)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(True)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)

        layout.addWidget(self.table)

        # Buttons for Add/Remove
        manipulation_layout = QHBoxLayout()
        self.btn_add = QPushButton("Add Item")
        self.btn_add.clicked.connect(self.add_item)
        manipulation_layout.addWidget(self.btn_add)

        self.btn_remove = QPushButton("Remove Selected")
        self.btn_remove.clicked.connect(self.remove_item)
        manipulation_layout.addWidget(self.btn_remove)
        
        layout.addLayout(manipulation_layout)

        # Populate table
        self.populate_table(initial_data)

        # Instructions
        lbl_info = QLabel("Double-click to edit. Use buttons to add/remove.")
        lbl_info.setStyleSheet("color: #555; margin-top: 5px;")
        layout.addWidget(lbl_info)

        # Dialog Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def populate_table(self, data_list):
        """Populate table with values"""
        self.table.setRowCount(0)
        for value in data_list:
            self.add_row(str(value))

    def add_item(self):
        """Add a new empty row"""
        self.add_row("New Item")
        # Scroll to new item and edit it
        row = self.table.rowCount() - 1
        self.table.scrollToBottom()
        self.table.selectRow(row)

    def add_row(self, value_text):
        row_pos = self.table.rowCount()
        self.table.insertRow(row_pos)
        item_val = QTableWidgetItem(value_text)
        self.table.setItem(row_pos, 0, item_val)

    def remove_item(self):
        """Remove selected row"""
        current_row = self.table.currentRow()
        if current_row >= 0:
            self.table.removeRow(current_row)

    def get_data(self):
        """Return list of values from table"""
        result_data = []
        rows = self.table.rowCount()
        for r in range(rows):
            item = self.table.item(r, 0)
            if item:
                result_data.append(item.text())
            else:
                result_data.append("")
        return result_data
