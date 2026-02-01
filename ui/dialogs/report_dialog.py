from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTabWidget, QLabel, QHBoxLayout, QPushButton
from ui.widgets.bolts_widget import BoltsWidget
from ui.widgets.maintenance_tab import MaintenanceTab
from ui.widgets.tuning_tab import TuningTab
from ui.widgets.fluids_tab import FluidsTab

class ReportDialog(QDialog):
    """Rivett Report Dialog"""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data  # Save data for internal use
        self.setWindowTitle("Rivett Report")
        self.setFixedSize(800, 600)  # Increased size to fit tabs
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Tabs
        self.tabs = QTabWidget()
        self.bolts_tab = BoltsWidget(self.data)
        self.maintenance_tab = MaintenanceTab(self.data)
        self.tuning_tab = TuningTab(self.data)
        self.fluids_tab = FluidsTab(self.data)
        
        self.tabs.addTab(self.bolts_tab, "Bolts and bits")
        self.tabs.addTab(self.maintenance_tab, "Maintenance")
        self.tabs.addTab(self.tuning_tab, "Tuning")
        self.tabs.addTab(self.fluids_tab, "Fluids")
        
        # Connect signals
        self.bolts_tab.data_changed.connect(self.maintenance_tab.refresh)
        
        layout.addWidget(self.tabs)

        # Close button
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        
        # Info label
        info_label = QLabel(
            "Important: Car-parts you can have more than one of are stored in 'items.txt'. "
            "(e.g. battery, sparkplugs etc)"
        )
        info_label.setWordWrap(True)
        button_layout.addWidget(info_label)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def get_data(self):
        """Returns the modified data"""
        # In a real implementation, we would gather changes from widgets
        return self.data
