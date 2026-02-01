from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QHBoxLayout, QPushButton
from PyQt5.QtCore import Qt

class HelpDialog(QDialog):
    """Діалог довідки"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Help")
        self.setFixedSize(303, 193)  # 173*1.75, 110*1.75
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Message
        message = QLabel(
            "An in-depth guide can be found on the\n"
            "My Summer Car steam community."
        )
        message.setAlignment(Qt.AlignCenter)
        layout.addWidget(message)

        # Buttons
        button_layout = QHBoxLayout()

        guide_btn = QPushButton("Take me there! *")
        button_layout.addWidget(guide_btn)

        close_btn = QPushButton("No thanks!")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        # Note
        note = QLabel("(* opens steam community)")
        note.setAlignment(Qt.AlignCenter)
        layout.addWidget(note)

        self.setLayout(layout)
