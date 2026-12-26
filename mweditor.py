"""
MWEditor - My Summer Car Save Editor
Rewritten interface from C++ Resource Script to Python (PyQt5)
"""

from PyQt5.QtWidgets import QApplication
import sys
from ui.main_window import MainWindow

def main():
    if sys.platform == "win32":
        # own taskbar entry and icon, also when run from source with python.exe
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MRomDev.MWEditor")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("MWEditor")
    from ui.app_icon import app_icon
    icon = app_icon()
    if icon is not None:
        app.setWindowIcon(icon)          # every window and dialog

#    # Load style sheet
#    with open("style.qss", "r") as f:
#        app.setStyleSheet(f.read())

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()