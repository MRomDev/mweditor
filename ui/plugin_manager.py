"""Plugin system for My Winter Editor.

A plugin is a folder in  <MWE folder>/plugins/<name>/  with

  plugin.json   {"id": "hd_map", "name": "HD Map", "version": "1.0",
                 "description": "...", "entry": "plugin.py", "api": 1,
                 "requires": ["game_path"]}    optional: menu items disabled until met
                 requirements: "game_path" (game folder known), "vin_save" (an open
                 carparts.txt with the Corris VIN)
  plugin.py     def register(api): ...      (called once at start-up)

`api` is a PluginAPI:
  main_window, files_data, config, plugin_dir
  loaded_file("carparts" | "savefile" | "items2")   data of an open save file or None
  add_menu_action(text, cb, menu=None)   menu=None: Plugins menu; "Tools/Corris": that menu
  on_files_changed(cb)                   cb() after save files are opened or closed
  theme, on_theme_changed(cb)            "Dark" / "Light"; cb(name) when the user switches
  register_map_provider(p), tiled_map_provider(dir, name), log(msg)
  game_dir, game_data_dir                My Winter Car folder / its mywintercar_Data (or None)
  diagnose(carparts=None, savefile=None, live=False)   Corris start findings (ui.diagnostics);
                                         defaults to the open carparts.txt / savefile.txt
  will_start(findings)                   "yes" / "maybe" / "no"
  diagnostics                            the ui.diagnostics module (Finding, Fix, Edit,
                                         severities, apply_fix)
  register_diagnostics_source(id, title, provider, refresh_ms=0, actions=None)
                                         another car state for Tools > Car Diagnostics, e.g. a
                                         live snapshot from a game mod (see diagnostics.Source)
  open_diagnostics(source_id=None)       show the Car Diagnostics window
Plugins can be switched on and off in the "Plugins" menu (applied after a restart; stored
in mwe.ini). A plugin with heavy libraries ships them in its own folder (see corris_vin).

<MWE folder> is the folder of mweditor.exe, or the source folder when run from source.
"""

import importlib.util
import json
import os
import sys
import traceback

from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import QAction, QMessageBox

API_VERSION = 1


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def plugins_dir():
    return os.path.join(app_dir(), "plugins")


class PluginInfo:
    def __init__(self, path, meta):
        self.path = path
        self.meta = meta
        self.id = str(meta.get("id") or os.path.basename(path))
        self.name = meta.get("name", self.id)
        self.version = str(meta.get("version", ""))
        self.description = meta.get("description", "")
        self.entry = meta.get("entry", "plugin.py")
        self.api = int(meta.get("api", API_VERSION))
        # what the plugin needs to work, e.g. ["game_path"]: its menu items stay
        # disabled (with a tooltip saying why) until the requirement is met
        req = meta.get("requires", [])
        self.requires = [str(r) for r in (req if isinstance(req, list) else [req])]
        for r in EXTRA_REQUIRES.get(self.id, []):     # plugins made before a requirement existed
            if r not in self.requires:
                self.requires.append(r)
        self.menu_actions = []      # every QAction the plugin added, wherever it lives
        self.enabled = True
        self.loaded = False
        self.error = None
        self.module = None
        self.actions = []


# Requirements added by the editor for plugins whose plugin.json is older than the requirement
# (the Corris VIN Viewer 1.0 Alpha only declares game_path, but it shows the VIN of the open save).
EXTRA_REQUIRES = {"corris_vin": ["vin_save"]}


def _vin_save_open(main_window):
    """An open carparts.txt that has the Corris VIN (VINGen4)."""
    name = getattr(main_window, "carpartsfilename", "")
    data = getattr(main_window, "files_data", {}).get(name) if name else None
    return bool(data) and "VINGen4" in data


def _game_dir_known(config):
    from ui import game_path
    return game_path.game_dir(config) is not None


class PluginAPI:
    """What a plugin gets in register(api)."""

    api_version = API_VERSION

    def __init__(self, manager, info):
        self._manager = manager
        self._info = info
        self.main_window = manager.main_window
        self.plugin_dir = info.path
        self.plugin_id = info.id

    # --- data ---------------------------------------------------------------
    @property
    def files_data(self):
        """{filename: {key: entry}} of the save files currently open in the editor."""
        return getattr(self.main_window, "files_data", {})

    @property
    def config(self):
        return self._manager.config

    def loaded_file(self, kind):
        """Data of an open save file by kind: "carparts", "savefile" or "items2" (None if not open)."""
        mw = self.main_window
        name = {"carparts": getattr(mw, "carpartsfilename", ""),
                "savefile": getattr(mw, "savefilename", ""),
                "items2": getattr(mw, "itemsfilename", "")}.get(kind, "")
        return self.files_data.get(name) if name else None

    def on_files_changed(self, callback):
        """callback() runs whenever save files are opened or closed in the editor."""
        self._manager.files_changed_callbacks.append(callback)

    @property
    def theme(self):
        """Current editor theme: "Dark" or "Light" (the app stylesheet is already applied)."""
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance()
        name = app.property("theme_name") if app else None
        return name or self.config.get_setting("theme", "Dark")

    def on_theme_changed(self, callback):
        """callback(theme_name) runs when the user switches the editor theme."""
        self._manager.theme_changed_callbacks.append(callback)

    # --- UI -----------------------------------------------------------------
    def add_menu_action(self, text, callback, checkable=False, checked=False, menu=None):
        """Add a menu action.

        menu=None puts it in the plugin's section of the Plugins menu; a path such as
        "Tools" or "Tools/Corris" puts it in that menu of the menu bar (sub-menus are
        created when missing).
        """
        act = QAction(text, self.main_window)
        act.setCheckable(checkable)
        if checkable:
            act.setChecked(checked)
        act.triggered.connect(callback)
        self._info.menu_actions.append(act)
        if menu:
            self._manager.menu_at(menu).addAction(act)
        else:
            self._info.actions.append(act)
        return act

    # --- game ---------------------------------------------------------------
    @property
    def game_dir(self):
        """My Winter Car folder (with mywintercar.exe) set in Options > Game Folder, or found
        in Steam; None if unknown. Declare "requires": ["game_path"] in plugin.json if the
        plugin cannot work without it."""
        from ui import game_path
        return game_path.game_dir(self.config)

    @property
    def game_data_dir(self):
        """The mywintercar_Data folder, or None."""
        from ui import game_path
        return game_path.data_dir(self.config)

    @property
    def game_cache(self):
        """game_cache.manager.CacheManager: data MWE reads from the user's game files, in one
        place for all plugins (products "corris": the Corris model, "parts": bolts, install
        points, spawners, wiring). get(name) -> folder if fresh, else None (never blocks)."""
        return self.main_window.game_cache.manager()

    @property
    def three_d_enabled(self):
        """False when the user turned 3D off (Options > 3D): then make no OpenGL view."""
        from ui import three_d
        return three_d.enabled(self.config)

    def game_cache_ensure(self, names, callback):
        """Build the products if needed, in the background; callback({name: folder} | None,
        error text | None) runs in the GUI thread (at once when they are fresh)."""
        self.main_window.game_cache.ensure([names] if isinstance(names, str) else names, callback)

    # --- diagnostics --------------------------------------------------------
    @property
    def diagnostics(self):
        """The ui.diagnostics module: Finding, Fix, Edit, BLOCKER/CHANCE/WARNING/INFO, SYSTEMS,
        apply_fix(). Plugins build their own findings and menus on it."""
        from ui import diagnostics
        return diagnostics

    def diagnose(self, carparts=None, savefile=None, live=False):
        """Findings for a car (carparts.txt key format). Without arguments: the open save."""
        if carparts is None:
            carparts = self.loaded_file("carparts")
            if savefile is None:
                savefile = self.loaded_file("savefile")
        if carparts is None:
            return []
        return self.diagnostics.diagnose(carparts, savefile, live=live)

    def will_start(self, findings):
        return self.diagnostics.will_start(findings)

    def register_diagnostics_source(self, source_id, title, provider, refresh_ms=0, actions=None):
        """Offer another car state in Tools > Car Diagnostics ("Car state from" list).
        provider() -> None or {"carparts": {...}, "savefile": {...}, "findings": [...],
        "status": "...", "live": True}; see ui.diagnostics.Source. refresh_ms > 0 re-reads
        it that often while the window shows it. actions: [(button text, callback(window))]
        shown in the window while this source is selected (e.g. install a game mod); a third
        item visible(window) -> bool shows the button only while it returns True."""
        d = self.diagnostics
        return d.register_source(d.Source(f"{self.plugin_id}:{source_id}", title, provider,
                                          refresh_ms, actions))

    def open_diagnostics(self, source_id=None):
        """Show the Car Diagnostics window, optionally on one of this plugin's sources."""
        mw = self.main_window
        mw.show_issue_report()
        dlg = getattr(mw, "_diagnostics_dialog", None)
        if dlg is not None and source_id:
            dlg._fill_sources()
            i = dlg.source_box.findData(f"{self.plugin_id}:{source_id}")
            if i >= 0:
                dlg.source_box.setCurrentIndex(i)
        return dlg

    # --- hooks --------------------------------------------------------------
    def register_map_provider(self, provider, priority=10):
        """Replace the map picture in the map views (see ui.world_map.MapProvider)."""
        from ui import world_map
        world_map.register_map_provider(provider, priority)

    def tiled_map_provider(self, directory, name):
        """Provider for a tile pyramid folder (manifest.json + tiles/)."""
        from ui import world_map
        return world_map.TiledMapProvider(lambda: world_map.FileTileSource(directory, name), name)

    def log(self, message):
        print(f"[plugin {self.plugin_id}] {message}")


class PluginManager:
    def __init__(self, main_window, config):
        self.main_window = main_window
        self.config = config
        self.plugins = []
        self.menu = None
        self.files_changed_callbacks = []
        self.theme_changed_callbacks = []

    def theme_changed(self, name):
        """Called by the main window after the theme was switched."""
        for cb in list(self.theme_changed_callbacks):
            try:
                cb(name)
            except Exception:
                print(f"[plugins] theme-changed callback failed:\n{traceback.format_exc(limit=3)}")

    def files_changed(self):
        """Called by the main window after save files were opened or closed."""
        self.update_requirements()
        for cb in list(self.files_changed_callbacks):
            try:
                cb()
            except Exception:
                print(f"[plugins] files-changed callback failed:\n{traceback.format_exc(limit=3)}")

    def menu_at(self, path):
        """The menu-bar menu at "Top/Sub/..." (created when missing)."""
        from PyQt5.QtWidgets import QMenu
        parent = self.main_window.menuBar()
        for name in [p for p in path.split("/") if p]:
            found = None
            for act in parent.actions():
                m = act.menu()
                if m is not None and m.title().replace("&", "") == name:
                    found = m
                    break
            if found is None:
                if parent is self.main_window.menuBar():
                    found = QMenu(name, parent)
                    help_menu = getattr(self.main_window, "help_menu", None)
                    if help_menu is not None:
                        parent.insertMenu(help_menu.menuAction(), found)
                    else:
                        parent.addMenu(found)
                else:
                    found = parent.addMenu(name)
            parent = found
        return parent

    def discover(self):
        self.plugins = []
        root = plugins_dir()
        if not os.path.isdir(root):
            return self.plugins
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name)
            meta_path = os.path.join(path, "plugin.json")
            if not os.path.isfile(meta_path):
                continue
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    info = PluginInfo(path, json.load(f))
            except Exception as e:
                info = PluginInfo(path, {"id": name})
                info.error = f"bad plugin.json: {e}"
            info.enabled = self.config.get_setting(f"plugin_{info.id}", "1") != "0"
            self.plugins.append(info)
        return self.plugins

    def load_all(self):
        for info in self.discover():
            if not info.enabled or info.error:
                continue
            if info.api > API_VERSION:
                info.error = f"needs plugin API {info.api}, this MWE has {API_VERSION}"
                continue
            try:
                spec = importlib.util.spec_from_file_location(
                    f"mwe_plugin_{info.id}", os.path.join(info.path, info.entry))
                module = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = module
                spec.loader.exec_module(module)
                module.register(PluginAPI(self, info))
                info.module = module
                info.loaded = True
            except Exception:
                info.error = traceback.format_exc(limit=3)
                print(f"[plugins] {info.id} failed:\n{info.error}")

    # --- menu ---------------------------------------------------------------
    def build_menu(self, menubar, before=None):
        menu = menubar.addMenu("Plugins") if before is None else None
        if before is not None:
            from PyQt5.QtWidgets import QMenu
            menu = QMenu("Plugins", menubar)
            menubar.insertMenu(before, menu)
        self.menu = menu
        if not self.plugins:
            empty = menu.addAction("No plugins installed")
            empty.setEnabled(False)
        for info in self.plugins:
            label = f"{info.name} {info.version}".strip()
            if info.error:
                label += "  (failed)"
            toggle = QAction(label, self.main_window)
            toggle.setCheckable(True)
            toggle.setChecked(info.enabled)
            tip = info.description + (f"\n\nError:\n{info.error}" if info.error else "")
            toggle.setToolTip(tip)
            toggle.setStatusTip(info.description)
            toggle.toggled.connect(lambda on, i=info: self._set_enabled(i, on))
            menu.addAction(toggle)
            for act in info.actions:
                act.setText("    " + act.text().strip())
                menu.addAction(act)
        menu.setToolTipsVisible(True)
        self.update_requirements()
        menu.addSeparator()
        open_act = menu.addAction("Open Plugins Folder")
        open_act.triggered.connect(self._open_folder)
        about = menu.addAction("Plugin Details...")
        about.triggered.connect(self._show_details)
        return menu

    # --- requirements -------------------------------------------------------
    REQUIREMENTS = {
        # name: (check(manager) -> bool, why it is missing)
        "game_path": (lambda m: _game_dir_known(m.config),
                      "Needs the game folder: set it in Options > Game Folder..."),
        "vin_save": (lambda m: _vin_save_open(m.main_window),
                     "Open a save first: needs carparts.txt with the Corris VIN"),
    }

    def missing_requirements(self, info):
        out = []
        for r in info.requires:
            check, why = self.REQUIREMENTS.get(r, (lambda m: True, ""))
            if not check(self):
                out.append(why)
        return out

    def update_requirements(self):
        """Enable/disable plugin menu items by their requirements (call after settings change)."""
        for info in self.plugins:
            missing = self.missing_requirements(info)
            for act in info.menu_actions:
                if not hasattr(act, "_mwe_tip"):
                    act._mwe_tip = act.toolTip()
                    act._mwe_status = act.statusTip()
                act.setEnabled(not missing)
                tip = "\n".join(missing) if missing else act._mwe_tip
                act.setToolTip(tip)
                act.setStatusTip("; ".join(missing) if missing else act._mwe_status)
            for menu in {a.parentWidget() for a in info.menu_actions if a.parentWidget()}:
                if hasattr(menu, "setToolTipsVisible"):
                    menu.setToolTipsVisible(True)

    def _set_enabled(self, info, on):
        info.enabled = on
        self.config.set_setting(f"plugin_{info.id}", "1" if on else "0")
        QMessageBox.information(self.main_window, "Plugins",
                                f"'{info.name}' will be {'enabled' if on else 'disabled'} "
                                f"after restarting the editor.")

    def _open_folder(self):
        os.makedirs(plugins_dir(), exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(plugins_dir()))

    def _show_details(self):
        lines = [f"Plugins folder: {plugins_dir()}", ""]
        for info in self.plugins:
            state = "loaded" if info.loaded else ("disabled" if not info.enabled else "not loaded")
            lines.append(f"{info.name} {info.version} [{info.id}] - {state}")
            if info.description:
                lines.append(f"    {info.description}")
            if info.error:
                lines.append(f"    Error: {info.error.strip().splitlines()[-1]}")
        if not self.plugins:
            lines.append("No plugins installed.")
        QMessageBox.information(self.main_window, "Plugin Details", "\n".join(lines))
