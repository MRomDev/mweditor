import datetime
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QRadioButton, 
    QButtonGroup, QComboBox, QDoubleSpinBox, QSpinBox, QPushButton, QTextEdit, 
    QFileDialog, QMessageBox, QGroupBox, QApplication
)
from PyQt5.QtCore import Qt
from utils import preserve_cwd

class ReportViewerDialog(QDialog):
    """Dialog displaying the generated report with export options"""

    def __init__(self, report_text, parent=None):
        super().__init__(parent)
        self.report_text = report_text
        self.setWindowTitle("Parts Wear Report Viewer")
        self.resize(650, 500)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # Text Display
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setPlainText(self.report_text)
        # Set monospaced font
        font = self.text_edit.font()
        font.setFamily("Courier New")
        font.setPointSize(10)
        self.text_edit.setFont(font)
        layout.addWidget(self.text_edit)

        # Buttons
        button_layout = QHBoxLayout()
        
        copy_btn = QPushButton("Copy to Clipboard")
        copy_btn.clicked.connect(self.copy_to_clipboard)
        button_layout.addWidget(copy_btn)

        save_btn = QPushButton("Save to File...")
        save_btn.clicked.connect(self.save_to_file)
        button_layout.addWidget(save_btn)

        button_layout.addStretch()

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def copy_to_clipboard(self):
        QApplication.clipboard().setText(self.report_text)
        QMessageBox.information(self, "Clipboard", "Report copied to clipboard successfully!")

    def save_to_file(self):
        with preserve_cwd():
            filename, _ = QFileDialog.getSaveFileName(
                self, "Save Report", "parts_wear_report.txt", "Text Files (*.txt);;Markdown Files (*.md);;All Files (*)",
                options=QFileDialog.DontUseNativeDialog
            )
        if filename:
            try:
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(self.report_text)
                QMessageBox.information(self, "Success", f"Report saved successfully to:\n{filename}")
            except Exception as e:
                QMessageBox.critical(self, "Error Saving File", f"Failed to save report: {e}")


class ReportGeneratorDialog(QDialog):
    """Dialog for configuring the wear report filters"""

    def __init__(self, files_data, parent_dialog):
        super().__init__(parent_dialog)
        self.files_data = files_data
        self.parent_dialog = parent_dialog
        self.setWindowTitle("Report Options")
        self.resize(450, 420)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        # 1. Group Selection Options
        group_box_selection = QGroupBox("Category Selection")
        selection_layout = QVBoxLayout()
        
        self.rad_all = QRadioButton("Show all parts")
        self.rad_all.setChecked(True)
        self.rad_best = QRadioButton("Top best parts from each category")
        self.rad_worst = QRadioButton("Top worst parts from each category")

        self.btn_group_sel = QButtonGroup()
        self.btn_group_sel.addButton(self.rad_all)
        self.btn_group_sel.addButton(self.rad_best)
        self.btn_group_sel.addButton(self.rad_worst)

        selection_layout.addWidget(self.rad_all)
        selection_layout.addWidget(self.rad_best)
        selection_layout.addWidget(self.rad_worst)
        
        sample_layout = QHBoxLayout()
        sample_layout.addWidget(QLabel("Sample size per category:"))
        self.spin_count = QSpinBox()
        self.spin_count.setRange(1, 100)
        self.spin_count.setValue(1)
        self.spin_count.setEnabled(False)
        sample_layout.addWidget(self.spin_count)
        selection_layout.addLayout(sample_layout)
        
        self.rad_all.toggled.connect(lambda checked: self.spin_count.setEnabled(not checked))

        group_box_selection.setLayout(selection_layout)
        layout.addWidget(group_box_selection)

        # 2. General Filters
        group_box_filters = QGroupBox("Filter Options")
        filters_layout = QVBoxLayout()

        self.chk_ignore_100 = QCheckBox("Ignore 100% condition parts")
        self.chk_ignore_100.setChecked(True)
        filters_layout.addWidget(self.chk_ignore_100)

        range_layout = QHBoxLayout()
        self.chk_range = QCheckBox("Only parts with condition between:")
        
        self.spin_min = QDoubleSpinBox()
        self.spin_min.setRange(0.0, 100.0)
        self.spin_min.setValue(0.0)
        self.spin_min.setSuffix("%")
        self.spin_min.setEnabled(False)
        
        self.spin_max = QDoubleSpinBox()
        self.spin_max.setRange(0.0, 100.0)
        self.spin_max.setValue(99.0)
        self.spin_max.setSuffix("%")
        self.spin_max.setEnabled(False)

        self.chk_range.toggled.connect(self.spin_min.setEnabled)
        self.chk_range.toggled.connect(self.spin_max.setEnabled)
        
        range_layout.addWidget(self.chk_range)
        range_layout.addWidget(self.spin_min)
        range_layout.addWidget(QLabel("to"))
        range_layout.addWidget(self.spin_max)
        filters_layout.addLayout(range_layout)
        
        group_box_filters.setLayout(filters_layout)
        layout.addWidget(group_box_filters)

        # 3. Sorting Options
        sort_layout = QHBoxLayout()
        sort_layout.addWidget(QLabel("Sort by:"))
        self.combo_sort = QComboBox()
        self.combo_sort.addItems(["Category Name", "Wear (Worst First)", "Wear (Best First)"])
        sort_layout.addWidget(self.combo_sort)
        layout.addLayout(sort_layout)

        # 4. Buttons
        layout.addStretch()
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        generate_btn = QPushButton("Generate Report")
        generate_btn.clicked.connect(self.on_generate)
        button_layout.addWidget(generate_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def on_generate(self):
        report_text = self.build_report()
        self.accept()
        viewer = ReportViewerDialog(report_text, self.parent())
        viewer.exec_()

    def build_report(self):
        # Gather all wear items
        raw_items = []
        for filename, file_data in self.files_data.items():
            for key, item in file_data.items():
                if key.lower().endswith("wea"):
                    try:
                        val = float(item.get("value", 0))
                    except:
                        val = 0.0
                    prefix = key[:-3]
                    global_id, local_id = self.parent_dialog.process_vin_data(prefix)
                    raw_items.append({
                        "key": key,
                        "value": val,
                        "prefix": prefix,
                        "global_id": global_id,
                        "local_id": local_id
                    })

        # Apply Filters
        ignore_100 = self.chk_ignore_100.isChecked()
        use_range = self.chk_range.isChecked()
        min_val = self.spin_min.value()
        max_val = self.spin_max.value()

        filtered_items = []
        for item in raw_items:
            prefix = item["prefix"]
            val = item["value"]
            
            # Calculate condition percentage
            percentage = 0
            if "oilfiltr" in prefix.lower():
                percentage = int((99 - val) / 99 * 100)
            else:
                percentage = int(val / 99 * 100)
            percentage = max(0, min(100, percentage))
            
            item["percentage"] = percentage

            if ignore_100 and percentage == 100:
                continue
                
            if use_range and not (min_val <= percentage <= max_val):
                continue
                
            filtered_items.append(item)

        # Group items
        groups = {}
        for item in filtered_items:
            gid = item["global_id"]
            if gid not in groups:
                groups[gid] = []
            groups[gid].append(item)

        # Apply best/worst filtering per group
        limit_count = self.spin_count.value()
        if self.rad_best.isChecked():
            for gid in list(groups.keys()):
                items = groups[gid]
                sorted_items = sorted(items, key=lambda x: x["percentage"], reverse=True)
                groups[gid] = sorted_items[:limit_count]
        elif self.rad_worst.isChecked():
            for gid in list(groups.keys()):
                items = groups[gid]
                sorted_items = sorted(items, key=lambda x: x["percentage"])
                groups[gid] = sorted_items[:limit_count]

        # Sort groups
        sort_opt = self.combo_sort.currentText()
        if sort_opt == "Wear (Worst First)":
            sorted_gids = sorted(groups.keys(), key=lambda g: min(x["percentage"] for x in groups[g]))
        elif sort_opt == "Wear (Best First)":
            sorted_gids = sorted(groups.keys(), key=lambda g: max(x["percentage"] for x in groups[g]), reverse=True)
        else: # "Category Name"
            sorted_gids = sorted(groups.keys(), key=lambda g: self.parent_dialog.translate_name(g).lower())

        # Build Text Report
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        report = []
        report.append("==================================================")
        report.append("              MWE PARTS WEAR REPORT")
        report.append("==================================================")
        report.append(f"Generated on: {timestamp}")
        report.append("")
        report.append("Filters applied:")
        report.append(f"- Ignore 100% parts: {'Yes' if ignore_100 else 'No'}")
        if use_range:
            report.append(f"- Only parts with condition between {min_val}% and {max_val}%")
        if self.rad_best.isChecked():
            report.append(f"- Selection: Top {limit_count} best parts from each category")
        elif self.rad_worst.isChecked():
            report.append(f"- Selection: Top {limit_count} worst parts from each category")
        else:
            report.append("- Selection: All parts")
        report.append(f"- Sorted by: {sort_opt}")
        report.append("==================================================\n")
        
        total_items_count = 0
        
        for gid in sorted_gids:
            items = groups[gid]
            g_name = self.parent_dialog.translate_name(gid)
            
            report.append(f"--- {g_name.upper()} ---")
            
            if sort_opt == "Wear (Worst First)":
                sorted_items = sorted(items, key=lambda x: x["percentage"])
            elif sort_opt == "Wear (Best First)":
                sorted_items = sorted(items, key=lambda x: x["percentage"], reverse=True)
            else:
                sorted_items = sorted(items, key=lambda x: x["local_id"])
                
            for item in sorted_items:
                display_name = self.parent_dialog.translate_name(item["prefix"])
                raw_wear = item["value"]
                pct = item["percentage"]
                
                status = ""
                if pct < 30:
                    status = " [CRITICAL]"
                elif pct < 70:
                    status = " [WARNING]"
                    
                report.append(f"  * {display_name}: {pct}% condition (raw wear value: {raw_wear:.2f}){status}")
                total_items_count += 1
            report.append("") # spacer
            
        report.append("==================================================")
        report.append(f"Total parts in report: {total_items_count}")
        report.append("==================================================")
        
        return "\n".join(report)
