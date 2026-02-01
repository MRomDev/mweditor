from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QDialogButtonBox, QGroupBox, QLineEdit
from es2reader import Transform, Vector3, Vector4

class EditTransformDialog(QDialog):
    def __init__(self, value: Transform, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Transform")
        self.value = value
        
        layout = QVBoxLayout(self)
        
        # Position
        pos_group = QGroupBox("Position")
        pos_layout = QHBoxLayout()
        self.pos_inputs = self._create_vector_inputs(value.pos, pos_layout)
        pos_group.setLayout(pos_layout)
        layout.addWidget(pos_group)
        
        # Rotation
        rot_group = QGroupBox("Rotation")
        rot_layout = QHBoxLayout()
        self.rot_inputs = self._create_vector_inputs(value.rot, rot_layout, is_vec4=True)
        rot_group.setLayout(rot_layout)
        layout.addWidget(rot_group)
        
        # Scale
        scale_group = QGroupBox("Scale")
        scale_layout = QHBoxLayout()
        self.scale_inputs = self._create_vector_inputs(value.scale, scale_layout)
        scale_group.setLayout(scale_layout)
        layout.addWidget(scale_group)
        
        # Layer
        layer_layout = QHBoxLayout()
        layer_layout.addWidget(QLabel("Layer:"))
        self.layer_input = QLineEdit(value.layer)
        layer_layout.addWidget(self.layer_input)
        layout.addLayout(layer_layout)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def _create_vector_inputs(self, vector, layout, is_vec4=False):
        inputs = []
        labels = ["X", "Y", "Z"]
        vals = [vector.x, vector.y, vector.z]
        if is_vec4:
            labels.append("W")
            vals.append(vector.w)
            
        for i, label in enumerate(labels):
            layout.addWidget(QLabel(label))
            spin = QDoubleSpinBox()
            spin.setRange(-1000000.0, 1000000.0)
            spin.setDecimals(4)
            spin.setValue(vals[i])
            layout.addWidget(spin)
            inputs.append(spin)
        return inputs
        
    def get_data(self):
        pos_vals = [s.value() for s in self.pos_inputs]
        rot_vals = [s.value() for s in self.rot_inputs]
        scale_vals = [s.value() for s in self.scale_inputs]
        
        return Transform(
            Vector3(*pos_vals),
            Vector4(*rot_vals),
            Vector3(*scale_vals),
            self.layer_input.text()
        )
