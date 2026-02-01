from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QDialogButtonBox, QPushButton, QColorDialog
from PyQt5.QtGui import QColor
from es2reader import Color

class EditColorDialog(QDialog):
    def __init__(self, value: Color, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Color")
        self.value = value
        self.inputs = []
        
        layout = QVBoxLayout(self)
        
        # RGBA Spinboxes
        input_layout = QHBoxLayout()
        labels = ["R", "G", "B", "A"]
        vals = [value.r, value.g, value.b, value.a]
        
        for i, label in enumerate(labels):
            input_layout.addWidget(QLabel(label))
            spin = QDoubleSpinBox()
            spin.setRange(0.0, 1.0)
            spin.setDecimals(4)
            spin.setSingleStep(0.1)
            spin.setValue(vals[i])
            input_layout.addWidget(spin)
            self.inputs.append(spin)
        layout.addLayout(input_layout)
        
        # Color Picker Button
        picker_btn = QPushButton("Pick Color")
        picker_btn.clicked.connect(self.pick_color)
        layout.addWidget(picker_btn)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def pick_color(self):
        # Convert current (0-1) to (0-255)
        c = QColor(
            int(self.inputs[0].value() * 255),
            int(self.inputs[1].value() * 255),
            int(self.inputs[2].value() * 255),
            int(self.inputs[3].value() * 255)
        )
        new_c = QColorDialog.getColor(c, self, "Select Color", QColorDialog.ShowAlphaChannel)
        if new_c.isValid():
            self.inputs[0].setValue(new_c.redF())
            self.inputs[1].setValue(new_c.greenF())
            self.inputs[2].setValue(new_c.blueF())
            self.inputs[3].setValue(new_c.alphaF())
            
    def get_data(self):
        return Color(
            self.inputs[0].value(),
            self.inputs[1].value(),
            self.inputs[2].value(),
            self.inputs[3].value()
        )
