from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QDialogButtonBox
from es2reader import Vector3, Vector4

class EditVectorDialog(QDialog):
    def __init__(self, value, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Vector")
        self.value = value
        self.inputs = []
        
        layout = QVBoxLayout(self)
        
        # Determine if Vector3 or Vector4
        is_vec4 = isinstance(value, Vector4)
        labels = ["X", "Y", "Z"]
        if is_vec4:
            labels.append("W")
            
        header_layout = QHBoxLayout()
        for label in labels:
            header_layout.addWidget(QLabel(label))
        layout.addLayout(header_layout)
        
        input_layout = QHBoxLayout()
        current_vals = [value.x, value.y, value.z]
        if is_vec4:
            current_vals.append(value.w)
            
        for val in current_vals:
            spin = QDoubleSpinBox()
            spin.setRange(-1000000.0, 1000000.0)
            spin.setDecimals(4)
            spin.setValue(val)
            input_layout.addWidget(spin)
            self.inputs.append(spin)
        layout.addLayout(input_layout)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def get_data(self):
        vals = [spin.value() for spin in self.inputs]
        if len(vals) == 3:
            return Vector3(*vals)
        elif len(vals) == 4:
            return Vector4(*vals)
        return self.value
