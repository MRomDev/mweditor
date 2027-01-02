"""One cache for everything MWE and its plugins take from the game files.

    %LOCALAPPDATA%\\MyWinterEditor\\cache\\
        manifest.json        per product: version, reader version, fingerprint of the game files,
                             when it was built, how long it took, cross-check result
        <product>\\...       the product's files
        crosscheck.log       test builds: every difference between MWE's reader and UnityPy

A product is fresh while its version, the reader version and the game files (size + mtime) are the
ones it was built from. Plugins ask for a product instead of extracting on their own:

    from game_cache.manager import cache
    folder = cache().ensure("corris", progress=cb)     # builds once, then returns at once

Products are registered in PRODUCTS: name -> (version, build function(game, out_dir, log, progress)).
"""
import json
import os
import shutil
import sys
import threading
import time

from . import game as game_mod

READER_VERSION = 1            # bump when unity_reader changes what it returns


def default_root():
    base = os.environ.get("MWE_CACHE_DIR")
    if base:
        return base
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "MyWinterEditor", "cache")


def app_dir():
    """Folder of mweditor.exe (built) or of the source tree."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def crosscheck_wanted():
    """Cross-check against UnityPy in test builds (build.py --test) and when run from source,
    never in release builds; MWE_NO_CROSSCHECK=1 turns it off. UnityPy is used where it is
    importable, else taken from the Corris VIN Viewer's lib folder."""
    if os.environ.get("MWE_NO_CROSSCHECK"):
        return False
    if getattr(sys, "frozen", False):
        try:
            from ui.version import TEST_BUILD
        except ImportError:
            TEST_BUILD = False
        if not TEST_BUILD:
            return False
    from unity_reader import crosscheck
    if not crosscheck.available():
        crosscheck.add_unitypy_path([os.path.join(app_dir(), "plugins", "corris_vin", "lib")])
    return crosscheck.available()


def _products():
    from . import corris, parts_data
    return {
        "corris": (corris.VERSION, corris.build),
        "parts": (parts_data.VERSION, parts_data.build),
    }


class CacheError(Exception):
    pass


class CacheManager:
    def __init__(self, root=None, data_dir=None, log=print):
        self.root = root or default_root()
        self.data_dir = data_dir
        self._log = log
        self._lock = threading.RLock()
        self.products = _products()

    def log(self, message):
        """To the caller's log and to <cache>/game_cache.log (the built exe has no console)."""
        try:
            os.makedirs(self.root, exist_ok=True)
            path = os.path.join(self.root, "game_cache.log")
            if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
                os.replace(path, path + ".old")
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
        except OSError:
            pass
        if self._log:
            self._log(message)

    # ------------------------------------------------------------------ state
    def _manifest_path(self):
        return os.path.join(self.root, "manifest.json")

    def manifest(self):
        try:
            with open(self._manifest_path(), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _save_manifest(self, m):
        os.makedirs(self.root, exist_ok=True)
        tmp = self._manifest_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=1)
        os.replace(tmp, self._manifest_path())

    def fingerprint(self):
        if not self.data_dir:
            raise CacheError("the game folder is not known (Options > Game Folder...)")
        out = {}
        for p in game_mod.source_files(self.data_dir):
            st = os.stat(p)
            out[os.path.basename(p)] = [st.st_size, int(st.st_mtime)]
        if "level2" not in out:
            raise CacheError(f"no game data in {self.data_dir}")
        return out

    def path(self, name):
        return os.path.join(self.root, name)

    def status(self, name):
        """"fresh", "stale" (built from other game files or an older version) or "missing"."""
        entry = self.manifest().get(name)
        if not entry or not os.path.isdir(self.path(name)):
            return "missing"
        version = self.products[name][0]
        try:
            same_game = entry.get("fingerprint") == self.fingerprint()
        except CacheError:
            same_game = True                    # no game folder: use what is there
        if entry.get("version") != version or entry.get("reader") != READER_VERSION or not same_game:
            return "stale"
        return "fresh"

    def get(self, name):
        """The product's folder if it is fresh, else None (does not build)."""
        return self.path(name) if self.status(name) == "fresh" else None

    # ------------------------------------------------------------------ build
    def ensure(self, names, progress=None, force=False):
        """Build what is missing or stale; returns the folder (or {name: folder} for a list)."""
        single = isinstance(names, str)
        names = [names] if single else list(names)
        with self._lock:
            todo = [n for n in names if force or self.status(n) != "fresh"]
            if todo:
                self.build(todo, progress)
        out = {n: self.path(n) for n in names}
        return out[names[0]] if single else out

    def build(self, names, progress=None):
        from unity_reader.crosscheck import CrossCheck
        unknown = [n for n in names if n not in self.products]
        if unknown:
            raise CacheError(f"unknown cache product(s): {unknown}")
        fp = self.fingerprint()
        os.makedirs(self.root, exist_ok=True)
        cc_log = open(os.path.join(self.root, "crosscheck.log"), "a", encoding="utf-8")
        cc = CrossCheck(log=lambda s: (cc_log.write(s + "\n"), cc_log.flush(), self.log(s))) \
            if crosscheck_wanted() else None
        if cc is not None:
            cc_log.write(f"==== {time.strftime('%Y-%m-%d %H:%M:%S')} build {names} (reader {READER_VERSION})\n")
            self.log("Game cache: cross-check on (test build or run from source): every object is compared with UnityPy")
        g = game_mod.Game(self.data_dir, self.log, crosscheck=cc)
        try:
            for i, name in enumerate(names):
                version, fn = self.products[name]
                self.log(f"Game cache: building {name} ...")

                def step(f, text="", i=i, name=name):
                    if progress:
                        progress((i + max(0.0, min(1.0, f))) / len(names), f"{name}: {text}")
                tmp = self.path(name) + ".building"
                shutil.rmtree(tmp, ignore_errors=True)
                os.makedirs(tmp)
                t0 = time.time()
                before = (cc.checked, cc.mismatched, cc.failed) if cc else None
                try:
                    summary = fn(g, tmp, self.log, step)
                except Exception as e:
                    shutil.rmtree(tmp, ignore_errors=True)
                    self.log(f"Game cache: building {name} failed: {type(e).__name__}: {e}")
                    raise
                old = self.path(name)
                if os.path.isdir(old):
                    shutil.rmtree(old)
                os.replace(tmp, old)
                m = self.manifest()
                m[name] = {"version": version, "reader": READER_VERSION, "fingerprint": fp,
                           "built": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.time() - t0, 1),
                           "summary": summary}
                if cc is not None:
                    m[name]["crosscheck"] = {"checked": cc.checked - before[0],
                                             "differences": cc.mismatched - before[1],
                                             "unitypy_failures": cc.failed - before[2]}
                self._save_manifest(m)
            if cc is not None:
                cc.summary()                     # goes to crosscheck.log and the cache log
        finally:
            g.close()
            cc_log.close()

    def clear(self, name=None):
        with self._lock:
            m = self.manifest()
            for n in ([name] if name else list(self.products)):
                shutil.rmtree(self.path(n), ignore_errors=True)
                m.pop(n, None)
            self._save_manifest(m)


_instance = None


def cache(data_dir=None, log=None):
    """The process-wide CacheManager (MWE sets the game folder and log once at start)."""
    global _instance
    if _instance is None:
        _instance = CacheManager(data_dir=data_dir, log=log or print)
    else:
        if data_dir:
            _instance.data_dir = data_dir
        if log:
            _instance._log = log
    return _instance
