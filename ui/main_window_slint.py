import tkinter as tk
import slint
from tkinter import filedialog
from ui.data_group import DataGroup
import os
from es2reader import ES2Reader, Vector3, Vector4, Transform

os.environ["SLINT_STYLE"] = "cupertino"
os.environ["SLINT_COLOR_SCHEME"] = "dark"

class MainWindow:
    def __init__(self):
        super().__init__()
        self.data_group = DataGroup()
        self.ui = slint.load_file("ui/slint/main_window.slint").MainWindow()
        #self.init_ui()
        self.ui.open_file = self.file_open
        self.ui.open_save_folder = self.open_save_folder
        self.ui.item_changed = self.on_item_changed
        self.ui.text_changed = self.on_search_text_changed
        self.reader = ES2Reader()
        #self.grouper = PrefixGrouper(min_prefix_len=3)
        self.files_data = {} # {filename: data_dict}
        self.files_visibility = {} # {filename: bool}
        self.files_visibility = {} # {filename: bool}
        self.file_paths = {} # {filename: full_path}
        self.loaded_file_types = {} # {filename: type_string}
        self.dataNavigator = {}
        self.current_view_data = {} # Merged data for current view
        self.saveFileName = "" # Deprecated or used for single file? Let's keep for now or track per file
        self.filter_input = ""
        self.savefilename = ""
        self.carpartsfilename = ""
        self.itemsfilename = ""
        
    def file_open(self):
        """Open a single file"""
        print("Open file")
        root = tk.Tk()
        root.withdraw()

        filename = filedialog.askopenfilename()

        if filename:
            self.close_all_files()
            self.load_file(filename)
            #self.save_action.setEnabled(True)
            #self.compare_action.setEnabled(True)
            #self.issue_action.setEnabled(True)
            #self.teleport_action.setEnabled(True)
            #self.map_action.setEnabled(True)
            #self.statusBar().showMessage(f"Opened: {filename}")
            self.update_list()

    def open_save_folder(self):
        """Open save folder"""
        root = tk.Tk()
        root.withdraw()

        directory = filedialog.askdirectory()
        if directory:
            # Files to look for
            self.close_all_files()
            target_files = ["savefile.txt", "items2.txt", "carpart.txt", "carparts.txt", "trophies.txt"]
            loaded_count = 0
            for fname in target_files:
                full_path = os.path.join(directory, fname)
                if os.path.exists(full_path):
                    self.load_file(full_path)
                    loaded_count += 1
            
            if loaded_count > 0:
                #self.save_action.setEnabled(True)
                #self.teleport_action.setEnabled(True)
                #self.compare_action.setEnabled(True)
                #self.issue_action.setEnabled(True)
                #self.map_action.setEnabled(True)
                #self.statusBar().showMessage(f"Loaded {loaded_count} files from {directory}")
                self.update_list()
            else:
                pass
                #QMessageBox.warning(self, "Error", "No compatible save files found in directory.")

    def load_file(self, filename):
        """Helper to load a file into files_data"""
        try:
            basename = os.path.basename(filename)
            data = self.reader.read_file(filename)
            self.files_data[basename] = data
            self.files_visibility[basename] = True
            #self.file_paths[basename] = filename
            
            # Identify ID
            ftype = self.identify_file_type(data, basename)
            self.loaded_file_types[basename] = ftype
            # print(f"Loaded {basename} as {ftype}")
            
            self.update_tools_state()
            #self.save_action.setEnabled(True)
            #self.close_action.setEnabled(True)
            
            # Add dynamic save action
            #self.save_submenu.setEnabled(True)
            #action = QAction(f"Save {basename}", self)
            # Use default parameter to capture current filename in lambda
            #action.triggered.connect(lambda checked, fname=filename: self.save_single_file(fname))
            #self.save_submenu.addAction(action)
            
        except Exception as e:
            # print(f"Error loading {filename}: {e}")
            pass

    def save_single_file(self, filename):
        """Save a specific file"""
        try:
            basename = os.path.basename(filename)
            if basename in self.files_data:
                data = self.files_data[basename]
                self.reader.save_file(data, filename)
                self.statusBar().showMessage(f"Saved {basename}")
            else:
                QMessageBox.warning(self, "Error", f"Data for {basename} not found in memory.")
        except Exception as e:
            QMessageBox.critical(self, "Error Saving", str(e))

    def identify_file_type(self, data, filename):
        """Identifies file type based on keys"""
        for key in data.keys():
            lower_key = key.lower()
            if lower_key.startswith("vin") or lower_key.startswith("corris"):
                self.carpartsfilename = filename
                return "carparts"
            if lower_key.startswith("player"):
                self.savefilename = filename
                return "savefile"
            if lower_key.startswith("box"):
                self.itemsfilename = filename
                return "items2"
        return "unknown"

    def update_tools_state(self):
        """Enables/Disables tools based on loaded file types"""
        types = self.loaded_file_types.values()
        
        has_carparts = "carparts" in types
        has_savefile = "savefile" in types
        has_items2 = "items2" in types # Not strictly used for disabling yet but available
        
        #self.report_action.setEnabled(has_carparts)
        #self.parts_order_action.setEnabled(has_savefile)
        #self.amis_order_action.setEnabled(has_savefile)
        #self.time_action.setEnabled(has_savefile)
        #self.items_menu.setEnabled(has_items2)
        #self.keys_action.setEnabled(has_savefile)

    def close_all_files(self):
        """Closes all loaded files"""
        self.files_data = {}
        self.files_visibility = {}
        self.file_paths = {}
        self.loaded_file_types = {}
        self.carpartsfilename = ""
        self.savefilename = ""
        self.itemsfilename = ""

        #self.object_list.clear()
        #self.entries_table.setRowCount(0)
        self.dataNavigator = {}
        self.current_view_data = {}
        
        self.update_tools_state()
        #self.save_action.setEnabled(False)
        #self.save_submenu.clear()
        #self.save_submenu.setEnabled(False)
        #self.close_action.setEnabled(False)
        #self.statusBar().showMessage("All files closed.")

    def file_save(self):
        """Save all loaded files"""
        try:
            for basename, data in self.files_data.items():
                if basename in self.file_paths:
                    path = self.file_paths[basename]
                    self.reader.save_file(data, path)
                    # print(f"Saved {basename} to {path}")
            self.statusBar().showMessage("All files saved.")
        except Exception as e:
            QMessageBox.critical(self, "Error Saving", str(e))
        
    def update_list(self):
        #self.object_list.clear()
        self.dataNavigator = {}
        self.current_view_data = {}
        
        # Combine data from visible files
        for filename, visible in self.files_visibility.items():
            if visible and filename in self.files_data:
                self.current_view_data.update(self.files_data[filename])

        grouped_data, ungrouped_data = self.data_group.group_data(self.current_view_data)
        
        for key, content in grouped_data.items():
            self.dataNavigator[self.translate_vin(key)] = {
                "key": key,
                "entries": content
            }
        for data in ungrouped_data:
            self.dataNavigator[self.translate_vin(data)] = {
                "key": data,
                "entries": [data]
            }
        # Add to list
        sorted_keys = sorted(self.dataNavigator.keys(), key=lambda s: s.lower())
        data_list = []
        for key in sorted_keys:
            if self.filter_input.lower() in key.lower():
                #self.object_list.addItem(key)
                #print(key)
                data_list.append(key)
            else:
                for entry in self.dataNavigator[key]["entries"]:
                    if self.filter_input.lower() in entry.lower() or self.filter_input.lower() in self.translate_vin(entry).lower():
                        #self.object_list.addItem(entry)
                        print(entry)
                        data_list.append(entry)
        print(type(data_list))
        print(type(self.ui.list_data))
        self.ui.list_data = slint.ListModel(data_list)
    def on_item_changed(self, current_text):
        try:
            if not current_text:
                # print("No item selected")
                return
                
            group_info = {}
            entries = []
            if current_text not in self.dataNavigator:
                if current_text not in self.current_view_data.keys():
                    # print("Item not found")
                    return
                else:
                    entries = [current_text]
            else:
                group_info = self.dataNavigator[current_text]
                entries = group_info["entries"]
            
            # print(f"Entries: {len(entries)}")
            
            #self.entries_table.setRowCount(len(entries))
            table_data = []
            for row, key in enumerate(entries):
                data = self.current_view_data[key]
                val_type = data["type"]
                value = data["value"]
                
                display_value = str(value)
                if val_type == "LIST":
                    display_value = f"List(String)[{len(value)}]"
                elif val_type == "DICTIONARY":
                     display_value = f"Dictionary(String, String)[{len(value)}]"
                elif val_type == "VECTOR":
                    display_value = f"Vector3({value.x}, {value.y}, {value.z})"
                elif val_type == "TRANSFORM":
                    display_value = f"Transform({value.pos.x}, {value.pos.y}, {value.pos.z})"
                
                # Set Value (Col 0)
                #self.entries_table.setItem(row, 0, QTableWidgetItem(display_value))
                
                # Set Key (Col 1)
                key_text = f"{key} ({val_type})"
                table_data.append(slint.ListModel([{"text": display_value}, {"text": key_text}]))
                #key_item = QTableWidgetItem(key_text)
                #key_item.setFlags(key_item.flags() ^ Qt.ItemIsEditable)
                # Store the raw key in UserRole for easy retrieval
                #key_item.setData(Qt.UserRole, key)
                #self.entries_table.setItem(row, 1, key_item)
            self.ui.table_data = slint.ListModel(table_data)
        except Exception as e:
            # print(f"An unexpected error occurred: {e}")
            pass
    def translate_vin(self, key):
        # Use centralized DataGroup translation
        return self.data_group.translate_vin(key)
    def on_search_text_changed(self, text):
        self.filter_input = text
        self.update_list()