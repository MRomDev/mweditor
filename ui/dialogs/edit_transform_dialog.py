from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QDoubleSpinBox, QDialogButtonBox, QGroupBox, QLineEdit
from es2reader import Transform, Vector3, Vector4
from ui.rotation import euler_from_quat, quat_from_euler

class EditTransformDialog(QDialog):
    def __init__(self, value: Transform, parent=None, use_euler=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Transform")
        self.value = value
        if use_euler is None:   # Options > Use Euler Angles of the main window
            act = getattr(parent, "euler_action", None)
            use_euler = act.isChecked() if act is not None else False
        self.use_euler = use_euler

        layout = QVBoxLayout(self)

        # Position
        pos_group = QGroupBox("Position")
        pos_layout = QHBoxLayout()
        self.pos_inputs = self._create_vector_inputs(value.pos, pos_layout)
        pos_group.setLayout(pos_layout)
        layout.addWidget(pos_group)

        # Rotation: Euler angles in degrees (Unity order) or the raw quaternion
        rot = value.rot
        self._rot_angles = None
        rot_layout = QHBoxLayout()
        if self.use_euler:
            rot_group = QGroupBox("Rotation (degrees)")
            self._rot_angles = euler_from_quat(rot.x, rot.y, rot.z, rot.w)
            self.rot_inputs = self._create_inputs(["X", "Y", "Z"], self._rot_angles, rot_layout,
                                                  (-360.0, 360.0), 3)
        else:
            rot_group = QGroupBox("Rotation (quaternion)")
            self.rot_inputs = self._create_vector_inputs(rot, rot_layout, is_vec4=True)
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

    def _create_inputs(self, labels, vals, layout, rng=(-1000000.0, 1000000.0), decimals=4):
        inputs = []
        for label, val in zip(labels, vals):
            layout.addWidget(QLabel(label))
            spin = QDoubleSpinBox()
            spin.setRange(*rng)
            spin.setDecimals(decimals)
            spin.setValue(val)
            layout.addWidget(spin)
            inputs.append(spin)
        return inputs

    def _create_vector_inputs(self, vector, layout, is_vec4=False):
        labels = ["X", "Y", "Z"]
        vals = [vector.x, vector.y, vector.z]
        if is_vec4:
            labels.append("W")
            vals.append(vector.w)
        return self._create_inputs(labels, vals, layout)

    def _rotation(self):
        if not self.use_euler:
            return Vector4(*[s.value() for s in self.rot_inputs])
        angles = [s.value() for s in self.rot_inputs]
        if [round(a, 3) for a in angles] == [round(a, 3) for a in self._rot_angles]:
            return self.value.rot          # untouched: keep the exact quaternion from the save
        return Vector4(*quat_from_euler(*angles))

    def get_data(self):
        pos_vals = [s.value() for s in self.pos_inputs]
        scale_vals = [s.value() for s in self.scale_inputs]

        return Transform(
            Vector3(*pos_vals),
            self._rotation(),
            Vector3(*scale_vals),
            self.layer_input.text()
        )
