from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QTableWidget, QTableWidgetItem, QLineEdit,
    QLabel, QAction, QFileDialog, QAbstractItemView, QDialog,
    QPushButton, QHeaderView, QInputDialog, QMessageBox, QActionGroup
)
import os
import sys
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPixmap
from ui.themes import DARK_THEME, LIGHT_THEME
from es2reader import ES2Reader, Vector3, Vector4, Transform
from utils import preserve_cwd
from ui import save_backup, save_check
from ui.dialogs.transform_dialog import TransformDialog
from ui.dialogs.parts_order_dialog import PartsOrderDialog
from ui.dialogs.amis_order_dialog import AmisOrderDialog
from ui.dialogs.edit_array_dialog import EditArrayDialog
from ui.dialogs.time_dialog import TimeDialog
from ui.dialogs.teleport_dialog import TeleportDialog
from ui.dialogs.spawn_item_dialog import SpawnItemDialog
from ui.dialogs.clean_items_dialog import CleanItemsDialog
from ui.dialogs.report_dialog import ReportDialog
from ui.dialogs.keys_dialog import KeysDialog
from ui.dialogs.compare_options_dialog import CompareOptionsDialog
from ui.dialogs.map_dialog import MapDialog
from ui.dialogs.about_dialog import AboutDialog

VALUE_COL, INFO_COL, KEY_COL = 0, 1, 2      # entries table columns
from ui.dialogs.help_dialog import HelpDialog
from ui.dialogs.parts_review_dialog import PartsReviewDialog
from ui.dialogs.world_cleaner_dialog import WorldCleanerDialog
from ui.data_group import DataGroup
from ui.dialogs.filter_dialog import FilterDialog
from ui.dialogs.edit_vector_dialog import EditVectorDialog
from ui.dialogs.edit_transform_dialog import EditTransformDialog
from ui.dialogs.edit_color_dialog import EditColorDialog
from ui.dialogs.edit_dictionary_dialog import EditDictionaryDialog
from ui.dialogs.map_dialog import MapDialog



class MainWindow(QMainWindow):
    """Main Window of the Editor"""

    def __init__(self):
        super().__init__()
        self.data_group = DataGroup()
        self.init_ui()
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

        # Game cache (data read from the game files for 3D views); before plugins: they use it
        from ui.game_cache_ui import CacheBuilder
        self.game_cache = CacheBuilder(self)
        # Part Preview panel (the selected part in 3D, from the game cache)
        from ui.part_preview import PartPreview
        self.part_preview = PartPreview(self, self.part_preview_action)

        # Plugins (folder "plugins" next to the editor)
        from ui.plugin_manager import PluginManager
        self.plugin_manager = PluginManager(self, self.data_group.config_manager)
        self.plugin_manager.load_all()
        self.plugin_manager.build_menu(self.menuBar(), before=self.help_menu.menuAction())

        # Options > Check For Updates: ask GitHub once, shortly after start (silent when offline)
        if self.update_action.isChecked():
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(2000, lambda: self.check_for_updates(manual=False))

        # read the game files in the background once they changed (a game update) or were never
        # read, so a 3D view opens at once; a fresh cache costs only a look at the file dates
        from PyQt5.QtCore import QTimer as _QTimer
        _QTimer.singleShot(4000, lambda: self.game_cache.ensure(quiet=True))

    def init_ui(self):
        """Initialize the User Interface"""
        from ui.version import FULL_VERSION
        self.setWindowTitle(f"MWEditor {FULL_VERSION}")
        from ui.app_icon import app_icon
        icon = app_icon()
        if icon is not None:
            self.setWindowIcon(icon)
        # Convert DLU to pixels (multiplier ~1.75)
        self.setGeometry(100, 100, 1006, 439)

        # Create menu
        self.create_menu()

        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout: list | entries, split by a handle the user can drag (remembered)
        from PyQt5.QtWidgets import QSplitter
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(6, 6, 6, 0)
        central_widget.setLayout(main_layout)
        self.main_splitter = QSplitter(Qt.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setHandleWidth(7)
        # the themes do not style splitters: Qt's default handle is a bright bar on the dark theme
        self.main_splitter.setStyleSheet("QSplitter::handle { background: transparent; }")
        main_layout.addWidget(self.main_splitter)

        # Left panel - object list
        left_widget = QWidget()
        left_panel = QVBoxLayout(left_widget)
        left_panel.setContentsMargins(0, 0, 0, 0)

        # a part kind with its instances under it (ui/entry_tree.py)
        from ui.entry_tree import EntryTree
        self.object_list = EntryTree()
        self.object_list.setMinimumWidth(220)
        self.object_list.itemSelectionChanged.connect(self.on_item_changed)
        left_panel.addWidget(self.object_list)

        # Filter
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Search:"))
        self.filter_input = QLineEdit()
        self.filter_input.textChanged.connect(self.on_search_text_changed)
        filter_layout.addWidget(self.filter_input)
        
        filter_btn = QPushButton("Filter")
        filter_btn.clicked.connect(self.show_filter_dialog)
        filter_layout.addWidget(filter_btn)
        
        left_panel.addLayout(filter_layout)

        self.main_splitter.addWidget(left_widget)

        # Right panel - entry details
        right_widget = QWidget()
        right_panel = QVBoxLayout(right_widget)
        right_panel.setContentsMargins(0, 0, 0, 0)

        right_panel.addWidget(QLabel("Entries:"))

        self.entries_table = QTableWidget()
        self.entries_table.setColumnCount(3)
        self.entries_table.setHorizontalHeaderLabels(["Value", "Info", "Key"])
        self.entries_table.verticalHeader().setVisible(False) # Remove row numbers
        self.entries_table.insertRow(0)
        self.entries_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.entries_table.cellClicked.connect(self.on_table_click)
        
        header = self.entries_table.horizontalHeader()
        header.setSectionResizeMode(VALUE_COL, QHeaderView.Stretch)
        header.setSectionResizeMode(INFO_COL, QHeaderView.Interactive)
        # Key: fitted to the keys shown, at most KEY_COL_MAX (long keys are elided, full in
        # the tooltip), so it no longer takes the width from Value and Info
        header.setSectionResizeMode(KEY_COL, QHeaderView.Interactive)
        self.entries_table.setColumnWidth(INFO_COL, 240)
        self.entries_table.setColumnWidth(KEY_COL, 300)
        self.entries_table.setMinimumWidth(420)
        
        right_panel.addWidget(self.entries_table)

        self.main_splitter.addWidget(right_widget)
        self.main_splitter.setStretchFactor(0, 1)
        self.main_splitter.setStretchFactor(1, 3)
        self._restore_layout()

        # Status bar (bottom)
        self.statusBar().showMessage("Ready")

        # Apply theme from config (default to Dark)
        current_theme = self.data_group.config_manager.get_setting("theme", "Dark")
        self.apply_theme(current_theme)

    # ------------------------------------------------------------------ window layout
    KEY_COL_MAX = 360

    def _restore_layout(self):
        """Window size and position, the list/entries split and the side panels as the user
        left them; the first time 1320 x 660 (at most 95 % of the screen), centred."""
        from PyQt5.QtCore import QByteArray
        cfg = self.data_group.config_manager
        self.setMinimumSize(760, 420)
        geo = cfg.get_setting("window_geometry", "")
        if not (geo and self.restoreGeometry(QByteArray.fromBase64(geo.encode("ascii")))):
            screen = self.screen().availableGeometry() if hasattr(self, "screen") else None
            if screen is None:
                from PyQt5.QtWidgets import QApplication
                screen = QApplication.primaryScreen().availableGeometry()
            w = min(1320, int(screen.width() * 0.95))
            h = min(660, int(screen.height() * 0.95))
            self.resize(max(w, 760), max(h, 420))
            self.move(screen.x() + (screen.width() - self.width()) // 2,
                      screen.y() + (screen.height() - self.height()) // 2)
        split = cfg.get_setting("window_splitter", "")
        if not (split and self.main_splitter.restoreState(QByteArray.fromBase64(split.encode("ascii")))):
            self.main_splitter.setSizes([270, 790])
        self._saved_state = cfg.get_setting("window_state", "")
        if self._saved_state:
            self.restoreState(QByteArray.fromBase64(self._saved_state.encode("ascii")))

    def save_layout(self):
        cfg = self.data_group.config_manager
        cfg.set_setting("window_geometry", bytes(self.saveGeometry().toBase64()).decode("ascii"))
        cfg.set_setting("window_state", bytes(self.saveState().toBase64()).decode("ascii"))
        cfg.set_setting("window_splitter", bytes(self.main_splitter.saveState().toBase64()).decode("ascii"))

    def closeEvent(self, event):
        try:
            self.save_layout()
        except Exception:
            import traceback
            traceback.print_exc()
        super().closeEvent(event)

    def _fit_key_column(self):
        t = self.entries_table
        t.resizeColumnToContents(KEY_COL)
        t.setColumnWidth(KEY_COL, min(t.columnWidth(KEY_COL), self.KEY_COL_MAX))

    def create_menu(self):
        """Create menu"""
        menubar = self.menuBar()

        # File Menu
        file_menu = menubar.addMenu("File")

        open_action = QAction("Open File", self)
        open_action.triggered.connect(self.file_open)
        file_menu.addAction(open_action)

        open_save_action = QAction("Open Save Folder", self)
        open_save_action.triggered.connect(self.open_save_folder)
        file_menu.addAction(open_save_action)

        self.save_action = QAction("Save All", self)
        self.save_action.setEnabled(False)
        self.save_action.triggered.connect(self.file_save)
        file_menu.addAction(self.save_action)

        # Submenu for saving individual files
        self.save_submenu = file_menu.addMenu("Save Specific...")
        self.save_submenu.setEnabled(False)

        self.close_action = QAction("Close", self)
        self.close_action.setEnabled(False)
        self.close_action.triggered.connect(self.close_all_files)
        file_menu.addAction(self.close_action)

        file_menu.addSeparator()

        explorer_action = QAction("Open in explorer", self)
        explorer_action.setStatusTip("Open the folder of the open save (or the game's save folder)")
        explorer_action.triggered.connect(self.open_in_explorer)
        file_menu.addAction(explorer_action)

        game_action = QAction("Launch game", self)
        game_action.setStatusTip("Start mywintercar.exe from the game folder (Options > Game Folder...)")
        game_action.triggered.connect(self.launch_game)
        file_menu.addAction(game_action)

        game_steam_action = QAction("Launch game (steam)", self)
        game_steam_action.setStatusTip("Start the game through Steam")
        game_steam_action.triggered.connect(self.launch_game_steam)
        file_menu.addAction(game_steam_action)

        file_menu.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Tools Menu
        tools_menu = menubar.addMenu("Tools")
        self.part_preview_action = QAction("Part Preview", self, checkable=True)
        self.part_preview_action.setStatusTip("The selected car part in 3D in a side panel, with its paint colour")
        tools_menu.addAction(self.part_preview_action)
        tools_menu.addSeparator()

        # Submenu: Parts & Maintenance
        parts_menu = tools_menu.addMenu("Parts & Maintenance")

        self.parts_review_action = QAction("Parts Review", self)
        self.parts_review_action.triggered.connect(self.show_parts_review_dialog)
        self.parts_review_action.setEnabled(False)
        parts_menu.addAction(self.parts_review_action)

        self.report_action = QAction("Rivett Report", self)
        self.report_action.triggered.connect(self.show_report_dialog)
        self.report_action.setEnabled(False)
        parts_menu.addAction(self.report_action)

        self.parts_order_action = QAction("Parts Order", self)
        self.parts_order_action.triggered.connect(self.show_parts_order_dialog)
        self.parts_order_action.setEnabled(False)
        parts_menu.addAction(self.parts_order_action)

        self.amis_order_action = QAction("Amis Order", self)
        self.amis_order_action.triggered.connect(self.show_amis_order_dialog)
        self.amis_order_action.setEnabled(False)
        parts_menu.addAction(self.amis_order_action)

        # Submenu: World & Map
        world_menu = tools_menu.addMenu("World")

        self.map_action = QAction("Map", self)
        self.map_action.triggered.connect(self.show_map_dialog)
        self.map_action.setEnabled(False)
        world_menu.addAction(self.map_action)

        self.teleport_action = QAction("Teleport Object", self)
        self.teleport_action.triggered.connect(self.show_teleport_dialog)
        self.teleport_action.setEnabled(False)
        world_menu.addAction(self.teleport_action)

        self.time_action = QAction("Time", self)
        self.time_action.triggered.connect(self.show_time_dialog)
        self.time_action.setEnabled(False)
        world_menu.addAction(self.time_action)

        self.world_cleaner_action = QAction("Item Cleaner", self)
        self.world_cleaner_action.triggered.connect(self.show_world_cleaner_dialog)
        self.world_cleaner_action.setEnabled(False)
        world_menu.addAction(self.world_cleaner_action)

        # Submenu: Items
        self.items_menu = tools_menu.addMenu("Items")
        self.spawn_action = QAction("Spawn items", self)
        self.spawn_action.triggered.connect(self.show_spawn_dialog)
        self.items_menu.addAction(self.spawn_action)

        cleanup_action = QAction("Clean up items", self)
        cleanup_action.triggered.connect(self.show_cleanup_dialog)
        self.items_menu.addAction(cleanup_action)

        self.items_menu.setEnabled(False)

        tools_menu.addSeparator()

        # Utilities directly in Tools menu
        self.keys_action = QAction("Manage Keys", self)
        self.keys_action.triggered.connect(self.show_keys_dialog)
        self.keys_action.setEnabled(False)
        tools_menu.addAction(self.keys_action)

        self.compare_action = QAction("Compare to Save", self)
        self.compare_action.triggered.connect(self.show_compare_dialog)
        self.compare_action.setEnabled(False)
        tools_menu.addAction(self.compare_action)

        from ui.version import TEST_BUILD
        if TEST_BUILD or not getattr(sys, "frozen", False):
            # developer tool: the list as text, to see what does not group
            export = QAction("Export Entry List (dev)...", self)
            export.setStatusTip("The entries list as a text file: kinds, instances, rows of their own, suspects")
            export.triggered.connect(self.export_entry_list)
            tools_menu.addAction(export)

        self.issue_action = QAction("Car Diagnostics", self)
        self.issue_action.setStatusTip(
            "Will the Corris start, and why not; also values in the open files the game would not expect")
        self.issue_action.triggered.connect(self.show_issue_report)
        self.issue_action.setEnabled(False)
        tools_menu.addAction(self.issue_action)

        # Options Menu
        options_menu = menubar.addMenu("Options")

        self.backup_action = QAction("Make Backup", self)
        self.backup_action.setCheckable(True)
        self.backup_action.setChecked(
            self.data_group.config_manager.get_setting("make_backup", "1") != "0")
        self.backup_action.setStatusTip(
            f"Copy save files to '{save_backup.BACKUP_DIR_NAME}' next to them before saving")
        self.backup_action.toggled.connect(
            lambda on: self.data_group.config_manager.set_setting("make_backup", "1" if on else "0"))
        options_menu.addAction(self.backup_action)

        open_backups_action = QAction("Open Backups Folder", self)
        open_backups_action.triggered.connect(self.open_backups_folder)
        options_menu.addAction(open_backups_action)

        self.game_folder_action = QAction("Game Folder...", self)
        self.game_folder_action.triggered.connect(self.choose_game_folder)
        options_menu.addAction(self.game_folder_action)
        self._update_game_folder_action()
        game_cache_action = QAction("Game Cache...", self)
        game_cache_action.setStatusTip("Data read from your game files for the 3D views: state, rebuild, delete")
        game_cache_action.triggered.connect(self.show_game_cache)
        options_menu.addAction(game_cache_action)
        from ui import three_d
        self.three_d_action = three_d.build_menu(self, options_menu)

        options_menu.addSeparator()
        self.update_action = self._option_action(
            options_menu, "Check For Updates", "check_updates", True,
            "Look for a newer release on GitHub when the editor starts")
        self.euler_action = self._option_action(
            options_menu, "Use Euler Angles", "euler_angles", True,
            "Edit rotations as X/Y/Z angles in degrees instead of a quaternion")
        self.rawnames_action = self._option_action(
            options_menu, "Display Raw Names", "raw_names", False,
            "Show save keys (VIN1331) instead of part names (Alternator 1)",
            self._set_raw_names)
        from ui import names
        names.set_raw(self.rawnames_action.isChecked())
        self.check_action = self._option_action(
            options_menu, "Check issues when saving", "check_issues", True,
            "Warn about impossible values (NaN, wear outside 0-100 ...) before saving")

        options_menu.addSeparator()
        theme_menu = options_menu.addMenu("Theme")
        theme_group = QActionGroup(self)

        self.dark_theme_action = QAction("Dark", self)
        self.dark_theme_action.setCheckable(True)
        self.dark_theme_action.triggered.connect(lambda: self.apply_theme("Dark"))
        theme_menu.addAction(self.dark_theme_action)
        theme_group.addAction(self.dark_theme_action)

        self.light_theme_action = QAction("Light", self)
        self.light_theme_action.setCheckable(True)
        self.light_theme_action.triggered.connect(lambda: self.apply_theme("Light"))
        theme_menu.addAction(self.light_theme_action)
        theme_group.addAction(self.light_theme_action)



        # Help Menu
        help_menu = self.help_menu = menubar.addMenu("?")

        help_action = QAction("Help", self)
        help_action.triggered.connect(self.show_help_dialog)
        help_menu.addAction(help_action)

        bug_action = QAction("Report a Bug...", self)
        bug_action.setStatusTip("Open the editor's issue page on GitHub")
        bug_action.triggered.connect(self.report_bug)
        help_menu.addAction(bug_action)

        nexus_action = QAction("Nexus Mods Page", self)
        nexus_action.setStatusTip("Open the editor's page on Nexus Mods")
        nexus_action.triggered.connect(self.open_nexus_page)
        help_menu.addAction(nexus_action)

        check_updates_action = QAction("Check for Updates...", self)
        check_updates_action.triggered.connect(lambda: self.check_for_updates(manual=True))
        help_menu.addAction(check_updates_action)

        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about_dialog)
        help_menu.addAction(about_action)

        # Debug Menu
        if "--debug" in sys.argv or "-d" in sys.argv or "debug" in sys.argv:
            debug_menu = menubar.addMenu("Debug")
            dump_action = QAction("Dump Unpacked Data", self)
            dump_action.triggered.connect(self.dump_unpacked_data)
            debug_menu.addAction(dump_action)

    #def file_open(self):
    #    """Відкрити файл"""
    #    filename, _ = QFileDialog.getOpenFileName(
    #        self, "Open Save File", "", "Save Files (*.txt);;All Files (*)"
    #    )

    #    if filename:
    #        self.saveFileName = filename
    def file_open(self):
        """Open a single file"""
        with preserve_cwd():
            from ui import file_dialogs
            filename, _ = file_dialogs.open_file(
                self, "Open Save File", "", "Save Files (*.txt);;All Files (*)")

        if filename:
            self.close_all_files()
            if not self.load_file(filename):
                return
            self.save_action.setEnabled(True)
            self.compare_action.setEnabled(True)
            self.issue_action.setEnabled(True)
            self.teleport_action.setEnabled(True)
            self.map_action.setEnabled(True)
            self.statusBar().showMessage(f"Opened: {filename}")
            self.update_list()

    def open_save_folder(self):
        """Open save folder"""
        with preserve_cwd():
            from ui import file_dialogs
            directory = file_dialogs.existing_directory(self, "Select Save Directory")
        if directory:
            # Files to look for
            self.close_all_files()
            target_files = ["savefile.txt", "items2.txt", "carpart.txt", "carparts.txt", "trophies.txt"]
            loaded_count = 0
            for fname in target_files:
                full_path = os.path.join(directory, fname)
                if os.path.exists(full_path) and self.load_file(full_path):
                    loaded_count += 1
            
            if loaded_count > 0:
                self.save_action.setEnabled(True)
                self.teleport_action.setEnabled(True)
                self.compare_action.setEnabled(True)
                self.issue_action.setEnabled(True)
                self.map_action.setEnabled(True)
                self.statusBar().showMessage(f"Loaded {loaded_count} files from {directory}")
                self.update_list()
            else:
                QMessageBox.warning(self, "Error", "No compatible save files found in directory.")

    def load_file(self, filename):
        """Load a save file into files_data. Returns True if it was opened.

        A file the reader could not read completely is NOT opened: saving it back would
        write only the part that was read and lose the rest of the save."""
        try:
            basename = os.path.basename(filename)
            data = self.reader.read_file(filename)
            problem = getattr(self.reader, "last_problem", None)
            if problem:
                hint = ("Saving a partly read file would lose the rest of it. "
                        "Restore it from 'MWE Backups' or from Steam Cloud."
                        if "cut off" in problem else "Choose a save file of the game.")
                self.report_error("Open file", f"{basename} was not opened: {problem}.\n\n{hint}")
                return False
            self.files_data[basename] = data
            self.files_visibility[basename] = True
            self.file_paths[basename] = filename
            
            # Identify ID
            ftype = self.identify_file_type(data, basename)
            self.loaded_file_types[basename] = ftype
            # print(f"Loaded {basename} as {ftype}")
            
            self.update_tools_state()
            self.save_action.setEnabled(True)
            self.close_action.setEnabled(True)
            
            # Add dynamic save action
            self.save_submenu.setEnabled(True)
            action = QAction(f"Save {basename}", self)
            # Use default parameter to capture current filename in lambda
            action.triggered.connect(lambda checked, fname=filename: self.save_single_file(fname))
            self.save_submenu.addAction(action)
            return True

        except Exception as e:
            self.report_error("Open file", f"Could not open {os.path.basename(filename)}.", e)
            return False

    def save_single_file(self, filename):
        """Save a specific file"""
        try:
            basename = os.path.basename(filename)
            if basename in self.files_data:
                data = self.files_data[basename]
                if not self.confirm_save_issues({basename: data}):
                    return
                copy = save_backup.save_with_backup(
                    self.reader, data, filename, self.backup_action.isChecked())
                self.statusBar().showMessage(
                    f"Saved {basename}" + (f" (backup: {os.path.dirname(copy)})" if copy else ""))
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
        
        self.report_action.setEnabled(has_carparts)
        self.parts_review_action.setEnabled(has_carparts)
        self.parts_order_action.setEnabled(has_savefile)
        self.amis_order_action.setEnabled(has_savefile)
        self.time_action.setEnabled(has_savefile)
        self.world_cleaner_action.setEnabled(has_savefile)
        self.items_menu.setEnabled(has_items2)
        self.keys_action.setEnabled(has_savefile)
        if getattr(self, "plugin_manager", None):
            self.plugin_manager.files_changed()

    def close_all_files(self):
        """Closes all loaded files"""
        self.files_data = {}
        self.files_visibility = {}
        self.file_paths = {}
        self.loaded_file_types = {}
        self.carpartsfilename = ""
        self.savefilename = ""
        self.itemsfilename = ""

        self.object_list.clear()
        self.entries_table.setRowCount(0)
        self.dataNavigator = {}
        self.current_view_data = {}
        
        self.update_tools_state()
        self.save_action.setEnabled(False)
        self.save_submenu.clear()
        self.save_submenu.setEnabled(False)
        self.close_action.setEnabled(False)
        self.statusBar().showMessage("All files closed.")

    def file_save(self):
        """Save all loaded files"""
        if not self.confirm_save_issues(
                {b: d for b, d in self.files_data.items() if b in self.file_paths}):
            return
        stamp = save_backup.new_backup_stamp()
        make_backup = self.backup_action.isChecked()
        saved, backup_dir = [], None
        try:
            for basename, data in self.files_data.items():
                if basename in self.file_paths:
                    path = self.file_paths[basename]
                    copy = save_backup.save_with_backup(self.reader, data, path, make_backup, stamp)
                    backup_dir = os.path.dirname(copy) if copy else backup_dir
                    saved.append(basename)
            self.statusBar().showMessage(
                "All files saved." + (f" Backup: {backup_dir}" if backup_dir else ""))
        except Exception as e:
            done = f"\n\nAlready saved: {', '.join(saved)}" if saved else ""
            QMessageBox.critical(self, "Error Saving", f"{e}{done}")

    def check_for_updates(self, manual=False):
        """Ask GitHub for a newer release. manual=True also reports 'up to date' and errors."""
        from ui.update_check import UpdateChecker
        from ui.version import APP_VERSION, RELEASES_URL
        checker = self._update_checker = UpdateChecker(self)

        def done(release, error):
            if release:
                tag = release.get("tag_name", "")
                box = QMessageBox(self)
                box.setIcon(QMessageBox.Information)
                box.setWindowTitle("Update available")
                box.setText(f"{release.get('name') or tag} is available.\n"
                            f"You have version {APP_VERSION}.")
                open_btn = box.addButton("Open download page", QMessageBox.AcceptRole)
                box.addButton("Later", QMessageBox.RejectRole)
                box.exec_()
                if box.clickedButton() is open_btn:
                    from PyQt5.QtCore import QUrl
                    from PyQt5.QtGui import QDesktopServices
                    QDesktopServices.openUrl(QUrl(release.get("html_url") or RELEASES_URL))
            elif manual and error:
                QMessageBox.warning(self, "Check for Updates",
                                    f"Could not reach GitHub:\n{error}\n\nReleases: {RELEASES_URL}")
            elif manual:
                QMessageBox.information(self, "Check for Updates",
                                        f"You have the newest version ({APP_VERSION}).")
            elif error:
                print(f"[update check] {error}")
        checker.finished.connect(done)
        checker.check()

    def confirm_save_issues(self, files):
        """Options > Check issues when saving: warn about impossible values. True = go on."""
        if not self.check_action.isChecked():
            return True
        issues = save_check.find_issues(files)
        if not issues:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Check before saving")
        box.setText(f"Found {len(issues)} value(s) the game would not expect.\nSave anyway?")
        box.setDetailedText(save_check.describe(issues, limit=200))
        box.setInformativeText(save_check.describe(issues, limit=8))
        save_btn = box.addButton("Save anyway", QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Cancel)
        box.exec_()
        return box.clickedButton() is save_btn

    def report_error(self, title, message, exc=None):
        """Show an error instead of swallowing it: message, the exception, details on demand."""
        import traceback
        details = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)) if exc else ""
        if details:
            print(f"[{title}] {message}\n{details}", file=sys.stderr)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(title)
        box.setText(message)
        if exc is not None:
            box.setInformativeText(f"{type(exc).__name__}: {exc}")
            box.setDetailedText(details)
        box.exec_()

    # --- game folder, launching, reports -------------------------------------
    def _config(self):
        return self.data_group.config_manager

    def _update_game_folder_action(self):
        from ui import game_path
        d = game_path.game_dir(self._config())
        how = "chosen" if game_path.saved(self._config()) else "found in Steam"
        tip = f"Game folder ({how}): {d}" if d else "Game folder: not set - choose it here"
        self.game_folder_action.setText("Game Folder..." if d else "Game Folder... (not set)")
        self.game_folder_action.setStatusTip(tip)
        self.game_folder_action.setToolTip(tip)

    def choose_game_folder(self):
        """Options > Game Folder...: pick and remember the My Winter Car folder."""
        from ui import game_path
        cfg = self._config()
        start = game_path.game_dir(cfg) or ""
        with preserve_cwd():
            from ui import file_dialogs
            d = file_dialogs.existing_directory(
                self, "Select the My Winter Car folder (with mywintercar.exe)", start)
        if not d:
            return
        folder = game_path.normalize(d)
        if not folder:
            QMessageBox.warning(self, "Game Folder",
                                f"No {game_path.EXE_NAME} and {game_path.DATA_NAME} in:\n{d}\n\n"
                                "Choose the folder My Winter Car is installed in.")
            return
        cfg.set_setting(game_path.SETTING, folder)
        self._update_game_folder_action()
        if getattr(self, "plugin_manager", None):
            self.plugin_manager.update_requirements()
        self.statusBar().showMessage(f"Game folder: {folder}")
        if getattr(self, "game_cache", None):
            self.game_cache.ensure()

    def set_3d_enabled(self, on):
        """Options > 3D > Enable 3D Views: off frees the Part Preview's OpenGL and keeps the
        game cache from building the Corris model."""
        from ui import three_d
        cfg = self.data_group.config_manager
        cfg.set_setting(three_d.ENABLED, "1" if on else "0")
        if getattr(self, "part_preview", None):
            self.part_preview.set_3d(on)
        if on and getattr(self, "game_cache", None):
            self.game_cache.ensure(quiet=True)
        self.statusBar().showMessage("3D views on" if on else "3D views off: no OpenGL is used", 5000)

    def show_game_cache(self):
        """Options > Game Cache...: what is read from the game files, rebuild, delete."""
        from ui.game_cache_ui import GameCacheDialog
        GameCacheDialog(self, self.game_cache).exec_()

    def open_in_explorer(self):
        paths = list(self.file_paths.values()) if getattr(self, "file_paths", None) else []
        folder = os.path.dirname(paths[0]) if paths else os.path.join(
            os.path.expanduser("~"), "AppData", "LocalLow", "Amistech", "My Winter Car")
        if os.path.isdir(folder):
            os.startfile(folder)
        else:
            QMessageBox.information(self, "Open in explorer", f"Folder not found:\n{folder}")

    def launch_game(self):
        from ui import game_path
        if not game_path.game_dir(self._config()):
            self.choose_game_folder()
            if not game_path.game_dir(self._config()):
                return
        try:
            d = game_path.launch(self._config())
            self.statusBar().showMessage(f"Started the game from {d}")
        except Exception as e:
            QMessageBox.warning(self, "Launch game", f"Could not start the game:\n{e}")

    def launch_game_steam(self):
        from ui import game_path
        try:
            game_path.launch_steam()
            self.statusBar().showMessage("Asked Steam to start My Winter Car")
        except Exception as e:
            QMessageBox.warning(self, "Launch game (steam)", f"Could not start Steam:\n{e}")

    def show_issue_report(self):
        """Tools > Car Diagnostics (replaces the old Issue Report): one window, kept open."""
        from ui.dialogs.diagnostics_dialog import DiagnosticsDialog
        dlg = getattr(self, "_diagnostics_dialog", None)
        if dlg is None:
            dlg = self._diagnostics_dialog = DiagnosticsDialog(self)
        else:
            dlg.refresh()
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def report_bug(self):
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices
        from ui.version import ISSUES_URL
        QDesktopServices.openUrl(QUrl(ISSUES_URL))

    def open_nexus_page(self):
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices
        from ui.version import NEXUS_URL
        QDesktopServices.openUrl(QUrl(NEXUS_URL))

    def open_backups_folder(self):
        paths = list(self.file_paths.values()) if getattr(self, "file_paths", None) else []
        if not paths:
            QMessageBox.information(self, "Backups",
                                    "Open a save file first: backups are kept next to the save files, "
                                    f"in the '{save_backup.BACKUP_DIR_NAME}' folder.")
            return
        root = save_backup.backup_root(paths[0])
        if not os.path.isdir(root):
            QMessageBox.information(self, "Backups", f"No backups yet.\n\nThey will be saved to:\n{root}")
            return
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(root))
        
    def update_list(self):
        self.object_list.clear()
        self.dataNavigator = {}
        self.current_view_data = {}
        
        # Combine data from visible files
        for filename, visible in self.files_visibility.items():
            if visible and filename in self.files_data:
                self.current_view_data.update(self.files_data[filename])

        grouped_data, ungrouped_data = self.data_group.group_data(self.current_view_data)
        
        def nav_name(key):
            # Two parts can share a display name (e.g. three "Register Plate" kinds):
            # keep both visible by adding the save key to the later one
            name = self.translate_vin(key)
            return name if name not in self.dataNavigator else f"{name} ({key})"
        for key, content in grouped_data.items():
            self.dataNavigator[nav_name(key)] = {
                "key": key,
                "entries": content
            }
        for data in ungrouped_data:
            self.dataNavigator[nav_name(data)] = {
                "key": data,
                "entries": [data]
            }
        # Add to the list: part kinds with their instances under them (ui/entry_tree.py)
        from ui.entry_tree import attach_params, build_groups
        attach_params(self.dataNavigator)
        f = self.filter_input.lower()

        def entry_hits(name):
            return [e for e in self.dataNavigator[name]["entries"]
                    if f in e.lower() or f in self.translate_vin(e).lower()]
        data = self.current_view_data
        groups = build_groups({n: v["key"] for n, v in self.dataNavigator.items()},
                              is_kind=lambda k: (data.get(k) or {}).get("type") == "INT")
        for name, instances in groups:
            if f in name.lower():
                self.object_list.add_group(name, instances)
                continue
            kids = [c for c in instances if f in c.lower()]
            if kids:
                self.object_list.add_group(name, kids, expanded=True)
                continue
            # no name matches: single values whose key or name matches, as rows of their own
            # (a made-up kind row of variants without a counter is no entry: only its instances)
            for n in ([name] if name in self.dataNavigator else []) + instances:
                for entry in entry_hits(n):
                    self.object_list.addItem(entry)

    def export_entry_list(self):
        """Tools > Export Entry List (dev): the list as shown (the search applies) as text."""
        if not getattr(self, "dataNavigator", None):
            QMessageBox.information(self, "Export Entry List", "Open a save first.")
            return
        from PyQt5.QtWidgets import QFileDialog
        from ui.entry_tree import export_text
        path, _ = QFileDialog.getSaveFileName(self, "Export Entry List", "mwe_entry_list.txt", "Text (*.txt)")
        if not path:
            return
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(export_text(self.object_list, self.dataNavigator, self.current_view_data))
        self.statusBar().showMessage(f"Entry list saved to {path}")
    def show_teleport_dialog(self):
        """Show teleport dialog"""
        dialog = TeleportDialog(self)
        dialog.exec_()

    def show_spawn_dialog(self):
        """Show spawn items dialog"""
        dialog = SpawnItemDialog(self)
        dialog.exec_()

    def show_help_dialog(self):
        """Show help dialog"""
        dialog = HelpDialog(self)
        dialog.exec_()

    def show_about_dialog(self):
        """Show about dialog"""
        dialog = AboutDialog(self)
        dialog.exec_()

    def show_report_dialog(self):
        """Show Rivett report"""
        data = self.files_data.get(self.carpartsfilename)
        if not data:
            data = self.files_data.get(self.carpartfilename)
        
        if not data:
             QMessageBox.warning(self, "Error", "carparts.txt (or carpart.txt) not loaded")
             return

        dialog = ReportDialog(data, self)
        if dialog.exec_() == QDialog.Accepted:
            # Updating is passed by reference, but if we need to reload or something
            # self.files_data["carparts.txt"] = dialog.get_data() # Not needed if dict modified in place
            self.update_list()

    def show_parts_review_dialog(self):
        """Show Parts Review dialog"""
        dialog = PartsReviewDialog(self.files_data, self)
        dialog.exec_()

    def show_keys_dialog(self):
        """Show keys management dialog"""
        if "savefile" not in self.loaded_file_types.values():
             QMessageBox.warning(self, "Error", "savefile.txt not loaded")
             return
             
        data = self.files_data[self.savefilename]
        
        # Prepare keys data
        # Mapping: Dialog Name -> Savefile Key
        key_map = {
            "bachglotz": "bachglotzKey",
            "gifu": "gifuKey",
            "home": "homeKey",
            "rivett": "rivettKey"
        }
        
        current_states = {}
        for ui_name, save_key in key_map.items():
            if save_key == "bachglotzKey":
                current_states[ui_name] = bool(data["KeyFerndale"]["value"])
            elif save_key == "gifuKey":
                current_states[ui_name] = bool(data["GifuAvailable"]["value"])
            elif save_key == "homeKey":
                current_states[ui_name] = bool(data["KeyHome"]["value"])
            elif save_key == "rivettKey":
                current_states[ui_name] = data["08609553"]["value"] == 3
                
        dialog = KeysDialog(self)
        dialog.set_data(current_states)
        
        if dialog.exec_() == QDialog.Accepted:
            new_states = dialog.get_data()
            # Logic to update savefile data
            # User will implement logic here
            for ui_name, is_active in new_states.items():
                save_key = key_map.get(ui_name)
                if save_key:
                    # Example update logic (uncomment to enable)
                    # if save_key in data:
                    #     data[save_key]["value"] = is_active
                    # else:
                    #     # Create new entry if needed
                    #     pass
                    if save_key == "bachglotzKey":
                        data["KeyFerndale"]["value"] = int(is_active)
                    elif save_key == "gifuKey":
                        data["GifuAvailable"]["value"] = is_active
                    elif save_key == "homeKey":
                        data["KeyHome"]["value"] = int(is_active)
                    elif save_key == "rivettKey":
                        data["08609553"]["value"] = 3 if is_active else 1
            
            # Update internal data storage and refresh list (files_data update is redundant if dict matches, but ensures consistency)
            self.files_data[self.savefilename] = data
            self.update_list()

    def show_cleanup_dialog(self):
        """Show cleanup items dialog"""
        dialog = CleanItemsDialog(self)
        dialog.exec_()

    def show_compare_dialog(self):
        """Show compare dialog"""
        dialog = CompareOptionsDialog(self.files_data, self)
        dialog.exec_()

    def show_map_dialog(self, focus_transform_key=None):
        """Show Map dialog"""
        dialog = MapDialog(self.files_data, self, focus_transform_key)
        dialog.exec_()

    def show_parts_order_dialog(self):
        """Show parts order dialog"""
        target_data = self.files_data.get(self.savefilename)
        if not target_data:
            QMessageBox.warning(self, "Error", "savefile.txt not loaded")
            return

        dialog = PartsOrderDialog(self) # Pass data? The dialog seems to use its own logic or expects data?
        # Checking PartsOrderDialog ... it likely modifies self.parsedData if passed or accessed via parent? 
        # Wait, the current implementation (lines 526+) calculates stuff and modifies self.parsedData directly.
        # I need to modify target_data instead of self.parsedData.
        
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()

            # Your data processing logic
            # print("Parts Order Applied:")
            # print(f"Price: {data['price']}")
            # print(f"Items: {data['items']}")

            # Example of converting items to list of numbers
            try:
                item_ids = [int(x.strip()) for x in data['items'].split(',') if x.strip()]
                price_val = int(data['price'])
                # print(f"Parsed IDs: {item_ids}, Parsed Price: {price_val}")

                # Ensure OrderYP exists
                if "OrderYP" not in target_data:
                     # Handle error or create?
                     pass
                     
                prOrderIndex = target_data["OrderYP"]["value"] + 1

                target_data["OrderYP"]["value"] = prOrderIndex

                order = [f"int({int(price_val)})"]

                for item_id in item_ids:
                    order.append(f"int({item_id})")
                target_data[f"OrderYP{prOrderIndex}"] = {
                    "value": order,
                    "type": "LIST"
                }

                if data["instant"]:
                    # Instant Delivery - Use Coords
                    try:
                        tx = float(data["x"])
                        ty = float(data["y"])
                        tz = float(data["z"])
                        target_data[f"OrderYP{prOrderIndex}ID2"] = {
                            "value": 100000,
                            "type": "FLOAT"
                        }
                        target_data[f"OrderYP{prOrderIndex}ID3"] = {
                            "value": Transform(Vector3(tx, ty, tz), Vector4(0.027, -0.266, 0.016, 0.963), Vector3(1.0, 1.0, 1.0), 'ITEM'),
                            "type": "TRANSFORM"
                        }
                    except ValueError as e:
                         self.report_error("Parts order", "Delivery coordinates must be numbers; "
                                           "the order was added without a delivery point.", e)
                else:
                    # Time-based Delivery
                    target_data[f"OrderYP{prOrderIndex}ID3"] = {
                        "value": data["time"],
                        "type": "FLOAT"
                    }
                    
                self.update_list()
            except Exception as e:
                self.report_error("Parts order", "Could not add the order.", e)

    def show_amis_order_dialog(self):
        """Show Amis order dialog"""
        target_data = self.files_data.get(self.savefilename)
        if not target_data:
            QMessageBox.warning(self, "Error", "savefile.txt not loaded")
            return

        dialog = AmisOrderDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            data = dialog.get_data()

            # Your data processing logic
            # print("Parts Order Applied:")
            # print(f"Price: {data['price']}")
            # print(f"Items: {data['items']}")

            # Example of converting items to list of numbers
            try:
                item_ids = [x.strip() for x in data['items'].split(',') if x.strip()]
                price_val = int(data['price'])
                # print(f"Parsed IDs: {item_ids}, Parsed Price: {price_val}")

                prOrderIndex = target_data["OrderAMIS"]["value"] + 1

                target_data["OrderAMIS"]["value"] = prOrderIndex

                order = [f"int({int(price_val)})"]

                for item_id in item_ids:
                    order.append(f"string({item_id})")
                target_data[f"OrderAMIS{prOrderIndex}"] = {
                    "value": order,
                    "type": "LIST"
                }
                
                if data["instant"]:
                    # Instant Delivery - Use Coords
                    try:
                        tx = float(data["x"])
                        ty = float(data["y"])
                        tz = float(data["z"])
                        target_data[f"OrderAMIS{prOrderIndex}ID2"] = {
                            "value": 100000,
                            "type": "FLOAT"
                        }
                        target_data[f"OrderAMIS{prOrderIndex}ID3"] = {
                             "value": Transform(Vector3(tx, ty, tz), Vector4(0.027, -0.266, 0.016, 0.963), Vector3(1.0, 1.0, 1.0), 'ITEM'),
                             "type": "TRANSFORM"
                        }
                    except ValueError as e:
                         self.report_error("Amis order", "Delivery coordinates must be numbers; "
                                           "the order was added without a delivery point.", e)
                else:
                    # Time-based Delivery
                    target_data[f"OrderAMIS{prOrderIndex}ID2"] = {
                        "value": data["time"],
                        "type": "FLOAT"
                    }
                    
                self.update_list()
            except Exception as e:
                self.report_error("Amis order", "Could not add the order.", e)

    def show_teleport_dialog(self):
        """Show teleport dialog"""
        dialog = TeleportDialog(self.files_data, self)
        if dialog.exec_() == QDialog.Accepted:
            self.on_item_changed() # Update list in case something changed

    def show_filter_dialog(self):
        """Show filter dialog"""
        dialog = FilterDialog(self.files_visibility, self)
        if dialog.exec_() == QDialog.Accepted:
            self.files_visibility = dialog.get_visibility()
            self.update_list()

    def on_table_click(self, row, col):
        try:
            # Only allow editing Value column (index 0)
            if col != 0:
                return
            
            item = self.entries_table.item(row, col)
            if not item:
                return

            key_item = self.entries_table.item(row, KEY_COL)
            # Retrieve raw key from UserRole
            key = key_item.data(Qt.UserRole)
            if not key:
                # Fallback if UserRole not set (shouldn't happen with new logic)
                key = key_item.text().split(" ")[0]

            # Get data using the specific key
            data = self.current_view_data[key]
            
            # Determine type
            val_type = data.get("type", "STRING")
            current_val = data.get("value")

            if val_type == "FLOAT":
                new_val, ok = QInputDialog.getDouble(self, "Edit Value", f"Edit {key}:", float(current_val), -1000000, 1000000, 4)
                if ok:
                    data["value"] = new_val
                    item.setText(str(new_val))
            elif val_type == "INT": # Assuming INT type exists or logic similar
                 new_val, ok = QInputDialog.getInt(self, "Edit Value", f"Edit {key}:", int(str(current_val)))
                 if ok:
                    data["value"] = new_val
                    item.setText(str(new_val))
            elif val_type == "BOOL":
                # Toggle or dialog? Let's use dialog for consistency or custom logic
                items = ["True", "False"]
                current_idx = 0 if str(current_val).lower() == "true" else 1
                new_val, ok = QInputDialog.getItem(self, "Edit Value", f"Edit {key}:", items, current_idx, False)
                if ok:
                    data["value"] = True if new_val == "True" else False
                    item.setText(str(data["value"]))
            elif val_type == "STRING":
                 new_val, ok = QInputDialog.getText(self, "Edit Value", f"Edit {key}:", QLineEdit.Normal, str(current_val))
                 if ok:
                    data["value"] = new_val
                    item.setText(new_val)
            else:
                self.open_complex_editor(key, val_type, data)
            self._set_info_cell(row, key, val_type, data.get("value"), self._current_group_key())
                
        except Exception as e:
            self.report_error("Edit value", "Could not edit this value.", e)

    def open_complex_editor(self, key, val_type, data):
        """Open editor for complex types"""
        dialog = None
        if val_type == "LIST":
             dialog = EditArrayDialog(data["value"], self)
        elif val_type == "VECTOR":
            dialog = EditVectorDialog(data["value"], self)
        elif val_type == "TRANSFORM":
            dialog = EditTransformDialog(data["value"], self)
        elif val_type == "COLOR":
            dialog = EditColorDialog(data["value"], self)
        elif val_type == "DICTIONARY":
             dialog = EditDictionaryDialog(data["value"], self)
        
        if dialog and dialog.exec_() == QDialog.Accepted:
             new_data = dialog.get_data()
             data["value"] = new_data
             # Update UI display for list/complex item
             self.on_item_changed()
        elif not dialog:
            QMessageBox.information(self, "Edit Value", f"Complex editor for {val_type} not implemented yet.")

    def on_item_changed(self):
        try:
            if not self.object_list.currentItem():
                # print("No item selected")
                return
                
            current_text = self.object_list.currentItem().text()
            group_info = {}
            entries = []
            if current_text not in self.dataNavigator:
                if current_text not in self.current_view_data.keys():
                    # a kind row made up for variants without a counter: nothing to show
                    self.entries_table.setRowCount(0)
                    return
                else:
                    entries = [current_text]
            else:
                group_info = self.dataNavigator[current_text]
                entries = group_info["entries"]
            
            # print(f"Entries: {len(entries)}")
            
            for r in range(self.entries_table.rowCount()):
                old = self.entries_table.cellWidget(r, INFO_COL)
                if old is not None:
                    old.hide()
                    self.entries_table.removeCellWidget(r, INFO_COL)
            self.entries_table.setRowCount(len(entries))
            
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
                self.entries_table.setItem(row, VALUE_COL, QTableWidgetItem(display_value))
                self._set_info_cell(row, key, val_type, value, group_info.get("key"))
                
                # Set Key (Col 1)
                from ui import names
                param = names.param_of(key, group_info.get("key"))
                key_text = f"{key} - {param} ({val_type})" if param else f"{key} ({val_type})"
                key_item = QTableWidgetItem(key_text)
                key_item.setFlags(key_item.flags() ^ Qt.ItemIsEditable)
                # Store the raw key in UserRole for easy retrieval
                key_item.setData(Qt.UserRole, key)
                key_item.setToolTip(key_text)
                self.entries_table.setItem(row, KEY_COL, key_item)
            self._fit_key_column()

        except Exception as e:
            # runs on every click in the list: status bar + console, no pop-up
            import traceback
            traceback.print_exc()
            self.statusBar().showMessage(f"Could not show this entry: {type(e).__name__}: {e}", 15000)

    # ------------------------------------------------------------------ Info column

    def _current_group_key(self):
        item = self.object_list.currentItem()
        if not item:
            return None
        return (self.dataNavigator.get(item.text()) or {}).get("key")

    def _set_info_cell(self, row, key, val_type, value, group_key):
        """Info column: meaning of the value, colour square or [Map] button (ui/value_info.py)."""
        from ui import value_info
        data = self.current_view_data
        lookup = lambda k: (data.get(k) or {}).get("value")
        inf = value_info.info(key, val_type, value, group_key, lookup)
        old = self.entries_table.cellWidget(row, INFO_COL)
        if old is not None:
            old.hide()          # removeCellWidget deletes it only later
            self.entries_table.removeCellWidget(row, INFO_COL)
        item = QTableWidgetItem("" if inf.pos else inf.text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        if inf.tip:
            item.setToolTip(inf.tip)
        if inf.color is not None:
            pix = QPixmap(14, 14)
            pix.fill(inf.color)
            painter = QPainter(pix)
            painter.setPen(QColor(128, 128, 128))
            painter.drawRect(0, 0, 13, 13)
            painter.end()
            item.setIcon(QIcon(pix))
        self.entries_table.setItem(row, INFO_COL, item)
        if inf.pos:
            cell = QWidget()
            lay = QHBoxLayout(cell)
            lay.setContentsMargins(2, 0, 2, 0)
            lay.setSpacing(6)
            btn = QPushButton("Map")
            btn.setStyleSheet("padding: 0px 10px; min-height: 0px;")
            btn.setFixedHeight(22)
            btn.setToolTip("Show this point on a small map")
            btn.clicked.connect(lambda _=False, k=key, p=inf.pos: self._show_mini_map(k, p))
            lay.addWidget(btn)
            label = QLabel(inf.text)
            label.setToolTip(inf.tip)
            lay.addWidget(label, 1)
            self.entries_table.setCellWidget(row, INFO_COL, cell)

    def _show_mini_map(self, key, pos):
        from ui.dialogs.mini_map_dialog import MiniMapDialog
        try:
            MiniMapDialog(self.translate_vin(key) or key, pos, self).exec_()
        except Exception as e:
            self.report_error("Map", "Could not open the map.", e)

    def translate_vin(self, key):
        # One name base for every window (ui/names.py); Display Raw Names is applied there
        from ui import names
        return names.display_name(key)

    def _set_raw_names(self, on):
        """Options > Display Raw Names: every window shows keys instead of names."""
        from ui import names
        names.set_raw(on)
        self.update_list()

    def _option_action(self, menu, text, setting, default, tip, on_change=None):
        """A checkable Options entry stored in mwe.ini as "1"/"0"."""
        cfg = self.data_group.config_manager
        act = QAction(text, self)
        act.setCheckable(True)
        act.setChecked(cfg.get_setting(setting, "1" if default else "0") != "0")
        act.setStatusTip(tip)
        act.setToolTip(tip)

        def changed(on):
            cfg.set_setting(setting, "1" if on else "0")
            if on_change:
                on_change(on)
        act.toggled.connect(changed)
        menu.addAction(act)
        return act

    def show_time_dialog(self):
        #print(self.loaded_file_types)
        """Show Time dialog with read-only timetable"""
        if "savefile" not in self.loaded_file_types.values():
            QMessageBox.warning(self, "Error", "savefile.txt not loaded")
            return
            
        data = self.files_data[self.savefilename]
        
        # Identify key entries for Time/Day (assuming keys exist for demonstration)
        # In MSC: 'worldtime' (float total time), but usually day/hour is derived.
        # "player" prefix often has "playerday" or similar.
        # Let's search keys related to 'time' in data.
        
        val_time = data["WorldTime"]["value"]
        val_day = data["WorldDay"]["value"]
        
        
        
        # "gametime" or "timeofday" - assume 0-24
        # Extract time and day from data
        data = self.current_view_data
        
        # WorldTime
        val_time = 0.0
        if "WorldTime" in data:
            val_time = data["WorldTime"]["value"]
            
        # WorldDay
        val_day = 0
        if "WorldDay" in data:
            val_day = data["WorldDay"]["value"]
            
        # Timetable
        # Let's check for keys containing "timetable"
        timetable = {}
        for key in data.keys():
            if "timetable" in key.lower() and "type" in data[key] and data[key]["type"] == "FLOAT":
                timetable[key] = data[key]["value"]
        
        dialog = TimeDialog(self)
        dialog.set_data(val_time, val_day, timetable)
        
        if dialog.exec_() == QDialog.Accepted:
            new_t, new_d = dialog.get_data()
            data["WorldTime"]["value"] = int(new_t)
            data["WorldDay"]["value"] = int(new_d)
            # Update list
            self.update_list()

    def show_world_cleaner_dialog(self):
        """Show World Cleaner dialog"""
        dialog = WorldCleanerDialog(self.files_data, self)
        if dialog.exec_() == QDialog.Accepted:
            self.statusBar().showMessage("World Cleaner applied.")
            self.update_list()

    def on_search_text_changed(self, text):
        self.filter_input = text
        self.update_list()

    def dump_unpacked_data(self):
        if not self.files_data:
            QMessageBox.warning(self, "No Files Open", "There are no open save files to dump.")
            return
            
        import datetime
        import json
        
        # Format date and time
        now_str = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        folder_name = f"dump-{now_str}"
        
        try:
            os.makedirs(folder_name, exist_ok=True)
            
            def serialize_value(val):
                cls_name = val.__class__.__name__
                if cls_name == "Vector3":
                    return {"x": val.x, "y": val.y, "z": val.z}
                elif cls_name == "Vector4":
                    return {"x": val.x, "y": val.y, "z": val.z, "w": val.w}
                elif cls_name == "Color":
                    return {"r": val.r, "g": val.g, "b": val.b, "a": val.a}
                elif cls_name == "Transform":
                    return {
                        "pos": serialize_value(val.pos),
                        "rot": serialize_value(val.rot),
                        "scale": serialize_value(val.scale),
                        "layer": val.layer
                    }
                elif isinstance(val, list):
                    return [serialize_value(item) for item in val]
                elif isinstance(val, dict):
                    return {k: serialize_value(v) for k, v in val.items()}
                return val
            
            for basename, data in self.files_data.items():
                serialized_data = {}
                for entry_name, content in data.items():
                    serialized_data[entry_name] = {
                        "value": serialize_value(content["value"]),
                        "type": content["type"]
                    }
                
                file_path = os.path.join(folder_name, f"{basename}.json")
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(serialized_data, f, indent=4, ensure_ascii=False)
            
            # Open the folder in Explorer for user convenience
            try:
                abs_path = os.path.abspath(folder_name)
                os.startfile(abs_path)
            except Exception:
                pass
                
            QMessageBox.information(
                self, "Success",
                f"Successfully dumped {len(self.files_data)} files to folder:\n\"{folder_name}\""
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to dump data: {e}")

    def apply_theme(self, theme_name):
        from PyQt5.QtWidgets import QApplication
        
        # Save theme setting persistently
        self.data_group.config_manager.set_setting("theme", theme_name)
        
        # Set dynamic property on QApplication instance
        app = QApplication.instance()
        if app:
            app.setProperty("theme_name", theme_name)
            
        # Select style sheet
        qss = DARK_THEME if theme_name == "Dark" else LIGHT_THEME
        
        # Apply to entire application
        if app:
            app.setStyleSheet(qss)
            
        # Update checkmarks in UI
        if hasattr(self, 'dark_theme_action') and hasattr(self, 'light_theme_action'):
            self.dark_theme_action.setChecked(theme_name == "Dark")
            self.light_theme_action.setChecked(theme_name == "Light")
        if getattr(self, "part_preview", None):
            self.part_preview.theme_changed()
        if getattr(self, "plugin_manager", None):
            self.plugin_manager.theme_changed(theme_name)
