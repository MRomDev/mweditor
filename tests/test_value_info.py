"""Tests for the Info column names of paint and tyres (ui/value_info.py). Run from the repo root:
    python -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ui import names  # noqa: E402
from ui.value_info import info  # noqa: E402


def text(key, group, value):
    return info(key, "INT", value, group).text


class PaintAndTyreNames(unittest.TestCase):
    def test_body_paint_type_is_the_games_table(self):
        self.assertEqual(text("VIN4111PT", "VIN4111", 0), "Rusty")
        self.assertEqual(text("VIN4111PT", "VIN4111", 3), "Metallic")
        self.assertEqual(text("VIN4111PT", "VIN4111", 13), "GT 2 (new)")
        self.assertEqual(text("VIN4111PT", "VIN4111", 20), "Unknown paint (20)")

    def test_rims(self):
        g = "RIM14STEELb01"
        self.assertEqual(text(g + "PT", g, 0), "Rusty")
        self.assertEqual(text(g + "PT", g, 2), "Polished")
        self.assertEqual(text(g + "TT", g, 0), "No tyre")
        self.assertEqual(text(g + "TT", g, 6), "Studded (Nuijapoika)")
        self.assertEqual(text(g + "TS", g, 1), "175/60 R14")
        self.assertEqual(text("RIM13STEELa01TS", "RIM13STEELa01", 0), "175/82 R13")

    def test_parameter_names(self):
        g = "RIM14STEELb01"
        self.assertEqual([names.param_of(g + s, g) for s in ("PC", "TT", "TS")],
                         ["Paint Colour", "Tyre Type", "Tyre Size"])


if __name__ == "__main__":
    unittest.main()
