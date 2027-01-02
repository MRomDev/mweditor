"""3D settings of the editor (Options > 3D): 3D views on or off, frame rate limit.

With 3D off no OpenGL context is made (Part Preview is not offered, plugins can check
enabled()) and the game cache does not build the Corris model in the background.
"""
ENABLED = "3d_enabled"
MAX_FPS = "3d_max_fps"
FPS_CHOICES = (30, 60)
DEFAULT_FPS = 60


def enabled(cfg):
    return cfg.get_setting(ENABLED, "1") != "0"


def max_fps(cfg):
    try:
        v = int(cfg.get_setting(MAX_FPS, str(DEFAULT_FPS)))
    except (TypeError, ValueError):
        v = DEFAULT_FPS
    return v if v in FPS_CHOICES else DEFAULT_FPS


def apply_fps(cfg):
    """Every mwe3d view redraws at most this often (only imported when 3D is used)."""
    import sys
    view = sys.modules.get("mwe3d.view")
    if view is not None:
        view.View.max_fps = max_fps(cfg)


def build_menu(main_window, menu):
    """Options > 3D submenu; main_window.set_3d_enabled(on) does the rest."""
    from PyQt5.QtWidgets import QAction, QActionGroup
    cfg = main_window.data_group.config_manager
    sub = menu.addMenu("3D")
    on = QAction("Enable 3D Views", main_window, checkable=True)
    on.setChecked(enabled(cfg))
    on.setStatusTip("Part Preview and the 3D views of plugins; off: no OpenGL is used at all")
    on.toggled.connect(main_window.set_3d_enabled)
    sub.addAction(on)
    fps = sub.addMenu("Frame Rate Limit")
    group = QActionGroup(main_window)
    for n in FPS_CHOICES:
        a = QAction(f"{n} FPS", main_window, checkable=True)
        a.setChecked(n == max_fps(cfg))
        a.setStatusTip("The 3D views redraw at most this often (less work for the graphics card)")
        a.triggered.connect(lambda _c, n=n: (cfg.set_setting(MAX_FPS, str(n)), apply_fps(cfg)))
        group.addAction(a)
        fps.addAction(a)
    return on
