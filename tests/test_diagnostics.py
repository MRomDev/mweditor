"""Tests for ui/diagnostics.py on a made-up car. Run from the repo root:
    python -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui import diagnostics as D  # noqa: E402


def _put(data, key, typ, value):
    data[key] = {"type": typ, "value": value}


def _part(data, prefix, n, aid=1, wear=90.0, tgh=8.0, bolts=None, counter=True):
    base = f"{prefix}{n}"
    _put(data, base + "AID", "INT", aid)
    _put(data, base + "WEA", "FLOAT", wear)
    _put(data, base + "TGH", "FLOAT", tgh)
    if bolts is not None:
        _put(data, base + "BLT", "LIST", [f"int({b})" for b in bolts])
    if counter:
        cur = data.get(prefix, {}).get("value", 0)
        _put(data, prefix, "INT", max(cur, n))
    return base


def running_car():
    """A Corris that starts: every part, wire, charge and fuel in order."""
    d = {}
    _put(d, "VIN1010AID", "INT", 1)
    _put(d, "VIN1110AID", "INT", 1)
    for prefix in ("VIN102", "VIN105", "VIN107", "VIN109", "VIN110", "VIN115", "VIN120",
                   "VIN130", "VIN131", "VIN133", "VIN134", "VIN125", "VIN113", "VIN124",
                   "VIN212", "FANBELT0"):
        _part(d, prefix, 1)
    for cyl in (1, 2, 3, 4):
        _part(d, "VIN103", cyl, aid=cyl)
        _part(d, "SPRKPLUG0", cyl, aid=cyl)
    for i in range(1, 9):
        _part(d, "VIN117", i, aid=i)
    tank = _part(d, "VIN204", 1)
    _put(d, tank + "DAT", "FLOAT", 30.0)
    batt = _part(d, "CARBATTERY0", 1, tgh=0.0)
    _put(d, batt + "DA1", "FLOAT", 130.0)
    _put(d, batt + "DA2", "FLOAT", 145.0)
    for wire in ("WiringBatteryHarness", "WiringBatteryGround", "WiringIgnitionFusebox",
                 "WiringBatteryStarter", "WiringCoilHarness", "WiringAlternatorRegulator",
                 "WiringRegulatorHarness"):
        _put(d, wire, "BOOL", True)
    for wire, n in D.BOLTED_WIRES.items():
        if wire in d:
            _put(d, wire + "BLT", "LIST", ["int(8)"] * n)
            _put(d, wire + "TGH", "FLOAT", 8.0 * n)
    return d


def ids(findings, severity=None):
    return {f.id for f in findings if severity is None or f.severity == severity}


class DiagnoseTest(unittest.TestCase):
    def test_running_car_starts(self):
        fs = D.diagnose(running_car())
        self.assertEqual(D.will_start(fs), "yes", [f.title for f in fs if f.severity != D.INFO])
        self.assertEqual({f.severity for f in fs}, {D.INFO})

    def test_empty_save_does_not_start(self):
        fs = D.diagnose({})
        self.assertEqual(D.will_start(fs), "no")
        self.assertIn("part.block", ids(fs, D.BLOCKER))
        self.assertIn("part.battery.1", ids(fs, D.BLOCKER))

    def test_battery_on_charger(self):
        d = running_car()
        d["CARBATTERY01AID"]["value"] = 2
        fs = D.diagnose(d)
        self.assertIn("part.battery.charger", ids(fs, D.BLOCKER))

    def test_battery_charge_levels(self):
        for charge, sev in ((80.0, D.BLOCKER), (88.0, D.BLOCKER), (100.0, D.CHANCE), (120.0, None)):
            d = running_car()
            d["CARBATTERY01DA1"]["value"] = charge
            got = [f for f in D.diagnose(d) if f.id == "battery.charge"]
            if sev is None:
                self.assertEqual(got, [], charge)
            else:
                self.assertEqual(got[0].severity, sev, charge)
                self.assertEqual(got[0].fix.edits[0].value, 145.0)

    def test_loose_wire_fix_makes_it_start(self):
        d = running_car()
        d["WiringBatteryGroundBLT"]["value"] = ["int(0)", "int(0)"]
        d["WiringBatteryGroundTGH"]["value"] = 0.0
        fs = D.diagnose(d)
        f = next(f for f in fs if f.id == "wire.WiringBatteryGround.bolts")
        self.assertEqual(f.severity, D.BLOCKER)
        D.apply_fix(d, f.fix)
        self.assertEqual(d["WiringBatteryGroundBLT"]["value"], ["int(8)", "int(8)"])
        self.assertEqual(d["WiringBatteryGroundTGH"]["value"], 16.0)
        self.assertEqual(D.will_start(D.diagnose(d)), "yes")

    def test_missing_wire_key_counts_as_disconnected(self):
        d = running_car()
        for k in ("WiringBatteryStarter", "WiringBatteryStarterBLT", "WiringBatteryStarterTGH"):
            del d[k]
        f = next(f for f in D.diagnose(d) if f.id == "wire.WiringBatteryStarter")
        D.apply_fix(d, f.fix)
        self.assertIs(d["WiringBatteryStarter"]["value"], True)
        self.assertEqual(d["WiringBatteryStarter"]["type"], "BOOL")
        self.assertEqual(d["WiringBatteryStarterTGH"]["value"], 8.0)
        self.assertEqual(D.will_start(D.diagnose(d)), "yes")

    def test_key_case_does_not_matter(self):
        d = {k.lower(): v for k, v in running_car().items()}
        self.assertEqual(D.will_start(D.diagnose(d)), "yes")

    def test_one_dead_cylinder_still_starts(self):
        d = running_car()
        d["VIN1031AID"]["value"] = 0                  # piston 1 out
        fs = D.diagnose(d)
        self.assertIn("part.piston.1", ids(fs, D.WARNING))
        self.assertNotIn("cylinders.pairs", ids(fs))
        self.assertEqual(D.will_start(fs), "yes")

    def test_dead_pair_does_not_start(self):
        d = running_car()
        d["VIN1031AID"]["value"] = 0                  # piston 1 out
        d["SPRKPLUG01AID"]["value"] = 0               # plug place 1 = cylinder 4
        fs = D.diagnose(d)
        self.assertIn("part.spark_plug.1", ids(fs))
        self.assertIn("cylinders.pairs", ids(fs, D.BLOCKER))

    def test_loose_rocker_stops_its_cylinder(self):
        d = running_car()
        d["VIN1173TGH"]["value"] = 0.0                # rocker 3 = cylinder 2
        d["VIN1175TGH"]["value"] = 0.0                # rocker 5 = cylinder 3
        fs = D.diagnose(d)
        self.assertIn("rocker.3.loose", ids(fs))
        self.assertIn("cylinders.pairs", ids(fs, D.BLOCKER))

    def test_worn_starter_is_a_chance(self):
        d = running_car()
        d["VIN1301WEA"]["value"] = 10.0
        fs = D.diagnose(d)
        f = next(f for f in fs if f.id == "starter.wear")
        self.assertEqual(f.severity, D.CHANCE)
        self.assertIn("40%", f.detail)
        self.assertEqual(D.will_start(fs), "maybe")

    def test_broken_timing_belt_and_empty_tank(self):
        d = running_car()
        d["VIN1071WEA"]["value"] = 0.5
        d["VIN2041DAT"]["value"] = 0.1
        fs = D.diagnose(d)
        self.assertTrue({"timing_belt.broken", "fuel.empty"} <= ids(fs, D.BLOCKER))

    def test_alternative_parts_count(self):
        d = running_car()
        d["VIN1151AID"]["value"] = 0                  # standard camshaft out
        _part(d, "CAMTUNEc0", 1)                      # rally camshaft in
        self.assertEqual(D.will_start(D.diagnose(d)), "yes")

    def test_instance_above_counter_is_not_loaded(self):
        d = running_car()
        d["VIN130"]["value"] = 0                      # starter counter below instance 1
        fs = D.diagnose(d)
        self.assertIn("part.starter", ids(fs, D.BLOCKER))
        f = next(f for f in fs if f.id == "save.unloaded.VIN1301")
        D.apply_fix(d, f.fix)
        self.assertEqual(d["VIN130"]["value"], 1)
        self.assertEqual(D.will_start(D.diagnose(d)), "yes")

    def test_no_charging_is_only_a_warning(self):
        d = running_car()
        d["FANBELT01AID"]["value"] = 0
        fs = D.diagnose(d)
        self.assertIn("charging", ids(fs, D.WARNING))
        self.assertEqual(D.will_start(fs), "yes")

    def test_cam_timing(self):
        for crank, cam, sev in ((50.0, 50.0, None), (-4.99e-05, -3.88e-05, None),
                                (50.0, 55.0, D.WARNING), (55.0, 50.0, D.WARNING),
                                (70.0, 5.0, D.BLOCKER), (0.0, 355.0, D.BLOCKER)):
            d = running_car()
            _put(d, "TimingCrank", "FLOAT", crank)
            _put(d, "TimingCam", "FLOAT", cam)
            got = [f for f in D.diagnose(d) if f.id == "engine.timing"]
            if sev is None:
                self.assertEqual(got, [], (crank, cam))
                continue
            self.assertEqual(got[0].severity, sev, (crank, cam))
            D.apply_fix(d, got[0].fix)
            self.assertEqual([f for f in D.diagnose(d) if f.id == "engine.timing"], [])

    def test_carburettor_chamber(self):
        for chamber, sev in ((16.0, None), (12.5, None), (25.0, D.BLOCKER), (8.0, D.INFO)):
            d = running_car()
            _put(d, "CarbChamber", "FLOAT", chamber)
            got = [f for f in D.diagnose(d) if f.id in ("fuel.flooded", "fuel.dry")]
            if sev is None:
                self.assertEqual(got, [], chamber)
            else:
                self.assertEqual(got[0].severity, sev, chamber)
                D.apply_fix(d, got[0].fix)
                self.assertEqual(d["CarbChamber"]["value"], 16.0)

    def test_warm_weather_skips_the_chamber_check(self):
        d = running_car()
        _put(d, "CarbChamber", "FLOAT", 25.0)
        save = {"WeatherTemp": {"type": "FLOAT", "value": 10.0}}
        self.assertNotIn("fuel.flooded", ids(D.diagnose(d, save)))

    def test_weather_sets_the_cold_battery_limit(self):
        d = running_car()
        d["CARBATTERY01DA1"]["value"] = 100.0
        mild = {"WeatherTemp": {"type": "FLOAT", "value": -2.0}}       # needs about 93
        frost = {"WeatherTemp": {"type": "FLOAT", "value": -19.8}}     # needs about 111
        self.assertNotIn("battery.charge", ids(D.diagnose(d, mild)))
        self.assertIn("battery.charge", ids(D.diagnose(d, frost), D.CHANCE))

    def test_findings_follow_the_game_order(self):
        fs = D.diagnose({})
        steps = [f.step for f in fs]
        self.assertEqual(steps, sorted(steps))
        self.assertEqual(fs[0].system, "electrics")


class FixUndoAndSourcesTest(unittest.TestCase):
    def test_undo_restores_changed_and_new_keys(self):
        car = running_car()
        before = {k: dict(v) for k, v in car.items()}
        fix = D.Fix("t", [D.Edit("WiringBatteryHarness", "bool", False),
                          D.Edit("BrandNewKey", "float", 1.0)])
        undo = D.apply_fix(car, fix)
        self.assertIn("BrandNewKey", car)
        D.undo_fix(car, undo)
        self.assertEqual(car, before)

    def test_live_ignores_counters(self):
        car = running_car()
        counter = [k for k in car if k.upper() == "CARBATTERY0"][0]
        car[counter]["value"] = 0           # in a save this battery would not be loaded
        self.assertEqual(D.will_start(D.diagnose(car)), "no")
        self.assertNotEqual(D.will_start(D.diagnose(car, live=True)), "no")

    def test_source_adds_plugin_findings(self):
        extra = D.Finding("live.x", "engine", D.BLOCKER, "Seized", step=1)
        src = D.Source("t", "T", lambda: {"carparts": running_car(), "findings": [extra]})
        findings, status, live = src.read()
        self.assertTrue(live)
        self.assertIn(extra, findings)
        self.assertEqual(D.will_start(findings), "no")
        self.assertIsNone(D.Source("n", "N", lambda: None).read())

    def test_loose_bolts_name_the_tool(self):
        car = running_car()
        _part(car, "VIN130", 1, bolts=[8, 3, 8], tgh=19.0)         # starter: 3 x 8 mm
        f = {x.id: x for x in D.diagnose(car)}["bolts.VIN1301"]
        self.assertEqual(f.severity, D.INFO)                       # TGH >= 1: still bolted
        self.assertIn("bolt 2 (8 mm, 3 of 8)", f.detail)
        D.apply_fix(car, f.fix)
        self.assertEqual(car["VIN1301BLT"]["value"], ["int(8)"] * 3)
        self.assertEqual(car["VIN1301TGH"]["value"], 24.0)
        self.assertNotIn("bolts.VIN1301", {x.id for x in D.diagnose(car)})

    def test_unbolted_part_and_alternator_tension(self):
        car = running_car()
        _part(car, "VIN113", 1, bolts=[0, 0, 0, 0, 0], tgh=0.0)   # carburettor, 9 mm
        _part(car, "VIN133", 1, bolts=[8, 5], tgh=8.0)             # alternator: tension bolt
        f = {x.id: x for x in D.diagnose(car)}
        self.assertEqual(f["bolts.VIN1131"].severity, D.WARNING)
        self.assertIn("fall off", f["bolts.VIN1131"].detail)
        self.assertIn("tension bolt (screwdriver)", f["bolts.VIN1331"].detail)
        D.apply_fix(car, f["bolts.VIN1331"].fix)
        self.assertEqual(car["VIN1331TGH"]["value"], 8.0)          # BLT[1] is not in TGH

    def test_bolts_of_removed_parts_and_spare_wheel_ignored(self):
        car = running_car()
        _part(car, "VIN130", 2, aid=0, bolts=[0, 0, 0], tgh=0.0)
        _part(car, "RIM14STEELa0", 1, aid=5, bolts=[0, 0, 0, 0], tgh=8.0)
        ids = {x.id for x in D.diagnose(car)}
        self.assertNotIn("bolts.VIN1302", ids)
        self.assertNotIn("bolts.RIM14STEELa01", ids)

    def test_wire_bolts_name_the_tool(self):
        car = running_car()
        _put(car, "WiringBatteryStarterTGH", "FLOAT", 0.0)
        f = {x.id: x for x in D.diagnose(car)}["wire.WiringBatteryStarter.bolts"]
        self.assertIn("(1 x 6 mm)", f.detail)


if __name__ == "__main__":
    unittest.main()
