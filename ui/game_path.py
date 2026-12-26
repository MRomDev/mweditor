"""Where My Winter Car is installed (Options > Game Folder...).

The folder is the one with mywintercar.exe and mywintercar_Data. It is stored in mwe.ini
(setting game_path) once the user picks it; until then it is looked up in the Steam libraries.
Plugins that need the game files declare "requires": ["game_path"] in plugin.json; their menu
items stay disabled while no folder is known.
"""

import os
import re
import subprocess

STEAM_APP_ID = "4164420"          # My Winter Car (read from the Steam manifest when found)
EXE_NAME = "mywintercar.exe"
DATA_NAME = "mywintercar_Data"
SETTING = "game_path"


def is_game_dir(path):
    return bool(path) and os.path.isfile(os.path.join(path, EXE_NAME)) \
        and os.path.isdir(os.path.join(path, DATA_NAME))


def normalize(path):
    """Accept the game folder, its mywintercar_Data folder or the exe itself."""
    if not path:
        return None
    path = os.path.normpath(path)
    if os.path.isfile(path):
        path = os.path.dirname(path)
    if os.path.basename(path).lower() == DATA_NAME.lower():
        path = os.path.dirname(path)
    return path if is_game_dir(path) else None


def steam_libraries():
    roots = []
    try:
        import winreg
        for hive, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(hive, key) as k:
                    for val in ("SteamPath", "InstallPath"):
                        try:
                            roots.append(os.path.normpath(winreg.QueryValueEx(k, val)[0]))
                        except OSError:
                            pass
            except OSError:
                pass
    except ImportError:
        pass
    libs = []
    for r in roots:
        libs.append(r)
        vdf = os.path.join(r, "steamapps", "libraryfolders.vdf")
        try:
            with open(vdf, encoding="utf-8", errors="replace") as f:
                for m in re.finditer(r'"path"\s+"([^"]+)"', f.read()):
                    libs.append(os.path.normpath(m.group(1).replace("\\\\", "\\")))
        except OSError:
            pass
    seen, out = set(), []
    for lib in libs:
        if lib.lower() not in seen:
            seen.add(lib.lower())
            out.append(lib)
    return out


def detect():
    """Steam install of the game, or None."""
    for lib in steam_libraries():
        cand = os.path.join(lib, "steamapps", "common", "My Winter Car")
        if is_game_dir(cand):
            return cand
    return None


def steam_app_id():
    for lib in steam_libraries():
        try:
            names = os.listdir(os.path.join(lib, "steamapps"))
        except OSError:
            continue
        for n in names:
            if n.startswith("appmanifest_") and n.endswith(".acf"):
                try:
                    with open(os.path.join(lib, "steamapps", n), encoding="utf-8", errors="replace") as f:
                        text = f.read()
                except OSError:
                    continue
                if re.search(r'"name"\s+"My Winter Car"', text):
                    m = re.search(r'"appid"\s+"(\d+)"', text)
                    if m:
                        return m.group(1)
    return STEAM_APP_ID


def saved(config):
    """The folder the user picked (None if not set or no longer a game folder)."""
    return normalize(config.get_setting(SETTING, "")) if config else None


def game_dir(config=None):
    """Game folder: the user's choice, else the Steam install, else None."""
    return saved(config) or detect()


def data_dir(config=None):
    d = game_dir(config)
    return os.path.join(d, DATA_NAME) if d else None


def launch(config=None):
    """Start mywintercar.exe from the game folder. Returns the folder; raises if unknown."""
    d = game_dir(config)
    if not d:
        raise FileNotFoundError("The game folder is not set (Options > Game Folder...).")
    subprocess.Popen([os.path.join(d, EXE_NAME)], cwd=d)
    return d


def launch_steam():
    """Start the game through Steam (Steam overlay, cloud sync)."""
    os.startfile(f"steam://rungameid/{steam_app_id()}")
