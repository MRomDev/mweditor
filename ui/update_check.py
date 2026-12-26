"""Look for a newer release on GitHub (Options > Check For Updates, Help > Check for Updates).

Asks the public GitHub API for the repository's releases in a background thread; nothing
about the user is sent (generic User-Agent, no ids). Pre-releases are offered only while
the running version is itself a pre-release. Fails silently when offline (automatic check).
"""

import json
import re
import threading
import urllib.request

from PyQt5.QtCore import QObject, pyqtSignal

from ui.version import APP_VERSION, GITHUB_REPO

API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases?per_page=20"
_STAGES = {"alpha": 0, "a": 0, "beta": 1, "b": 1, "rc": 2, "pre": 2}


def parse_version(text):
    """'v1.2-beta3' -> ((1, 2, 0), 1, 3); final releases get stage 9."""
    s = str(text).strip().lower().lstrip("v")
    m = re.match(r"(\d+(?:\.\d+)*)\s*[-_. ]?\s*([a-z]+)?\s*\.?(\d+)?", s)
    if not m:
        return None
    nums = tuple(int(x) for x in m.group(1).split("."))
    nums = (nums + (0, 0, 0))[:3]
    stage = _STAGES.get(m.group(2) or "", 9) if m.group(2) else 9
    return nums, stage, int(m.group(3) or 0)


def is_prerelease(version):
    p = parse_version(version)
    return p is not None and p[1] < 9


def newest_release(releases, current=APP_VERSION):
    """The best release newer than `current`, or None."""
    cur = parse_version(current)
    allow_pre = is_prerelease(current)
    best, best_v = None, cur
    for r in releases:
        if r.get("draft"):
            continue
        v = parse_version(r.get("tag_name", ""))
        if v is None or (r.get("prerelease") or v[1] < 9) and not allow_pre:
            continue
        if best_v is None or v > best_v:
            best, best_v = r, v
    return best


class UpdateChecker(QObject):
    """check() runs in a thread; finished(release_or_None, error_or_None) arrives in the GUI thread."""

    finished = pyqtSignal(object, object)

    def check(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            req = urllib.request.Request(API_URL, headers={
                "User-Agent": "MyWinterEditor-update-check",
                "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                releases = json.loads(resp.read().decode("utf-8"))
            self.finished.emit(newest_release(releases), None)
        except Exception as e:      # offline, rate limit, proxy...
            self.finished.emit(None, str(e))
