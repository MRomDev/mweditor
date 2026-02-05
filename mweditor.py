"""
MWEditor - My Summer Car Save Editor
Rewritten interface from C++ Resource Script to Python (PyQt5)
"""

#from PyQt5.QtWidgets import QApplication
import sys
#from ui.main_window import MainWindow
from ui.main_window_slint import MainWindow


def main():
    #app = QApplication(sys.argv)
    #app.setApplicationName("MWEditor")

#    # Load style sheet
#    with open("style.qss", "r") as f:
#        app.setStyleSheet(f.read())

    window = MainWindow()
    window.ui.run()

    #sys.exit(app.exec_())


if __name__ == '__main__':
    main()