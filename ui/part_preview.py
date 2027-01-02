"""Part Preview: the selected car part in 3D in a side panel (Tools > Part Preview).

Only the look of the part: its model from the user's own game files (the game cache, product
"corris") with its paint colour from the save. No bolts and no state - that is for the 3D views.
Drawn by mwe3d (OpenGL 3.3); without it the panel says so instead.
"""
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QDockWidget, QLabel, QStackedLayout, QVBoxLayout, QWidget

SETTING = "part_preview_panel"


def gl_available():
    """True if an OpenGL 3.3 core context can be made here (old laptops and some VMs cannot)."""
    try:
        from PyQt5.QtGui import QOffscreenSurface, QOpenGLContext
        from mwe3d.view import surface_format
        ctx = QOpenGLContext()
        ctx.setFormat(surface_format())
        if not ctx.create():
            return False
        v = ctx.format().version()
        surf = QOffscreenSurface()
        surf.setFormat(ctx.format())
        surf.create()
        ok = v >= (3, 3) and ctx.makeCurrent(surf)
        if ok:
            ctx.doneCurrent()
        return ok
    except Exception:
        return False


class PartPreviewDock(QDockWidget):
    def __init__(self, main_window):
        super().__init__("Part Preview", main_window)
        self.setObjectName("PartPreviewCoreDock")
        self.mw = main_window
        self.on_closed = None
        self._model, self._model_built = None, None
        self._shown = None                       # (prefab, colour) on screen
        self._gl = None
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        self.stack_host = QWidget()
        self.stack_host.setMinimumSize(200, 200)
        self.stack = QStackedLayout(self.stack_host)
        self.message = QLabel()
        self.message.setAlignment(Qt.AlignCenter)
        self.message.setWordWrap(True)
        self.stack.addWidget(self.message)
        self.view = None
        self.caption = QLabel()
        self.caption.setAlignment(Qt.AlignCenter)
        self.caption.setWordWrap(True)
        self.hint = QLabel("Drag to turn, wheel to zoom, double-click to centre")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setStyleSheet("color: gray; font-size: 8pt;")
        lay.addWidget(self.stack_host)
        lay.addWidget(self.caption)
        lay.addWidget(self.hint)
        lay.addStretch(1)
        self.setWidget(w)
        self._style()

    def closeEvent(self, e):                     # its own X button: keep the menu tick in step
        super().closeEvent(e)
        if self.on_closed:
            self.on_closed()

    # ------------------------------------------------------------------ state
    def _say(self, text, caption=""):
        self.message.setText(text)
        self.stack.setCurrentWidget(self.message)
        self.caption.setText(caption)
        self.hint.hide()
        self._shown = None

    def _ensure_view(self):
        if self.view is not None:
            return True
        if self._gl is None:
            self._gl = gl_available()
        if not self._gl:
            return False
        from mwe3d import View
        from ui import three_d
        three_d.apply_fps(self.mw.data_group.config_manager)
        self.view = View()
        self.view.free_orbit = True          # a part on its own: turn it every way
        self.view.scene.theme = self._theme()
        self.stack.addWidget(self.view)
        return True

    def _theme(self):
        from PyQt5.QtWidgets import QApplication
        name = QApplication.instance().property("theme_name") or "Dark"
        return "light" if str(name).lower() == "light" else "dark"

    def _style(self):
        """Title bar in the theme's colours (Qt's default one is light on the dark theme)."""
        bg, fg = ("#e3e5e9", "#1e1e1e") if self._theme() == "light" else ("#2a2c31", "#e6e6e6")
        self.setStyleSheet(f"QDockWidget::title {{ background: {bg}; color: {fg}; padding: 4px 6px; }}"
                           f"QDockWidget {{ color: {fg}; }}")

    def theme_changed(self):
        self._style()
        if self.view is not None:
            self.view.scene.theme = self._theme()
            self.view.update()

    def _corris(self):
        """The Corris model of the game cache, or None if it is not built (then it is built)."""
        m = self.mw.game_cache.manager()
        folder = m.get("corris")
        if folder is None:
            return None
        built = m.manifest().get("corris", {}).get("built")
        if self._model is None or self._model_built != built:
            from mwe3d.corris import CorrisModel
            self._model, self._model_built = CorrisModel(folder), built
            self._shown = None
        return self._model

    # ------------------------------------------------------------------ show
    def show_selected(self):
        if not self.isVisible():
            return
        try:
            self._show_selected()
        except Exception as e:                   # never in the way of the editor
            import traceback
            traceback.print_exc()
            self._say(f"Could not show this part:\n{type(e).__name__}: {e}")

    def _show_selected(self):
        mw = self.mw
        item = mw.object_list.currentItem()
        if item is None:
            self._say("Select a car part in the list.")
            return
        m = mw.game_cache.manager()
        if not m.data_dir:
            self._say("The game folder is not known.\nOptions > Game Folder...")
            return
        model = self._corris()
        if model is None:
            self._say("Reading the game files...")
            mw.game_cache.ensure(["corris"], callback=lambda _f, err: (
                self._say(f"Could not read the game files:\n{err}") if err else self.show_selected()))
            return
        text = item.text()
        key = (mw.dataNavigator.get(text) or {}).get("key") or text
        prefab = model.prefab_of(key)
        if prefab is None:
            self._say("No 3D model for this entry.", text)
            return
        look = self._look(key)
        if not self._ensure_view():
            self._say("The 3D preview needs OpenGL 3.3, which this PC's graphics driver does not offer.",
                      model.part_name(prefab))
            return
        self.caption.setText(f"{model.part_name(prefab)}\n({prefab})")
        self.hint.show()
        self.stack.setCurrentWidget(self.view)
        if self._shown == (prefab, look):
            return
        objs = model.part_objs(prefab, look[0], look[1], look[2])
        if not objs:
            self._say("This part has nothing to draw.", text)
            return
        v = self.view
        v.scene.objs = objs
        v.camera.yaw, v.camera.pitch = 35.0, 20.0
        self._shown = (prefab, look)
        self._frame()

    def _frame(self):
        """The whole part in view, also in a narrow panel (fit to the smaller view angle)."""
        import math
        v = self.view
        lo, hi = v.scene.bounds()
        cam = v.camera
        cam.target = tuple((lo[i] + hi[i]) / 2 for i in range(3))
        radius = max(0.02, 0.5 * math.dist(lo, hi))
        aspect = max(0.2, v.width() / max(1, v.height()))
        half_v = math.radians(cam.fov) / 2
        half = min(half_v, math.atan(math.tan(half_v) * aspect))
        cam.dist = radius / math.sin(half) * 1.05
        v.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        # a square view as wide as the panel (a tall narrow one leaves the part a dot)
        side = max(200, min(self.width() - 14, self.height() - 110))
        self.stack_host.setFixedHeight(side)
        if self._shown and self.view is not None:
            QTimer.singleShot(0, self._frame)

    def _look(self, key):
        """(colour, paint type, (tyre type, tyre size) or None) of the part from the save:
        body parts ...RGB + ...PT, rims ...PC + ...PT + ...TT / ...TS (FSMs Paint, Data, Use)."""
        data = getattr(self.mw, "current_view_data", {}) or {}
        item = self.mw.object_list.currentItem()
        entries = (self.mw.dataNavigator.get(item.text()) or {}).get("entries") if item else None
        base = str(key)
        for suffix in ("RGB", "PC", "PT", "TT", "TS", "AID", "WEA", "BLT", "TGH", "POS"):
            if base.upper().endswith(suffix) and len(base) > len(suffix):
                base = base[:-len(suffix)]
                break

        def value(suffix, typ):
            for k in (entries or []) + [base + suffix]:
                if str(k).upper() == (base + suffix).upper() and k in data and data[k].get("type") == typ:
                    return data[k]["value"]
            return None
        rgb = None
        c = value("RGB", "COLOR") or value("PC", "COLOR")
        if c is not None:
            try:
                rgb = tuple(max(0.0, min(1.0, float(getattr(c, ch)))) for ch in "rgb")
            except (TypeError, ValueError, AttributeError):
                rgb = None
        pt, tt, ts = value("PT", "INT"), value("TT", "INT"), value("TS", "INT")
        tire = (int(tt), int(ts or 0)) if tt is not None else None
        return rgb, (int(pt) if pt is not None else None), tire


class PartPreview:
    """The panel and its menu tick in the main window."""

    def __init__(self, main_window, action):
        self.mw, self.action, self.dock = main_window, action, None
        from ui import three_d
        action.toggled.connect(self.set_visible)
        main_window.object_list.currentItemChanged.connect(lambda *_: self.refresh())
        cfg = main_window.data_group.config_manager
        action.setEnabled(three_d.enabled(cfg))
        if three_d.enabled(cfg) and cfg.get_setting(SETTING, "1") == "1":
            action.setChecked(True)

    def set_3d(self, on):
        """Options > 3D > Enable 3D Views. Off: the panel and its OpenGL view go away (the
        panel's own setting is kept, it comes back when 3D is on again)."""
        cfg = self.mw.data_group.config_manager
        self.action.setEnabled(on)
        if on:
            if cfg.get_setting(SETTING, "1") == "1" and not self.action.isChecked():
                self.action.setChecked(True)
            return
        wanted = cfg.get_setting(SETTING, "1")
        if self.dock is not None:
            self.dock.on_closed = None
            self.mw.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None
        self.action.blockSignals(True)
        self.action.setChecked(False)
        self.action.blockSignals(False)
        cfg.set_setting(SETTING, wanted)

    def set_visible(self, on):
        cfg = self.mw.data_group.config_manager
        if cfg.get_setting(SETTING, "1") != ("1" if on else "0"):
            cfg.set_setting(SETTING, "1" if on else "0")
        if on:
            if self.dock is None:
                self.dock = PartPreviewDock(self.mw)
                self.dock.on_closed = lambda: self.action.setChecked(False)
                self.mw.addDockWidget(Qt.RightDockWidgetArea, self.dock)
                # width the user left it at (main window state), else a sensible default
                # (restoreDockWidget says True even with no saved state: look at the state)
                if not (cfg.get_setting("window_state", "") and self.mw.restoreDockWidget(self.dock)):
                    # after the window is shown: before that Qt squeezes the dock
                    QTimer.singleShot(0, lambda: self.dock is not None and
                                      self.mw.resizeDocks([self.dock], [260], Qt.Horizontal))
            self.dock.show()
            QTimer.singleShot(0, self.refresh)
        elif self.dock is not None:
            self.dock.hide()

    def refresh(self):
        if self.dock is not None:
            self.dock.show_selected()

    def theme_changed(self):
        if self.dock is not None:
            self.dock.theme_changed()
