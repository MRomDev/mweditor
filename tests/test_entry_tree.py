"""Tests for the grouping of the entries list (ui/entry_tree.py). Run from the repo root:
    python -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui.entry_tree import attach_params, build_groups, kind_label  # noqa: E402


class Grouping(unittest.TestCase):
    def test_instances_under_their_kind(self):
        keys = {"Fuel Tank": "VIN204", "Fuel Tank 1": "VIN2041", "Fuel Tank 2": "VIN2042",
                "14\" Wheel (SLX) 0": "RIM14SLXa0", "14\" Wheel (SLX) 01": "RIM14SLXa01",
                "Money": "PlayerMoney"}
        self.assertEqual(build_groups(keys), [
            ("14\" Wheel (SLX) 0", ["14\" Wheel (SLX) 01"]),
            ("Fuel Tank", ["Fuel Tank 1", "Fuel Tank 2"]),
            ("Money", [])])

    def test_shortest_kind_wins(self):
        # VIN40710 is instance 10 of VIN407, not instance 0 of instance VIN4071
        keys = {"Door": "VIN407", "Door 1": "VIN4071", "Door 10": "VIN40710", "Door 2": "VIN4072"}
        self.assertEqual(build_groups(keys), [("Door", ["Door 1", "Door 2", "Door 10"])])

    def test_no_kind_in_the_save_no_group(self):
        self.assertEqual(build_groups({"Door 1": "VIN4071", "Door 2": "VIN4072"}),
                         [("Door 1", []), ("Door 2", [])])

    def test_only_counters_are_kinds(self):
        # no VIN506C counter in the save: VIN506C1 must not take VIN506C10 as an instance
        keys = {"P 1": "VIN506C1", "P 10": "VIN506C10", "P 2": "VIN506C2"}
        # ... but they are variants of one kind: a group of their own, without a counter row
        self.assertEqual(build_groups(keys, is_kind=lambda k: False), [("P", ["P 1", "P 2", "P 10"])])
        self.assertEqual(build_groups({"J": "jc", "J 1": "jc1", "J 10": "jc10"}, is_kind=lambda k: k == "jc"),
                         [("J", ["J 1", "J 10"])])

    def test_variants_without_counter(self):
        keys = {"Bootlid (Standard) 1": "VIN412B1", "Bootlid (Standard) 2": "VIN412B2",
                "Bootlid (GT) 1": "VIN412C1", "Engine Block 0": "VIN1010", "Cylinder Head 0": "VIN1110",
                "Spray Can 01": "spraycan01", "Spray Can 02": "spraycan02"}
        self.assertEqual(build_groups(keys, is_kind=lambda k: False), [
            ("Bootlid (GT) 1", []),                     # one alone: no group
            ("Bootlid (Standard)", ["Bootlid (Standard) 1", "Bootlid (Standard) 2"]),
            ("Cylinder Head 0", []), ("Engine Block 0", []),   # base "VIN" has no digit
            ("Spray Can 01", []), ("Spray Can 02", [])])

    def test_label(self):
        self.assertEqual(kind_label("14\" Wheel (SLX) 0", 8), "14\" Wheel (SLX) [8]")
        self.assertEqual(kind_label("Fuel Tank", 3), "Fuel Tank [3]")


class Params(unittest.TestCase):
    def test_item_values_join_their_instance(self):
        nav = {n: {"key": k, "entries": [k]} for n, k in (
            ("Juice Concentrate 1", "juiceconcentrate1"), ("Juice Concentrate 10", "juiceconcentrate10"),
            ("a", "juiceconcentrate10ContainsJuice"), ("b", "juiceconcentrate1KiljuAlc"),
            ("c", "JokkeKiljuAngry"), ("d", "juiceconcentrate1extra"))}
        attach_params(nav)
        self.assertEqual(nav["Juice Concentrate 10"]["entries"],
                         ["juiceconcentrate10", "juiceconcentrate10ContainsJuice"])
        self.assertEqual(nav["Juice Concentrate 1"]["entries"], ["juiceconcentrate1", "juiceconcentrate1KiljuAlc"])
        self.assertIn("c", nav)
        self.assertIn("d", nav)          # the rest must start with a capital letter

    def test_entry_of_own_values_joins(self):
        nav = {"Engine Block 0": {"key": "VIN1010", "entries": ["VIN1010RGB", "VIN1010POS"]},
               "Engine Block 0P": {"key": "VIN1010P", "entries": ["VIN1010PTT"]}}
        attach_params(nav)
        self.assertEqual(list(nav), ["Engine Block 0"])
        self.assertEqual(nav["Engine Block 0"]["entries"], ["VIN1010RGB", "VIN1010POS", "VIN1010PTT"])

    def test_variants_stay_apart(self):
        nav = {"Bootlid": {"key": "VIN412", "entries": ["VIN412"]},
               "Bootlid (Standard) 3": {"key": "VIN412B3", "entries": ["VIN412B3POS", "VIN412B3AID"]}}
        attach_params(nav)
        self.assertEqual(len(nav), 2)

    def test_grouped_parts_untouched(self):
        nav = {"Hood 1": {"key": "VIN4111", "entries": ["VIN4111RGB", "VIN4111PT"]},
               "x": {"key": "VIN4111Other", "entries": ["VIN4111Other", "VIN4111RGB"]}}
        attach_params(nav)
        self.assertEqual(len(nav), 2)


if __name__ == "__main__":
    unittest.main()
