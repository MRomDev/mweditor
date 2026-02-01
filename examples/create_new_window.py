from PyQt5.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QApplication
import sys

class ExampleDialog(QDialog):
    """Приклад нового діалогового вікна"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Example Window")
        self.resize(300, 200)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        layout.addWidget(QLabel("Це приклад нового вікна."))
        layout.addWidget(QLabel("Ви можете додавати сюди будь-які віджети."))

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

        self.setLayout(layout)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    dialog = ExampleDialog()
    dialog.show()
    sys.exit(app.exec_())
