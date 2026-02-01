from PyQt5.QtWidgets import QDialog, QVBoxLayout, QCheckBox, QDialogButtonBox, QLabel, QScrollArea, QWidget

class FilterDialog(QDialog):
    def __init__(self, files_visibility, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Filter Files")
        self.files_visibility = files_visibility.copy()
        
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Select files to display:"))
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content_widget = QWidget()
        self.files_layout = QVBoxLayout(content_widget)
        
        self.checkboxes = {}
        for filename, visible in self.files_visibility.items():
            cb = QCheckBox(filename)
            cb.setChecked(visible)
            self.files_layout.addWidget(cb)
            self.checkboxes[filename] = cb
            
        scroll.setWidget(content_widget)
        layout.addWidget(scroll)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def get_visibility(self):
        new_visibility = {}
        for filename, cb in self.checkboxes.items():
            new_visibility[filename] = cb.isChecked()
        return new_visibility
