"""Build My Winter Editor (a folder: mweditor.exe + _internal) with a growing build number.

    python build.py            a release: next build number, PyInstaller (what build.bat runs),
                               then the downloads in release/: MWEditor-<version>.zip (the
                               editor alone) and MWE-Plugin-<name>-<version>.zip for each plugin
                               (plugins/<id>/..., unzipped into the editor's folder)
    python build.py --dry-run  only show the number and files it would write
    python build.py --test     a test build: the plugins next to the exe, no zips, and
                               TEST_BUILD = True in ui/build_info.py, which turns on the game
                               cache's cross-check of MWE's Unity reader against UnityPy (bundled
                               only in test builds); release builds never do
    python build.py --ci       a release built by GitHub Actions (.github/workflows/release.yml):
                               the build number already in build_number.txt, nothing counted up,
                               so the tagged commit ("Build N (release X)") gives the same number;
                               no zip for plugins marked "release": "local" in their plugin.json
                               (part of them is not in the repository, e.g. the HD Map tiles):
                               the workflow takes their zip from the latest published release
    python build.py --local-plugin-zips
                               only print the zip names of those plugins (for the workflow)
    --skip-plugin ID           no zip for that plugin (repeatable)

Every run takes the next number from build_number.txt (kept in git, so the count goes on
on any machine), writes it into ui/build_info.py (read by ui/version.py: About, window
title) and into the exe's Windows file properties (version 1.0.0.<build>).
A build that fails still uses up its number: numbers are never reused.

The build is a folder (PyInstaller onedir), not one exe: a one-file exe unpacks itself to a
temp folder on every start, which antivirus heuristics often flag.
"""

import datetime
import os
import json
import shutil
import zipfile
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
COUNTER = os.path.join(ROOT, "build_number.txt")
BUILD_INFO = os.path.join(ROOT, "ui", "build_info.py")
VERSION_FILE = os.path.join(ROOT, "build", "version_info.txt")
ICON = os.path.join(ROOT, "assets", "mweditor.ico")

sys.path.insert(0, ROOT)


def current_build_number():
    try:
        with open(COUNTER, encoding="utf-8") as f:
            return int(f.read().strip() or 0)
    except FileNotFoundError:
        return 0


def next_build_number():
    return current_build_number() + 1


def skipped_plugins(argv):
    """IDs after each --skip-plugin."""
    return {argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--skip-plugin"}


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
    if "--local-plugin-zips" in sys.argv:
        for pid, src in plugin_dirs():
            if plugin_meta(src).get("release") == "local":
                print(plugin_zip_name(pid, src))
        return 0
    dry = "--dry-run" in sys.argv
    test = "--test" in sys.argv
    ci = "--ci" in sys.argv
    skip = skipped_plugins(sys.argv)
    from ui.version import APP_NAME, APP_VERSION
    build = current_build_number() if ci else next_build_number()
    if ci and build <= 0:
        print("--ci needs the release's build number in build_number.txt")
        return 1
    date = datetime.date.today().isoformat()
    commit = git_commit()
    print(f"{APP_NAME} {APP_VERSION} build {build} ({date}{', ' + commit if commit else ''})"
          f"{' - TEST BUILD' if test else ''}{' - CI' if ci else ''}")
    info = ('"""Written by build.py for each build - do not edit, not kept in git."""\n\n'
            f"BUILD = {build}\nBUILD_DATE = {date!r}\nBUILD_COMMIT = {commit!r}\nTEST_BUILD = {test!r}\n")
    if dry:
        print("would write:", COUNTER, BUILD_INFO, VERSION_FILE, "| icon:", ICON if os.path.isfile(ICON) else "none")
        return 0

    if not ci:
        write_text(COUNTER, f"{build}\n")         # the number is taken now, even if the build fails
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
    if not test:
        # UnityPy is only for the test builds' cross-check (unity_reader/crosscheck.py imports it
        # when present); without this a release would carry it with numpy, PIL, matplotlib...
        cmd += ["--exclude-module", "UnityPy"]
    if os.path.isfile(ICON):
        cmd += ["--icon", ICON, "--add-data", f"{ICON};assets"]
    cmd.append("mweditor.py")
    print(" ".join(cmd))
    rc = subprocess.call(cmd, cwd=ROOT)
    if rc != 0:
        print(f"BUILD FAILED (build number {build} is used up)")
        return rc
    # GPL-3.0: the license text goes with every copy of the program
    shutil.copy2(os.path.join(ROOT, "LICENSE"), os.path.join(ROOT, "dist", "mweditor", "LICENSE.txt"))
    if test:
        # test builds: the plugins next to the exe, ready to try
        for pid, src in plugin_dirs():
            shutil.copytree(src, os.path.join(ROOT, "dist", "mweditor", "plugins", pid),
                            ignore=_skip_plugin_files, dirs_exist_ok=True)
        print(f"Build complete: dist\\mweditor\\mweditor.exe - {APP_VERSION} build {build} "
              f"TEST BUILD (plugins in dist\\mweditor\\plugins)")
        return 0
    # releases: the editor alone, each plugin a download of its own
    out = os.path.join(ROOT, "release")
    os.makedirs(out, exist_ok=True)
    made = [make_zip(os.path.join(ROOT, "dist", "mweditor"), "",
                     os.path.join(out, f"MWEditor-{APP_VERSION}.zip"))]
    for pid, src in plugin_dirs():
        if pid in skip:
            print(f"  (no zip for plugin {pid}: --skip-plugin)")
            continue
        if ci and plugin_meta(src).get("release") == "local":
            print(f"  (no zip for plugin {pid}: packed locally, the workflow takes "
                  f"{plugin_zip_name(pid, src)} from the latest release)")
            continue
        made.append(make_zip(src, f"plugins/{pid}/", os.path.join(out, plugin_zip_name(pid, src)),
                             extra={f"plugins/{pid}/LICENSE.txt": os.path.join(ROOT, "LICENSE")}))
    print(f"Build complete: {APP_VERSION} build {build}")
    for path, files in made:
        print(f"  release\\{os.path.basename(path)}  {files} files, "
              f"{os.path.getsize(path) / 2 ** 20:.1f} MB")
    return 0


def plugin_dirs():
    """(id, folder) of every plugin in plugins/ (a folder with a plugin.json)."""
    root = os.path.join(ROOT, "plugins")
    if not os.path.isdir(root):
        return []
    return [(d, os.path.join(root, d)) for d in sorted(os.listdir(root))
            if os.path.isfile(os.path.join(root, d, "plugin.json"))]


def plugin_meta(src):
    with open(os.path.join(src, "plugin.json"), encoding="utf-8") as f:
        return json.load(f)


def plugin_zip_name(pid, src):
    """MWE-Plugin-<name>-<version>.zip"""
    meta = plugin_meta(src)
    return f"MWE-Plugin-{_dashed(meta.get('name', pid))}-{_dashed(meta.get('version', '0'))}.zip"


def _skip_plugin_files(folder, names):
    # no __pycache__; no cache folder: data read from the user's own game files (e.g. the
    # Corris model) must not be shipped
    return [n for n in names if n in ("__pycache__", "cache")]


def _dashed(text):
    return "-".join(str(text).split())


def make_zip(src, prefix, path, extra=None):
    """Zip the folder src (its files under prefix) plus extra {name in zip: file}; -> (path, files)."""
    n = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for d, dirs, files in os.walk(src):
            dirs[:] = [x for x in dirs if x not in _skip_plugin_files(d, dirs)]
            for f in files:
                if f == "mwe.ini":           # the user's settings never ship
                    continue
                full = os.path.join(d, f)
                z.write(full, prefix + os.path.relpath(full, src).replace(os.sep, "/"))
                n += 1
        for name, full in (extra or {}).items():
            z.write(full, name)
            n += 1
    return path, n


if __name__ == "__main__":
    sys.exit(main())
