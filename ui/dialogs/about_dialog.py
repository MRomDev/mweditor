from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt5.QtCore import Qt

class AboutDialog(QDialog):
    """Діалог про програму"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About")
        self.setMinimumWidth(320)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Version info
        info_layout = QHBoxLayout()
        info_layout.addStretch()

        version_layout = QVBoxLayout()
        from ui.version import APP_VERSION, BUILD, BUILD_DATE
        version_layout.addWidget(QLabel(f"MWEditor v{APP_VERSION}"))
        version_layout.addWidget(QLabel(f"Build {BUILD} ({BUILD_DATE})" if BUILD else "Run from source"))
        version_layout.addWidget(QLabel("by MRomDev"))
        credit = QLabel("UI based on MSCEditor by durkhaz")
        credit.setStyleSheet("color: gray;")
        version_layout.addWidget(credit)
        license_label = QLabel("Licensed under GPL-3.0")
        license_label.setStyleSheet("color: gray;")
        version_layout.addWidget(license_label)
        info_layout.addLayout(version_layout)
        info_layout.addStretch()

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
        feedback_btn.clicked.connect(self.open_feedback)
        button_layout.addWidget(feedback_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        # Note
        note = QLabel("(* opens the issue page on GitHub)")
        note.setAlignment(Qt.AlignCenter)
        layout.addWidget(note)

        self.setLayout(layout)
        self.setFixedSize(self.sizeHint())        # fits the text, whatever the font

    def open_feedback(self):
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices
        from ui.version import ISSUES_URL
        QDesktopServices.openUrl(QUrl(ISSUES_URL))
