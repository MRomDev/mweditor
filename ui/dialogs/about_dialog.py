from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt5.QtCore import Qt

class AboutDialog(QDialog):
    """Діалог про програму"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About")
        self.setFixedSize(303, 201)  # 173*1.75, 115*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Version info
        info_layout = QHBoxLayout()
        info_layout.addStretch()

        version_layout = QVBoxLayout()
        version_layout.addWidget(QLabel("MWEditor v1.0"))
        version_layout.addWidget(QLabel("by durkhaz"))
        info_layout.addLayout(version_layout)

        layout.addLayout(info_layout)

        # Message
        message = QLabel(
            "Please report bugs and leave suggestions\n"
            "to help improve the program!\n\n"
            "Thank you for using MWEditor!"
        )
        message.setAlignment(Qt.AlignCenter)
        layout.addWidget(message)

        # Buttons
        button_layout = QHBoxLayout()

        feedback_btn = QPushButton("Give Feedback*")
        button_layout.addWidget(feedback_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        # Note
        note = QLabel("(* opens steam community thread)")
        note.setAlignment(Qt.AlignCenter)
        layout.addWidget(note)

        self.setLayout(layout)
