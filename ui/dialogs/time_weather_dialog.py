from PyQt5.QtWidgets import QDialog, QHBoxLayout, QGroupBox, QVBoxLayout, QLabel, QComboBox, QPushButton, QTableWidget

class TimeWeatherDialog(QDialog):
    """Діалог часу та погоди"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Time and Weather")
        self.setFixedSize(632, 331)  # 361*1.75, 189*1.75
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Actions group
        actions_group = QGroupBox("Actions:")
        actions_layout = QVBoxLayout()

        actions_layout.addWidget(QLabel("Time:  (24-hour clock)"))
        self.time_combo = QComboBox()
        actions_layout.addWidget(self.time_combo)

        actions_layout.addWidget(QLabel("Day:"))
        self.day_combo = QComboBox()
        actions_layout.addWidget(self.day_combo)

        actions_layout.addWidget(QLabel("Weather: (At player)"))
        self.weather_combo = QComboBox()
        actions_layout.addWidget(self.weather_combo)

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

        # Timetable group
        timetable_group = QGroupBox("Timetable:")
        timetable_layout = QVBoxLayout()

        self.timetable = QTableWidget()
        self.timetable.setColumnCount(2)
        self.timetable.setHorizontalHeaderLabels(["Event", "Time"])
        timetable_layout.addWidget(self.timetable)

        timetable_group.setLayout(timetable_layout)
        main_layout.addWidget(timetable_group)

        self.setLayout(main_layout)
