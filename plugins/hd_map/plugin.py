"""HD Map plugin: the full-resolution My Winter Car map (8 px/m) for the map views.

Folder layout:  plugin.json, plugin.py, manifest.json, tiles/<level>/<row>_<col>.webp
(level 0 = 8 px/m, every next level is half the size). The tiles are made by
mwc_map/build_mwe_maps.py from the in-game MapCapture screenshots.
"""
import os


def register(api):
    here = api.plugin_dir
    if not os.path.isfile(os.path.join(here, "manifest.json")):
        api.log("manifest.json not found: tiles are missing, keeping the built-in map")
        return
    provider = api.tiled_map_provider(here, "HD Map (8 px/m, Alpha)")
    api.register_map_provider(provider, priority=10)
