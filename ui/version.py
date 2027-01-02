"""Version of My Winter Editor (one place: About, window title, update check, build).

APP_VERSION is set by hand for a release; the build number grows by itself with every
build (build.py writes ui/build_info.py). Run from source there is no build number.
"""

APP_NAME = "My Winter Editor"
APP_VERSION = "1.1.1"              # same form as the GitHub release tag without the "v"
GITHUB_REPO = "MRomDev/mweditor"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases"
ISSUES_URL = f"https://github.com/{GITHUB_REPO}/issues"
NEXUS_URL = "https://www.nexusmods.com/mywintercar/mods/3920"

try:
    from ui.build_info import BUILD, BUILD_DATE, BUILD_COMMIT
except ImportError:                # running from source, not built
    BUILD, BUILD_DATE, BUILD_COMMIT = 0, "", ""
try:                               # build.py --test (older build_info files have no flag)
    from ui.build_info import TEST_BUILD
except ImportError:
    TEST_BUILD = False

# "1.0 (build 12)" or "1.0 (source)"
FULL_VERSION = f"{APP_VERSION} (build {BUILD})" if BUILD else f"{APP_VERSION} (source)"
