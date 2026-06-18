from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, 
    QPushButton, QGridLayout, QInputDialog
)
from PyQt5.QtCore import Qt
from es2reader import Vector3


class TuningTab(QWidget):
    """Tuning Tab"""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        # Tuning ranges (min, max) for "Good" status
        self.tuning_ranges = {
            "sparktiming": (14.5, 14.9),
            "airfuelratio": (14.5, 15.1),
            "timingalignment": (0.0, 0.0), # Close to 0 is good
            "fanbeltt": (1.0, 1.0), # Assuming some range, adjust as needed
            # Valves
            "intake1": (5.65, 5.85), "exhaust1": (6.65, 6.85),
            "intake2": (5.65, 5.85), "exhaust2": (6.65, 6.85),
            "intake3": (5.65, 5.85), "exhaust3": (6.65, 6.85),
            "intake4": (5.65, 5.85), "exhaust4": (6.65, 6.85),
        }
        
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()

        # Left side - Tuning list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        self.grid_layout = QGridLayout(scroll_content)
        self.grid_layout.setAlignment(Qt.AlignTop)
        self.grid_layout.setVerticalSpacing(0)
        self.grid_layout.setHorizontalSpacing(10)

        self.populate_list()

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll, 2)

        # Right side - Info
        right_layout = QVBoxLayout()
        # Calculate averages for description
        spark_avg = sum(self.tuning_ranges["sparktiming"]) / 2
        afr_avg = sum(self.tuning_ranges["airfuelratio"]) / 2
        intake_avg = sum(self.tuning_ranges["intake1"]) / 2
        exhaust_avg = sum(self.tuning_ranges["exhaust1"]) / 2

        info_label = QLabel(
            "Click on a value to edit it.\n\n"
            "Tuning recommendations (Target Values):\n"
            f"- Air/Fuel Ratio: {afr_avg:.2f}\n"
            f"- Distributor Spark: {spark_avg:.2f}\n"
            f"- Intake Valves: {intake_avg:.2f}\n"
            f"- Exhaust Valves: {exhaust_avg:.2f}\n"
            "- Target values are calculated as the average of the 'Good' range.\n"
        )
        info_label.setWordWrap(True)
        info_label.setAlignment(Qt.AlignTop)
        right_layout.addWidget(info_label)
        
        main_layout.addLayout(right_layout, 1)

        self.setLayout(main_layout)

    def populate_list(self):
        # Potential tuning keys (based on MSC knowledge and common save keys)
        # You may need to verify actual keys in your save file
        tuning_keys = [
            ("Distributor Spark", "sparktiming"),
            ("Intake cylinder 1", "intake1"),
            ("Exhaust cylinder 1", "exhaust1"),
            ("Intake cylinder 2", "intake2"),
            ("Exhaust cylinder 2", "exhaust2"),
            ("Intake cylinder 3", "intake3"),
            ("Exhaust cylinder 3", "exhaust3"),
            ("Intake cylinder 4", "intake4"),
            ("Exhaust cylinder 4", "exhaust4"),
            ("Air/Fuel Ratio", "airfuelratio"),
            ("Timing alignment", "timingalignment"),
            ("Fanbelt tension", "fanbeltt"),
            ("Front left wheel alignment", "front_left_alignment"),
            ("Front right wheel alignment", "front_right_alignment"),
            ("Rear axle damage vector", "wheelaxledamagevector"),
            ("Front left wheel damage vector", "wheelfldamagevector"),
            ("Front right wheel damage vector", "wheelfrdamagevector"),
        ]

        # Tuning ranges (min, max) for "Good" status
        self.tuning_ranges = {
            "sparktiming": (14.5, 14.9),
            "airfuelratio": (14.5, 15.1),
            "timingalignment": (0.0, 0.1), # Close to 0 is good
            "fanbeltt": (1.0, 1.0), # Assuming some range, adjust as needed
            # Valves
            "intake1": (5.65, 5.85), "exhaust1": (6.65, 6.85),
            "intake2": (5.65, 5.85), "exhaust2": (6.65, 6.85),
            "intake3": (5.65, 5.85), "exhaust3": (6.65, 6.85),
            "intake4": (5.65, 5.85), "exhaust4": (6.65, 6.85),
        }
        
        # Add CAMTUNE items found in typical saves
        #tuning_keys.extend([
        #    ("Camshaft Tune A", "CAMTUNEa0"),
        #    ("Camshaft Tune B", "CAMTUNEb0"),
        #    ("Camshaft Tune C", "CAMTUNEc0"),
        #    ("Camshaft Tune D", "CAMTUNEd0"),
        #])

        for row, (name, key) in enumerate(tuning_keys):
            self.add_tuning_item(row, name, key)

    def add_tuning_item(self, row, name, key):
        if not hasattr(self, "status_labels"):
            self.status_labels = {}
        if not hasattr(self, "value_buttons"):
            self.value_buttons = {}

        # Name
        self.grid_layout.addWidget(QLabel(name), row, 0)
        
        # Status Label
        status_lbl = QLabel()
        status_lbl.setAlignment(Qt.AlignCenter)
        self.grid_layout.addWidget(status_lbl, row, 1)
        self.status_labels[key] = status_lbl

        # Value Button (Editable)
        current_val = self.get_value(key)
        if isinstance(current_val, Vector3):
            btn_text = f"({round(current_val.x, 3)}, {round(current_val.y, 3)}, {round(current_val.z, 3)})"
        else:
            btn_text = str(round(float(current_val), 3))
            
        val_btn = QPushButton(btn_text)
        val_btn.setStyleSheet("text-align: left; padding: 2px;")
        val_btn.clicked.connect(lambda: self.edit_value(key, val_btn, status_lbl))
        self.grid_layout.addWidget(val_btn, row, 2)
        self.value_buttons[key] = val_btn
        
        # Set initial status
        self.update_status(key, current_val, status_lbl)

    def update_status(self, key, value, label):
        if isinstance(value, Vector3):
            is_good = (value.x == 0.0 and value.y == 0.0 and value.z == 0.0)
            if is_good:
                label.setText("Good")
                label.setStyleSheet("background-color: green; color: white; padding: 2px;")
            else:
                label.setText("Bad")
                label.setStyleSheet("background-color: red; color: white; padding: 2px;")
            return

        if key in ["front_left_alignment", "front_right_alignment"]:
            left_val = self.get_alignment(0)
            right_val = self.get_alignment(1)
            is_good = (abs(left_val) < 0.001 and abs(right_val) < 0.001) or (abs(left_val + right_val) < 0.001)
            if is_good:
                label.setText("Good")
                label.setStyleSheet("background-color: green; color: white; padding: 2px;")
            else:
                label.setText("Bad")
                label.setStyleSheet("background-color: red; color: white; padding: 2px;")
            return

        try:
            val = float(value)
            is_good = False
            if key in self.tuning_ranges:
                min_v, max_v = self.tuning_ranges[key]
                if min_v <= val <= max_v:
                    is_good = True
            
            if is_good:
                label.setText("Good")
                label.setStyleSheet("background-color: green; color: white; padding: 2px;")
            else:
                label.setText("Bad")
                label.setStyleSheet("background-color: red; color: white; padding: 2px;")
        except:
            label.setText("Unknown")
            label.setStyleSheet("background-color: gray; color: white;")
    def get_sparktiming(self):
        distributors = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin131")]
        for key in distributors:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DT1"]["value"])
                return self.data[f"{key}DT1"]["value"]
        return 0
    def get_cam(self, num):
        val = self.data[f"VIN1110VLV"]["value"][num]
        if isinstance(val, (int, float)):
            return float(val)
        val_str = str(val).replace("float(", "").replace(")", "")
        try:
            return float(val_str)
        except ValueError:
            return 0.0
    def get_airfuelratio(self):
        carbs = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin113") or key.lower().startswith("carb2brl"))]
        for key in carbs:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DT1"]["value"])
                return self.data[f"{key}DT1"]["value"]
        carbs4b = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("carb4brl")]
        for key in carbs4b:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print((self.data[f"{key}DT1"]["value"] + self.data[f"{key}DT2"]["value"] + self.data[f"{key}DT3"]["value"] + self.data[f"{key}DT4"]["value"]) / 4)
                return (self.data[f"{key}DT1"]["value"] + self.data[f"{key}DT2"]["value"] + self.data[f"{key}DT3"]["value"] + self.data[f"{key}DT4"]["value"]) / 4
        return 0
    def get_timingalignment(self):
        timingcam = self.data["TimingCam"]["value"]
        timingcrank = self.data["TimingCrank"]["value"]
        return abs(timingcam - timingcrank)
    def get_fanbeltt(self):
        alternators = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin133") or key.lower().startswith("alternator0"))]
        for key in alternators:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                # print(self.data[f"{key}DAT"]["value"])
                return self.data[f"{key}DAT"]["value"]
        return 0
    def get_value(self, key):
        if key == "sparktiming":
            return self.get_sparktiming()
        elif key == "intake1":
            return self.get_cam(0)
        elif key == "exhaust1":
            return self.get_cam(1)
        elif key == "intake2":
            return self.get_cam(2)
        elif key == "exhaust2":
            return self.get_cam(3)
        elif key == "intake3":
            return self.get_cam(4)
        elif key == "exhaust3":
            return self.get_cam(5)
        elif key == "intake4":
            return self.get_cam(6)
        elif key == "exhaust4":
            return self.get_cam(7)
        elif key == "airfuelratio":
            return self.get_airfuelratio()
        elif key == "timingalignment":
            return self.get_timingalignment()
        elif key == "fanbeltt":
            return self.get_fanbeltt()
        elif key == "front_left_alignment":
            return self.get_alignment(0)
        elif key == "front_right_alignment":
            return self.get_alignment(1)
        elif key == "wheelaxledamagevector":
            return self.get_vector_value(0)
        elif key == "wheelfldamagevector":
            return self.get_vector_value(1)
        elif key == "wheelfrdamagevector":
            return self.get_vector_value(2)
        return 0
    def set_value(self, key, value):
        if key == "sparktiming":
            self.set_sparktiming(value)
        elif key == "intake1":
            self.set_cam(0, value)
        elif key == "exhaust1":
            self.set_cam(1, value)
        elif key == "intake2":
            self.set_cam(2, value)
        elif key == "exhaust2":
            self.set_cam(3, value)
        elif key == "intake3":
            self.set_cam(4, value)
        elif key == "exhaust3":
            self.set_cam(5, value)
        elif key == "intake4":
            self.set_cam(6, value)
        elif key == "exhaust4":
            self.set_cam(7, value)
        elif key == "airfuelratio":
            self.set_airfuelratio(value)
        elif key == "timingalignment":
            self.set_timingalignment(value)
        elif key == "fanbeltt":
            self.set_fanbeltt(value)
        elif key == "front_left_alignment":
            self.set_alignment(0, value)
        elif key == "front_right_alignment":
            self.set_alignment(1, value)
        elif key == "wheelaxledamagevector":
            self.set_vector_value(0, value)
        elif key == "wheelfldamagevector":
            self.set_vector_value(1, value)
        elif key == "wheelfrdamagevector":
            self.set_vector_value(2, value)
    def set_sparktiming(self, value):
        distributors = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("vin131")]
        for key in distributors:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                self.data[f"{key}DT1"]["value"] = value
    def set_cam(self, num, value):
        self.data["VIN1110VLV"]["value"][num] = f"float({value})"
    def set_airfuelratio(self, value):
        carbs = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin113") or key.lower().startswith("carb2brl"))]
        for key in carbs:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                self.data[f"{key}DT1"]["value"] = value
        carbs4b = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and key.lower().startswith("carb4brl")]
        for key in carbs4b:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                self.data[f"{key}DT1"]["value"] = value
                self.data[f"{key}DT2"]["value"] = value
                self.data[f"{key}DT3"]["value"] = value
                self.data[f"{key}DT4"]["value"] = value
    def set_timingalignment(self, value):
        self.data["TimingCam"]["value"] = value
        self.data["TimingCrank"]["value"] = 0
    def set_fanbeltt(self, value):
        alternators = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin133") or key.lower().startswith("alternator0"))]
        for key in alternators:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                self.data[f"{key}DAT"]["value"] = value

    def get_alignment(self, num):
        # TODO: Implement wheel alignment retrieval (num: 0 for left, 1 for right)
        # Should return a float value.
        steering_rack = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin209"))]
        for key in steering_rack:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                if num == 0:
                    return self.data[f"{key}TLS"]["value"]
                else:
                    return self.data[f"{key}TRS"]["value"]
        return 0.0

    def set_alignment(self, num, value):
        # TODO: Implement wheel alignment saving (num: 0 for left, 1 for right; value: float)
        steering_rack = [key[:-3] for key in self.data.keys() if key.lower().endswith("aid") and (key.lower().startswith("vin209"))]
        for key in steering_rack:
            if f"{key}AID" in self.data and int(self.data[f"{key}AID"]["value"]) > 0:
                if num == 0:
                    self.data[f"{key}TLS"]["value"] = value
                else:
                    self.data[f"{key}TRS"]["value"] = value

    def get_vector_value(self, num):
        if num == 0:
            return self.data["WheelAxleDamageVector"]["value"]
        elif num == 1:
            return self.data["WheelFLDamageVector"]["value"]
        elif num == 2:
            return self.data["WheelFRDamageVector"]["value"]
        return Vector3(0.0, 0.0, 0.0)

    def set_vector_value(self, num, vec3):
        if num == 0:
            self.data["WheelAxleDamageVector"]["value"] = vec3
        elif num == 1:
            self.data["WheelFLDamageVector"]["value"] = vec3
        elif num == 2:
            self.data["WheelFRDamageVector"]["value"] = vec3

    def edit_value(self, key, button, status_label):
        current_val = self.get_value(key)
        
        if isinstance(current_val, Vector3):
            from ui.dialogs.edit_vector_dialog import EditVectorDialog
            dialog = EditVectorDialog(current_val, self)
            if dialog.exec_():
                new_vec = dialog.get_data()
                self.set_value(key, new_vec)
                button.setText(f"({round(new_vec.x, 3)}, {round(new_vec.y, 3)}, {round(new_vec.z, 3)})")
                self.update_status(key, new_vec, status_label)
            return

        if key in ["front_left_alignment", "front_right_alignment"]:
            idx = 0 if key == "front_left_alignment" else 1
            current_val = self.get_alignment(idx)
            new_val, ok = QInputDialog.getDouble(self, "Edit Value", f"Enter new value for {key}:", float(current_val), -10000, 10000, 3)
            if ok:
                self.set_alignment(idx, new_val)
                button.setText(str(round(new_val, 3)))
                for k in ["front_left_alignment", "front_right_alignment"]:
                    if k in self.status_labels:
                        self.update_status(k, self.get_value(k), self.status_labels[k])
            return

        new_val, ok = QInputDialog.getDouble(self, "Edit Value", f"Enter new value for {key}:", float(current_val), -10000, 10000, 3)
        if ok:
            self.set_value(key, new_val)
            button.setText(str(round(new_val, 3)))
            self.update_status(key, new_val, status_label)
