"""Build My Winter Editor (a folder: mweditor.exe + _internal) with a growing build number.

    python build.py            next build number, then PyInstaller (what build.bat runs)
    python build.py --dry-run  only show the number and files it would write

Every run takes the next number from build_number.txt (kept in git, so the count goes on
on any machine), writes it into ui/build_info.py (read by ui/version.py: About, window
title) and into the exe's Windows file properties (version 1.0.0.<build>).
A build that fails still uses up its number: numbers are never reused.

The build is a folder (PyInstaller onedir), not one exe: a one-file exe unpacks itself to a
temp folder on every start, which antivirus heuristics often flag.
"""

import datetime
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
COUNTER = os.path.join(ROOT, "build_number.txt")
BUILD_INFO = os.path.join(ROOT, "ui", "build_info.py")
VERSION_FILE = os.path.join(ROOT, "build", "version_info.txt")
ICON = os.path.join(ROOT, "assets", "mweditor.ico")

sys.path.insert(0, ROOT)


def next_build_number():
    try:
        with open(COUNTER, encoding="utf-8") as f:
            n = int(f.read().strip() or 0)
    except FileNotFoundError:
        n = 0
    return n + 1


def git_commit():
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                             capture_output=True, text=True, timeout=10)
        commit = out.stdout.strip()
        # "+" = the build has code changes that are not committed (the build counter and the
        # user's own mwe.ini settings do not count)
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", ".",
                                ":!build_number.txt", ":!mwe.ini"], cwd=ROOT,
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return commit + ("+" if commit and dirty else "")
    except Exception:
        return ""


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


def version_tuple(version, build):
    import re
    nums = [int(x) for x in re.findall(r"\d+", version.split("-")[0])][:3]
    return tuple((nums + [0, 0, 0])[:3]) + (build,)


def windows_version_info(app_name, version, build):
    v = version_tuple(version, build)
    vs = ".".join(map(str, v))
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('ProductName', '{app_name}'),
      StringStruct('FileDescription', '{app_name} - save editor for My Winter Car'),
      StringStruct('ProductVersion', '{version} (build {build})'),
      StringStruct('FileVersion', '{vs}'),
      StringStruct('OriginalFilename', 'mweditor.exe'),
      StringStruct('InternalName', 'mweditor')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def main():
    dry = "--dry-run" in sys.argv
    from ui.version import APP_NAME, APP_VERSION
    build = next_build_number()
    date = datetime.date.today().isoformat()
    commit = git_commit()
    print(f"{APP_NAME} {APP_VERSION} build {build} ({date}{', ' + commit if commit else ''})")
    info = ('"""Written by build.py for each build - do not edit, not kept in git."""\n\n'
            f"BUILD = {build}\nBUILD_DATE = {date!r}\nBUILD_COMMIT = {commit!r}\n")
    if dry:
        print("would write:", COUNTER, BUILD_INFO, VERSION_FILE, "| icon:", ICON if os.path.isfile(ICON) else "none")
        return 0

    write_text(COUNTER, f"{build}\n")             # the number is taken now, even if the build fails
    write_text(BUILD_INFO, info)
    for d in ("build", "dist"):
        shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)
    write_text(VERSION_FILE, windows_version_info(APP_NAME, APP_VERSION, build))

    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--noconsole",
           "--add-data", "map_mwc.webp;.", "--add-data", "map_mwc.json;.",
           "--version-file", VERSION_FILE, "--name", "mweditor"]
    # standard-library modules the editor itself does not import but plugins need; a plugin
    # cannot bring them in its own stdlib.zip because the package (ctypes) is already frozen.
    # Without ctypes.util the Corris VIN Viewer (moderngl) cannot open its 3D view.
    for mod in ("ctypes.util", "ctypes.wintypes"):
        cmd += ["--hidden-import", mod]
    if os.path.isfile(ICON):
        cmd += ["--icon", ICON, "--add-data", f"{ICON};assets"]
    cmd.append("mweditor.py")
    print(" ".join(cmd))
    rc = subprocess.call(cmd, cwd=ROOT)
    if rc != 0:
        print(f"BUILD FAILED (build number {build} is used up)")
        return rc
    if os.path.isdir(os.path.join(ROOT, "plugins")):
        plugins = os.path.join(ROOT, "plugins")

        def skip(folder, names):
            # no __pycache__; no plugins/<id>/cache: data extracted from the user's own game
            # files (e.g. the Corris model) must not be shipped
            top = os.path.dirname(os.path.abspath(folder)) == plugins
            return [n for n in names if n == "__pycache__" or (top and n == "cache")]
        shutil.copytree(plugins, os.path.join(ROOT, "dist", "mweditor", "plugins"), ignore=skip,
                        dirs_exist_ok=True)
    # GPL-3.0: the license text goes with every copy of the program
    shutil.copy2(os.path.join(ROOT, "LICENSE"), os.path.join(ROOT, "dist", "mweditor", "LICENSE.txt"))
    print(f"Build complete: dist\\mweditor\\mweditor.exe - {APP_VERSION} build {build} "
          f"(plugin code in dist\\mweditor\\plugins)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
