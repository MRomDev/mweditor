"""Corris Live: the Car Diagnostics window on the RUNNING game.

The game mod MweLive (C#) serves the car on 127.0.0.1:47811 (this PC only), one JSON object
per line: "full" every second (every saved value at its current state, carparts.txt keys,
plus the simulation) and "live" 5 times a second (the Corris simulation FSMs only). This
plugin keeps the newest of each and offers them in Tools > Car Diagnostics as "Running game
(Corris Live)", with the checks only a running game can answer (mixture now, carburettor
reserve, engine temperature). The editor itself knows nothing about the game.

Tools > Corris Live > Start Helper says the next step while you start the car (it sees the
starter turn) and Fixing Guide ticks off, live, what keeps the car from starting (helper.py).
Both work only while the game is connected.

The mod itself ships in mod/MWELiveView.dll (an MSCLoader mod, built from the open source in
the MWE repository). "Install Live View Mod..." only copies that one file into the MSCLoader
Mods folder the user picks; "Remove" deletes exactly that file again.
"""

import errno
import hashlib
import json
import os
import shutil
import socket
import time

HOST, PORT = "127.0.0.1", 47811
RETRY_EVERY = 2.0       # seconds between connection attempts while the game is not reachable
STALE_AFTER = 3.0       # seconds without a message: the game is paused hard, closed or crashed


class LiveLink:
    """Non-blocking client: poll() reads what has arrived, keeps the newest messages."""

    def __init__(self, host=HOST, port=PORT):
        self.addr = (host, port)
        self.sock = None
        self.buf = b""
        self.full = None        # newest "full" message (dict)
        self.live = None        # newest "live" section (dict), newer than full's when present
        self.last_msg = 0.0
        self.next_try = 0.0
        self.error = ""

    def connected(self):
        return self.sock is not None

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None
        self.buf = b""

    def _connect(self):
        now = time.monotonic()
        if now < self.next_try:
            return
        self.next_try = now + RETRY_EVERY
        try:
            s = socket.create_connection(self.addr, timeout=0.2)
            s.setblocking(False)
            self.sock, self.buf, self.error = s, b"", ""
        except OSError as e:
            self.error = str(e)

    def poll(self):
        if self.sock is None:
            self._connect()
            if self.sock is None:
                return
        chunks = []
        while True:
            try:
                data = self.sock.recv(1 << 20)
            except BlockingIOError:
                break
            except OSError as e:
                if getattr(e, "errno", None) in (errno.EAGAIN, errno.EWOULDBLOCK):
                    break
                self.error = str(e)
                self.close()
                return
            if not data:                       # the game closed the connection
                self.error = "the game closed the connection"
                self.close()
                return
            chunks.append(data)
        if not chunks:
            return
        self.buf += b"".join(chunks)
        *lines, self.buf = self.buf.split(b"\n")
        newest = {}
        for line in lines:                     # only the newest of each type matters
            if line.strip():
                newest[line[:20]] = line       # starts with {"type":"full" / "live"
        for line in newest.values():
            try:
                msg = json.loads(line.decode("utf-8"))
            except ValueError:
                continue
            if msg.get("type") == "full":
                self.full, self.live = msg, msg.get("live")
            elif msg.get("type") == "live":
                self.live = msg.get("live")
            self.last_msg = time.monotonic()

    def age(self):
        return time.monotonic() - self.last_msg if self.last_msg else None


# thresholds from the game's FSMs
AFR_RICH, AFR_LEAN = 10.0, 15.1
CHOKE_OFF, CHOKE_FULL = 1.0, 2.0
CHOKE_STEP = 14.7 / 3.2     # AFR change per choke unit (FSM Mixture)
CARB_RESERVE_MIN = 0.095
COLD_ENGINE = 3.0
CHAMBER_LOW, CHAMBER_HIGH = 12.0, 20.0
FUEL_STEP = 70             # the fuel checks of ui.diagnostics (findings are listed by step)


def live_findings(D, H, live, carparts):
    """Findings only a running game can give (mixture, carburettor reserve and chamber now,
    engine temperature), read through helper.read_state: a sleeping simulation FSM is not
    trusted, the saved values and the game's mixture formula stand in for it."""
    out = []
    s = H.read_state({"live": live, "carparts": carparts})
    afr, choke, temp = s["afr"], s["choke"], s["temp"]
    word = "now" if s["afr_live"] else "expected"
    choke_txt = (f"Choke {choke:.2f}" if choke is not None else "Choke ?") + " (1 = off, 2 = full)."
    screw_bad = False
    if s["setting"] is not None:
        low, high = H.carb_setting_range(s["ad"])
        if not low <= s["setting"] <= high:
            screw_bad = True
            richer = s["setting"] > high
            out.append(D.Finding("live.mixture.screw", "fuel", D.BLOCKER,
                                 f"Mixture screw set too {'lean' if richer else 'rich'}"
                                 f" ({s['setting']:.2f}, needs {low:.2f} - {high:.2f})",
                                 "With full choke the mixture cannot get into 10 - 15.1 at this"
                                 f" temperature. Turn the screw {'richer' if richer else 'leaner'}"
                                 " (a lower setting is richer).", [], None, FUEL_STEP))
    if afr is not None and not screw_bad:
        if afr > AFR_LEAN:
            full = afr - CHOKE_STEP * (CHOKE_FULL - choke) if choke is not None else None
            out.append(D.Finding("live.mixture.lean", "fuel", D.CHANCE,
                                 f"Mixture lean {word} (AFR {afr:.1f}), pull the choke out"
                                 + (f" (full choke: about {full:.1f})" if full is not None else ""),
                                 f"{choke_txt} The mixture must be 10 - 15.1 at the moment of"
                                 " starting. Pull the choke out fully before cranking; once the"
                                 " engine runs and warms up, push it back in. Do not touch the"
                                 " gas while cranking: it leans the mixture further.",
                                 [], None, FUEL_STEP))
        elif afr < AFR_RICH:
            out.append(D.Finding("live.mixture.rich", "fuel", D.CHANCE,
                                 f"Mixture rich {word} (AFR {afr:.1f}), push the choke in a little",
                                 f"{choke_txt} Needs 10 - 15.1.", [], None, FUEL_STEP))
    reserve = s["reserve"]
    if reserve is not None and reserve < CARB_RESERVE_MIN:
        out.append(D.Finding("live.carb.reserve", "fuel", D.CHANCE,
                             f"Carburettor reserve still filling ({reserve:.3f} of {CARB_RESERVE_MIN})",
                             "The fuel pump fills it in about 8 s (new pump) to 16 s (worn) with"
                             " the key on. Until then the fuel check does not pass.",
                             [], None, FUEL_STEP))
    chamber = s["chamber"]
    if s["fuel_on"] and s["cold"] and chamber is not None:   # asleep: the save check covers it
        if chamber > CHAMBER_HIGH:
            out.append(D.Finding("live.chamber.flooded", "fuel", D.BLOCKER,
                                 f"Carburettor flooded now (chamber {chamber:.1f}, needs 12 - 20)",
                                 "Hold the gas fully down while cranking: -1.6 per try.",
                                 [], None, FUEL_STEP))
        elif chamber < CHAMBER_LOW:
            presses = max(1, int((CHAMBER_LOW - chamber) / 3.0 + 0.999))
            out.append(D.Finding("live.chamber.dry", "fuel", D.BLOCKER,
                                 f"Carburettor dry now (chamber {chamber:.1f}, needs 12 - 20)",
                                 f"Press and release the gas pedal about {presses} time(s)"
                                 " (+3 - 4.5 each).", [], None, FUEL_STEP))
    if temp is not None:
        out.append(D.Finding("live.engine.temp", "engine", D.INFO,
                             f"Engine temperature {temp:.1f} °C",
                             "At 3 °C or below the carburettor chamber must hold 12 - 20, and the"
                             " battery needs more charge to crank.", [], None, 900))
    if s["rpm_stuck"]:
        out.append(D.Finding("live.rpm.stuck", "engine", D.WARNING,
                             f"Game bug: engine speed stuck at {s['rpm']:.0f} rpm with the engine off",
                             "A save made with the engine running loads with the old engine speed;"
                             " the game then heats the engine by itself (about 1 °C a second)."
                             " Turn the key to START once: that resets it.", [], None, 902))
    if not s["fuel_on"] or not s["mix_on"]:
        out.append(D.Finding("live.asleep", "fuel", D.INFO,
                             "The car's simulation is asleep (values from its saved state)",
                             "The game runs the engine simulation only when it is needed (for"
                             " example near the car or with the key on). Until then the fuel"
                             " values come from what the game would save, and the mixture from"
                             " the game's formula.", [], None, 901))
    return out


def snapshot_state(D, link, H):
    """Provider for ui.diagnostics.Source."""
    link.poll()
    if link.full is None:
        if not link.connected():
            link_state = "Game not reachable: start My Winter Car with the MWE Live mod loaded."
        else:
            link_state = "Connected, waiting for the first state..."
        return {"carparts": {}, "status": link_state, "live": True}
    carparts = live_carparts(link)
    live = link.live or {}
    temp = H.read_state({"live": live, "carparts": carparts})["temp"]
    states = ", ".join(f"{k} [{v.get('state') or 'asleep'}]" for k, v in live.items()
                       if k != "globals")
    age = link.age()
    if not link.connected() or (age is not None and age > STALE_AFTER):
        status = "Connection to the game lost: showing the last known state."
    else:
        status = f"Live from the game. {states}"
    return {"carparts": carparts,
            "savefile": {"WeatherTemp": {"type": "FLOAT", "value": temp}}
            if isinstance(temp, (int, float)) else None,
            "findings": live_findings(D, H, live, carparts),
            "status": status,
            "live": True}


def live_carparts(link):
    files = (link.full or {}).get("files") or {}
    carparts = files.get("carparts.txt")
    if not carparts:
        carparts = {}
        for name, values in files.items():
            if "carpart" in name.lower():
                carparts.update(values)
    return carparts


# ------------------------------------------------------------------ installing the game mod

MOD_FILE = "MWELiveView.dll"
MODS_DIR_SETTING = "corris_live_mods_dir"


def _sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def guess_mods_dir(game_dir):
    """The MSCLoader Mods folder of the game, if it can be told: doorstop_config.ini
    [MSCLoader] mods = GF means <game>/Mods. None when unknown."""
    if not game_dir:
        return None
    mode = None
    try:
        with open(os.path.join(game_dir, "doorstop_config.ini"), encoding="utf-8", errors="replace") as f:
            section = ""
            for line in f:
                line = line.strip()
                if line.startswith("["):
                    section = line.strip("[]").lower()
                elif section == "mscloader" and "=" in line:
                    k, v = (s.strip() for s in line.split("=", 1))
                    if k.lower() == "mods":
                        mode = v.upper()
    except OSError:
        pass
    mods = os.path.join(game_dir, "Mods")
    if mode in (None, "GF") and os.path.isdir(mods):
        return mods
    return None


def loader_installed(game_dir):
    return bool(game_dir) and os.path.isfile(
        os.path.join(game_dir, "mywintercar_Data", "Managed", "MSCLoader.dll"))


class ModInstaller:
    def __init__(self, api):
        self.api = api
        self.source = os.path.join(api.plugin_dir, "mod", MOD_FILE)

    def mods_dir(self):
        saved = self.api.config.get_setting(MODS_DIR_SETTING, "")
        if saved and os.path.isdir(saved):
            return saved
        return guess_mods_dir(self.api.game_dir)

    def state(self):
        """'missing' (not in the chosen Mods folder), 'current' or 'other' (another version)."""
        d = self.mods_dir()
        target = os.path.join(d, MOD_FILE) if d else None
        if not target or not os.path.isfile(target):
            return "missing", target
        return ("current" if _sha(target) == _sha(self.source) else "other"), target

    def install(self, parent):
        from PyQt5.QtWidgets import QMessageBox
        from ui import file_dialogs
        title = "Install Live View Mod"
        if not os.path.isfile(self.source):
            QMessageBox.warning(parent, title, f"The mod file is missing from the plugin:\n{self.source}")
            return
        game = self.api.game_dir
        if not loader_installed(game):
            r = QMessageBox.question(
                parent, title,
                "MSCLoader was not found in the game folder"
                + (f"\n{game}" if game else " (set it in Options > Game Folder)")
                + ".\n\nThe Live View mod needs MSCLoader for My Winter Car. Install it first.\n\n"
                "Choose a Mods folder anyway?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        start = self.mods_dir() or game or ""
        folder = file_dialogs.existing_directory(parent, "Choose the MSCLoader Mods folder of My Winter Car",
                                                 start)
        if not folder:
            return
        if os.path.basename(os.path.normpath(folder)).lower() != "mods":
            r = QMessageBox.question(parent, title,
                                     f"This folder is not called 'Mods':\n{folder}\n\nCopy the mod there anyway?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        target = os.path.join(folder, MOD_FILE)
        exists = os.path.isfile(target)
        same = exists and _sha(target) == _sha(self.source)
        if same:
            self.api.config.set_setting(MODS_DIR_SETTING, folder)
            QMessageBox.information(parent, title, f"This version is already installed:\n{target}")
            return
        what = "Replace the installed version with this one" if exists else "Copy the mod"
        r = QMessageBox.question(
            parent, title,
            f"{what}?\n\nFrom: {self.source}\nTo:   {target}\n\nOnly this one file is copied. "
            "Restart the game if it is running.", QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r != QMessageBox.Yes:
            return
        shutil.copy2(self.source, target)
        self.api.config.set_setting(MODS_DIR_SETTING, folder)
        QMessageBox.information(parent, title, f"Installed:\n{target}\n\nStart the game (or restart it)"
                                " and load your save; the window here connects by itself.")

    def remove(self, parent):
        from PyQt5.QtWidgets import QMessageBox
        title = "Remove Live View Mod"
        state, target = self.state()
        if state == "missing":
            QMessageBox.information(parent, title, "The mod is not installed in the known Mods folder"
                                    + (f":\n{os.path.dirname(target)}" if target else "."))
            return
        r = QMessageBox.question(parent, title, f"Delete this file?\n{target}",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r == QMessageBox.Yes:
            os.remove(target)
            QMessageBox.information(parent, title, "Removed. Restart the game if it is running.")

    def open_folder(self, parent):
        from PyQt5.QtCore import QUrl
        from PyQt5.QtGui import QDesktopServices
        from PyQt5.QtWidgets import QMessageBox
        d = self.mods_dir()
        if not d:
            QMessageBox.information(parent, "Mods Folder", "The Mods folder is not known yet: "
                                    "use Install Live View Mod... and choose it.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def status_line(self):
        state, target = self.state()
        return {"missing": "Live View mod: not installed.",
                "current": "Live View mod: installed.",
                "other": "Live View mod: another version is installed (Install to update)."}[state]


def _load_local(api, name):
    """A module next to this file (the plugin manager loads plugin.py by path only)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"corris_live_{name}",
                                                  os.path.join(api.plugin_dir, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_view(D, link, src, cache_s=0.1):
    """view() -> dict(active, live, findings, verdict, status) of the running game, shared by
    the windows and the button checks (cached for a moment: several ask per refresh)."""
    last = {"t": -1.0, "v": None}

    def view():
        now = time.monotonic()
        if last["v"] is not None and now - last["t"] < cache_s:
            return last["v"]
        result = None
        try:
            result = src.read()
        except Exception as e:      # never break a window over one bad message
            src.status = f"Live data could not be read: {e}"
        age = link.age()
        fresh = link.connected() and age is not None and age <= STALE_AFTER
        findings = result[0] if result else []
        v = dict(active=bool(fresh and result is not None), live=link.live or {},
                 carparts=live_carparts(link),
                 findings=findings, status=src.status,
                 verdict=D.will_start([f for f in findings if not f.id.startswith("value.")]))
        last["t"], last["v"] = now, v
        return v
    return view


def save_live_data(link, parent):
    """Write the newest state from the game to a JSON file (to look at or send along)."""
    from PyQt5.QtWidgets import QMessageBox
    from ui import file_dialogs
    title = "Save Live Data"
    if link.full is None:
        QMessageBox.information(parent, title, "Nothing received from the game yet.")
        return
    path = file_dialogs.save_file(parent, "Save the live game state", "corris_live_state.json",
                                  "JSON (*.json)")
    if not path:
        return
    data = dict(link.full)
    if link.live:
        data["live"] = link.live
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    QMessageBox.information(parent, title, f"Saved:\n{path}")


def register(api):
    D = api.diagnostics
    link = LiveLink()
    inst = ModInstaller(api)
    helper = _load_local(api, "helper")
    windows = {}

    def provider():
        state = snapshot_state(D, link, helper)
        if not link.connected():
            state["status"] = (state.get("status", "") + "\n" + inst.status_line()).strip()
        return state

    src = api.register_diagnostics_source("snapshot", "Running game (Corris Live)", provider,
                                          refresh_ms=250)
    view = make_view(D, link, src)

    def show(key, make):
        w = windows.get(key)
        if w is None:
            w = windows[key] = make()
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    def open_guide(parent=None):
        return show("guide", lambda: helper.FixingGuide(api.main_window, D, view))

    def open_helper(parent=None):
        log = os.path.join(api.plugin_dir, "cache", "start_helper_log.jsonl")
        return show("helper", lambda: helper.StartHelper(api.main_window, D, view, open_guide, log))

    # the buttons need view(), view() needs the source: set them after registering
    src.actions[:] = [
        ("Start Helper", open_helper, lambda w: view()["active"]),
        ("Fixing Guide", open_guide, lambda w: view()["active"] and view()["verdict"] == "no"),
        ("Install Live View Mod...", inst.install), ("Remove Live View Mod", inst.remove),
        ("Open Mods Folder", inst.open_folder)]
    mw = api.main_window
    api.add_menu_action("Live Diagnostics", lambda *_: api.open_diagnostics("snapshot"),
                        menu="Tools/Corris Live")
    api.add_menu_action("Start Helper", lambda *_: open_helper(), menu="Tools/Corris Live")
    api.add_menu_action("Fixing Guide", lambda *_: open_guide(), menu="Tools/Corris Live")
    api.add_menu_action("Save Live Data...", lambda *_: save_live_data(link, mw),
                        menu="Tools/Corris Live")
    api.add_menu_action("Install Live View Mod...", lambda *_: inst.install(mw), menu="Tools/Corris Live")
    api.add_menu_action("Remove Live View Mod", lambda *_: inst.remove(mw), menu="Tools/Corris Live")
    api.add_menu_action("Open Mods Folder", lambda *_: inst.open_folder(mw), menu="Tools/Corris Live")
