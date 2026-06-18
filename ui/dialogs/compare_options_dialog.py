from PyQt5.QtWidgets import QDialog, QVBoxLayout, QGroupBox, QGridLayout, QCheckBox, QLineEdit, QLabel, QHBoxLayout, QPushButton, QComboBox, QFileDialog, QMessageBox
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtCore import QUrl
from es2reader import ES2Reader, Vector3, Vector4, Transform
import os
from utils import preserve_cwd

class CompareOptionsDialog(QDialog):
    """Compare Options Dialog"""

    def __init__(self, old_data=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Compare Options")
        self.setFixedSize(411, 450)
        self.old_data = old_data
        
        # 1. Open External File Selection during initialization
        with preserve_cwd():
            self.external_file_path, _ = QFileDialog.getOpenFileName(
                self, "Select File to Compare against", "", "Save Files (*.txt);;All Files (*)",
                options=QFileDialog.DontUseNativeDialog
            )

        self.es2_reader = ES2Reader()
        self.new_data = self.es2_reader.read_file(self.external_file_path)
        self.missing_entries = {}
        self.additional_entries = {}
        self.different_entries = {}
        self.identical_entries = {}
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        
        # Source Selection (Internal File)
        source_group = QGroupBox("Select file from current save to compare:")
        source_layout = QVBoxLayout()
        self.source_combo = QComboBox()
        
        if self.old_data:
            for fname in self.old_data.keys():
                self.source_combo.addItem(fname)
        
        # Select 'savefile.txt' by default if present
        index = self.source_combo.findText("savefile.txt")
        if index >= 0:
            self.source_combo.setCurrentIndex(index)
                
        source_layout.addWidget(self.source_combo)
        source_group.setLayout(source_layout)
        layout.addWidget(source_group)

        # Data types to include
        types_group = QGroupBox("Data types to include")
        types_layout = QGridLayout()

        self.check_transform = QCheckBox("Transform")
        self.check_transform.setChecked(True)
        types_layout.addWidget(self.check_transform, 0, 0)

        self.check_float = QCheckBox("Float")
        self.check_float.setChecked(True)
        types_layout.addWidget(self.check_float, 0, 1)

        self.check_string = QCheckBox("String")
        self.check_string.setChecked(True)
        types_layout.addWidget(self.check_string, 0, 2)

        self.check_boolean = QCheckBox("Boolean")
        self.check_boolean.setChecked(True)
        types_layout.addWidget(self.check_boolean, 0, 3)

        self.check_color = QCheckBox("Color")
        self.check_color.setChecked(True)
        types_layout.addWidget(self.check_color, 1, 0)

        self.check_integer = QCheckBox("Integer")
        self.check_integer.setChecked(True)
        types_layout.addWidget(self.check_integer, 1, 1)

        self.check_vector = QCheckBox("Vector3")
        self.check_vector.setChecked(True)
        types_layout.addWidget(self.check_vector, 1, 2)

        self.check_unknown = QCheckBox("Unknown")
        self.check_unknown.setChecked(True)
        types_layout.addWidget(self.check_unknown, 1, 3)

        types_group.setLayout(types_layout)
        layout.addWidget(types_group)

        # Filter
        filter_group = QGroupBox("Only compare keys with names that contain")
        filter_layout = QVBoxLayout()

        self.filter_input = QLineEdit()
        filter_layout.addWidget(self.filter_input)

        filter_layout.addWidget(QLabel("e.g. player"))

        filter_group.setLayout(filter_layout)
        layout.addWidget(filter_group)

        # Misc
        misc_group = QGroupBox("Misc")
        misc_layout = QVBoxLayout()

        self.check_containers = QCheckBox("Include container Datatypes (e.g. List etc.)")
        self.check_containers.setChecked(True)
        self.check_containers.setEnabled(False)
        misc_layout.addWidget(self.check_containers)

        delta_layout = QHBoxLayout()
        delta_layout.addWidget(QLabel("Float delta threshold:"))
        self.delta_input = QLineEdit()
        self.delta_input.setText("0.000100")
        delta_layout.addWidget(self.delta_input)
        misc_layout.addLayout(delta_layout)

        misc_group.setLayout(misc_layout)
        layout.addWidget(misc_group)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        compare_btn = QPushButton("Compare")
        compare_btn.clicked.connect(self.compare_data)
        button_layout.addWidget(compare_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def compare_data(self):
        self.old_data = self.old_data[self.get_selected_source()]
        for key in self.old_data.keys():
            if self.check_values(key, self.old_data[key]):
                if key in self.new_data.keys():
                    if self.check_values_equal(self.old_data[key], self.new_data[key]):
                        self.identical_entries[key] = {"value_current": self.old_data[key]["value"], "value_new": self.new_data[key]["value"]}
                    else:
                        self.different_entries[key] = {"value_current": self.old_data[key]["value"], "value_new": self.new_data[key]["value"]}
                else:
                    self.missing_entries[key] = {"value_current": self.old_data[key]["value"], "value_new": ""}
        for key in self.new_data.keys():
            if self.check_values(key,self.new_data[key]):
                if key not in self.old_data.keys():
                    self.additional_entries[key] = {"value_current": "", "value_new": self.new_data[key]["value"]}
        self.form_htm()
        self.accept()

    def check_values(self, key, data):
        if self.filter_input.text().lower() not in key.lower():
            return False
        if self.check_transform.isChecked() and data["type"] == "TRANSFORM":
            return True
        if self.check_float.isChecked() and data["type"] == "FLOAT":
            return True
        if self.check_string.isChecked() and data["type"] == "STRING":
            return True
        if self.check_boolean.isChecked() and data["type"] == "BOOL":
            return True
        if self.check_color.isChecked() and data["type"] == "COLOR":
            return True
        if self.check_integer.isChecked() and data["type"] == "INT":
            return True
        if self.check_vector.isChecked() and data["type"] == "VECTOR":
            return True
        if self.check_unknown.isChecked() and data["type"] == "UNKNOWN":
            return True
        return False

    def check_values_equal(self, value1, value2):
        if value1["type"] == "FLOAT":
            return self.compare_float_with_delta(value1["value"], value2["value"], float(self.delta_input.text()))
        if value1["type"] == "VECTOR":
            return self.compare_float_with_delta(value1["value"].x, value2["value"].x, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].y, value2["value"].y, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].z, value2["value"].z, float(self.delta_input.text()))
        if value1["type"] == "COLOR":
            return self.compare_float_with_delta(value1["value"].r, value2["value"].r, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].g, value2["value"].g, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].b, value2["value"].b, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].a, value2["value"].a, float(self.delta_input.text()))
        if value1["type"] == "TRANSFORM":
            return self.compare_float_with_delta(value1["value"].pos.x, value2["value"].pos.x, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].pos.y, value2["value"].pos.y, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].pos.z, value2["value"].pos.z, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].rot.x, value2["value"].rot.x, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].rot.w, value2["value"].rot.w, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].rot.y, value2["value"].rot.y, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].rot.z, value2["value"].rot.z, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].scale.x, value2["value"].scale.x, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].scale.y, value2["value"].scale.y, float(self.delta_input.text())) and self.compare_float_with_delta(value1["value"].scale.z, value2["value"].scale.z, float(self.delta_input.text())) and value1["value"].layer.lower() == value2["value"].layer.lower()
        return value1["value"] == value2["value"]
    
    def compare_float_with_delta(self, value1, value2, delta):
        return abs(value1 - value2) <= delta
    
    def form_htm(self):
        home_dir = os.path.expanduser('~')
        folder_path = os.path.join(home_dir, 'Documents', 'MyWinterCar', 'MWEditor')
        file_name = 'Result.htm'
        full_path = os.path.join(folder_path, file_name)
        if not os.path.exists(folder_path):
            os.makedirs(folder_path)
            print(f"Directory created: {folder_path}")
        try:
            with open(full_path, 'w', encoding='utf-8') as file:
                file.write('<!DOCTYPE html> <html> <head> <style> #q{ font-family:"Consolas"; border-collapse:collapse; transform:translateX(15px); } #q td, #q th{ border: 2px solid #fff; padding: 1px 10px; } #q tr:nth-child(even){background-color:#f2f2f2;} #q tr:nth-child(odd){background-color:#e0e0e0;} #q tr:hover{background-color:#fff;} #q th{ padding-top:12px; padding-bottom:12px; text-align:left; background-color:#fc4979; color:white; }</style></head><body style="background-color:#262633;"><h1 style="color:#fff">Missing Entries</h1><table id = "q"><tr><th>Variable Name</th><th>Value Current File</th><th>Value Other File</th></tr>')
                for key in self.missing_entries.keys():
                    file.write(f'<tr><td>{key}</td><td>{self.format_value(self.missing_entries[key]["value_current"])}</td><td>{self.format_value(self.missing_entries[key]["value_new"])}</td></tr>')
                file.write('</table><h1 style="color:#fff">Additional Entries</h1><table id = "q"><tr><th>Variable Name</th><th>Value Current File</th><th>Value Other File</th></tr>')
                for key in self.additional_entries.keys():
                    file.write(f'<tr><td>{key}</td><td>{self.format_value(self.additional_entries[key]["value_current"])}</td><td>{self.format_value(self.additional_entries[key]["value_new"])}</td></tr>')
                file.write('</table><h1 style="color:#fff">Different Entries</h1><table id = "q"><tr><th>Variable Name</th><th>Value Current File</th><th>Value Other File</th></tr>')
                for key in self.different_entries.keys():
                    file.write(f'<tr><td>{key}</td><td>{self.format_value(self.different_entries[key]["value_current"])}</td><td>{self.format_value(self.different_entries[key]["value_new"])}</td></tr>')
                file.write('</table><h1 style="color:#fff">Identical Entries</h1><table id = "q"><tr><th>Variable Name</th><th>Value Current File</th><th>Value Other File</th></tr>')
                for key in self.identical_entries.keys():
                    file.write(f'<tr><td>{key}</td><td>{self.format_value(self.identical_entries[key]["value_current"])}</td><td>{self.format_value(self.identical_entries[key]["value_new"])}</td></tr>')
                file.write('</table></body></html>')
            
            #print(f"Success: File saved at {full_path}")
            
            # Alert user and ask to open
            msg = QMessageBox(self)
            msg.setWindowTitle("Perkele!")
            msg.setText(f"Resulting file saved at\n\"{full_path}\"\nOpen in browser now?")
            msg.setIcon(QMessageBox.Information)
            msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            
            if msg.exec_() == QMessageBox.Yes:
                QDesktopServices.openUrl(QUrl.fromLocalFile(full_path))

        except Exception as error:
            QMessageBox.critical(self, "Error", f"An error occurred during file operations:\n{error}")
    def format_value(self, value):
        if value.__class__.__name__.lower() == "vector3":
            return f"{value.x}, {value.y}, {value.z}"
        elif value.__class__.__name__.lower() == "color":
            return f"{value.r}, {value.g}, {value.b}, {value.a}"
        elif value.__class__.__name__.lower() == "transform":
            return f"{value.pos.x}, {value.pos.y}, {value.pos.z}"
        elif value.__class__.__name__.lower() == "list":
            return f"List(String)[{len(value)}]"
        elif value.__class__.__name__.lower() == "dict":
            return f"Dict(String, String)[{len(value)}]"
        return str(value)
    def get_selected_source(self):
        """Returns selected internal filename"""
        return self.source_combo.currentText()
