"""
MWEditor - My Summer Car Save Editor
Rewritten interface from C++ Resource Script to Python (PyQt5)
"""

from PyQt5.QtWidgets import QApplication
import sys
import traceback
from ui.main_window import MainWindow


def _excepthook(etype, value, tb):
    """An error in a button, menu or plugin shows a message instead of closing the editor
    (without a hook PyQt5 ends the whole program on any unhandled exception)."""
    text = "".join(traceback.format_exception(etype, value, tb))
    if sys.__stderr__ is not None:          # no console in the built exe
        print(text, file=sys.__stderr__)
    try:
        from PyQt5.QtWidgets import QMessageBox
        box = QMessageBox(QMessageBox.Critical, "My Winter Editor",
                          f"Something went wrong: {etype.__name__}: {value}\n\n"
                          "The editor keeps running. If this repeats, please report it "
                          "(? > Report a Bug...) with the details below.")
        box.setDetailedText(text)
        box.exec_()
    except Exception:
        pass

def main():
    sys.excepthook = _excepthook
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