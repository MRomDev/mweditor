from PyQt5.QtWidgets import QDialog, QHBoxLayout, QGroupBox, QVBoxLayout, QLabel, QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
from PyQt5.QtCore import Qt

class TimeDialog(QDialog):
    """Refactored Time Dialog"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Time")
        self.setFixedSize(700, 400) 
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Actions group (Left)
        actions_group = QGroupBox("Actions:")
        actions_layout = QVBoxLayout()

        actions_layout.addWidget(QLabel("Time: (24-hour clock)"))
        self.time_combo = QComboBox()
        # Populate hours 0-23
        for i in range(24):
             self.time_combo.addItem(str(i))
        actions_layout.addWidget(self.time_combo)

        actions_layout.addWidget(QLabel("Day:"))
        self.day_combo = QComboBox()
        # Days 1-7 in game usually match Mon-Sun
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        self.day_combo.addItems(days)
        actions_layout.addWidget(self.day_combo)

        # Remove Weather logic as requested

        actions_layout.addStretch()

        # Buttons
        button_layout = QHBoxLayout()
        apply_btn = QPushButton("Apply")
        apply_btn.clicked.connect(self.accept)
        button_layout.addWidget(apply_btn)

        discard_btn = QPushButton("Discard")
        discard_btn.clicked.connect(self.reject)
        button_layout.addWidget(discard_btn)

        actions_layout.addLayout(button_layout)
        actions_group.setLayout(actions_layout)
        main_layout.addWidget(actions_group)

        # Timetable group (Right)
        # Columns: Time, Day, Event (as requested)
        timetable_group = QGroupBox("Timetable:")
        timetable_layout = QVBoxLayout()

        self.timetable = QTableWidget()
        self.timetable.setColumnCount(3)
        self.timetable.setHorizontalHeaderLabels(["Time", "Day", "Event"])
        
        # Make read-only
        self.timetable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.timetable.setSelectionBehavior(QAbstractItemView.SelectRows)
        
        # Adjust headers
        header = self.timetable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents) # Time
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents) # Day
        header.setSectionResizeMode(2, QHeaderView.Stretch)          # Event

        timetable_layout.addWidget(self.timetable)
        timetable_group.setLayout(timetable_layout)
        
        main_layout.addWidget(timetable_group)
        main_layout.setStretch(0, 1) # Actions
        main_layout.setStretch(1, 3) # Table wider

        self.setLayout(main_layout)

    def set_data(self, current_time, current_day, timetable_raw_lines):
        """
        Populate dialog with data.
        current_time: int/float or str (hour)
        current_day: int (1=Mon ... 7=Sun)
        timetable_raw_lines: list of raw strings from config section
        """
        # Set Time
        try:
            h = int(float(current_time))
            if 0 <= h <= 23:
                self.time_combo.setCurrentText(str(h))
        except:
            pass

        # Set Day (Map int 1-7 to index 0-6)
        try:
            d = int(float(current_day))
            if 1 <= d <= 7:
                 self.day_combo.setCurrentIndex(d - 1)
        except:
            pass
            
        # Fill Table
        self.fill_timetable(timetable_raw_lines)

    def fill_timetable(self, lines):
        self.timetable.setRowCount(0)
        
        # Expected format from raw lines: "Event Name" "TimeRange" "Days"
        # Example: "PSK" "00 - 24" "Any"
        # We need to parse them.
        
        for line in lines:
            parts = [p for p in line.split('"') if p.strip()]
            if len(parts) >= 3:
                event = parts[0]
                time = parts[1]
                day = parts[2]
                
                row = self.timetable.rowCount()
                self.timetable.insertRow(row)
                
                # Order requested: Time, Day, Event
                self.timetable.setItem(row, 0, QTableWidgetItem(time))
                self.timetable.setItem(row, 1, QTableWidgetItem(day))
                self.timetable.setItem(row, 2, QTableWidgetItem(event))

    def get_data(self):
        """Returns (time_hour_int, day_index_1_based)"""
        t = int(self.time_combo.currentText())
        d = self.day_combo.currentIndex() + 1 # 1-based
        return t, d
