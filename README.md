# My Winter Editor (MWE)

**⚠️ WORK IN PROGRESS / EARLY ACCESS ⚠️**

> **Note:** This project is in a very early stage of development. Many features are partially implemented or currently disabled. Use with caution and always backup your save files!

Download: [GitHub releases](https://github.com/MRomDev/mweditor/releases/latest) or [Nexus Mods](https://www.nexusmods.com/mywintercar/mods/3920).
What changed in each version: [CHANGELOG.md](CHANGELOG.md)

## Overview
My Winter Editor (MWE) is a modern, Python-based save game editor for *My Winter Car*, rewritten using PyQt5 to provide a responsive and feature-rich user interface.

## Current Features
- **File Management**: Smart detection of save files (`default.es2`, `items.txt`, etc.).
- **Interactive Map**: View item locations and teleport objects (WIP).
- **Rivet Report**: View status of bolts, fluids, and parts wear.
- **Tuning**: Edit engine tuning values.
- **Parts Ordering**: Basic interface for ordering parts (Backend WIP).

## Installation
1. Install Python 3.10+.
2. Install dependencies:
   ```bash
   pip install PyQt5
   ```
3. Run the editor:
   ```bash
   python mweditor.py
   ```

## Building the exe
The released `MWEditor-*.zip` is built from this repository with PyInstaller (a folder:
`mweditor.exe` + `_internal`, no console, no UPX), Windows 10/11 64-bit:
1. Install Python 3.10+ (the 1.0 releases were built with Python 3.14).
2. In the repository folder:
   ```bat
   python -m venv .venv
   .venv\Scripts\pip install PyQt5==5.15.11 pyinstaller
   build.bat
   ```
   `build.bat` runs `build.py`: it writes the version and build number, then calls
   PyInstaller with the icon and the map files. The result is the folder `dist\mweditor`
   (`mweditor.exe` and `_internal`) and the downloads in `release`: `MWEditor-<version>.zip`
   (the editor alone) and one `MWE-Plugin-<name>-<version>.zip` per plugin in `plugins`.
   `python build.py --test` makes a test build instead, with the plugins next to the exe.
3. Each build gets the next build number from `build_number.txt`; the window title and
   About show it.

Releases are also built by GitHub Actions (`.github/workflows/release.yml`): pushing a tag
`v<version>` builds the tagged commit on Windows with the versions in
`requirements-build.txt` (`python build.py --ci`, which keeps the build number of that commit)
and attaches the zips to a draft release. A plugin marked `"release": "local"` in its
`plugin.json` (HD Map: its map tiles are not in the repository) is packed locally and uploaded
by hand once; later releases take its zip from the latest release. The Corris Live game mod
(`MWELiveView.dll`) is built locally, because it needs the game's own DLLs; it is committed
with its source in `plugins/corris_live`.

## Privacy
The editor sends nothing about you or your saves anywhere. The only connections it makes:
- *Options > Check For Updates* (on by default): shortly after start it asks the public
  GitHub API for the list of releases of this repository, with no ids or personal data.
  Turn the option off and the editor makes no connection at all.
- The Corris Live plugin talks only to its game mod on the same PC (127.0.0.1).
- Links in the *?* menu open in your browser only when you click them.

## Contributing
Features are currently being ported and rewritten. Feel free to submit issues or pull requests, but please note the project structure is still evolving.

## License
From version 1.1 this project is licensed under the **GNU General Public License v3.0** (GPL-3.0), see [LICENSE](LICENSE).
You may use, share and change it; if you distribute a changed version, it must stay under GPL-3.0 with its source code available.
Releases up to 1.0.1 were published under CC BY-NC 4.0. The editor uses PyQt5, which is itself licensed under GPL-3.0.
