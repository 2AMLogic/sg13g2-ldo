"""Offline tests for clamp_campaign.py: no simulator, no PDK."""
import unittest

import clamp_campaign as cc


class Verdict(unittest.TestCase):
    def test_peak_is_absolute_and_reports_its_time(self):
        self.assertEqual(cc.peaks([0, 1, 2], [3.63, 3.63, 0.0], [3.0, 0.3, 3.4]), (3.4, 2))

    def test_limit_is_not_rounded(self):
        peak, _ = cc.peaks([0], [3.63], [0.3299])
        self.assertGreater(peak, cc.LIMIT_V)

    def test_main_set_covers_the_grid_extension_and_controls(self):
        cases = cc.main_cases()
        kinds = {}
        for c in cases:
            kinds[(c["kind"], c["variant"])] = kinds.get((c["kind"], c["variant"]), 0) + 1
        self.assertEqual(kinds[("profile", "new")], 151)
        self.assertEqual(kinds[("dc", "new")], 135)
        self.assertEqual(kinds[("dc", "control")], 135)
        self.assertIn(("short", "control"), kinds)

    def test_every_request_is_a_full_cross_product(self):
        for g in cc.groups(cc.main_cases()):
            n = 1
            for axis in ({cc.section(c) for c in g}, {c["temp"] for c in g}, {c["vin"] for c in g}):
                n *= len(axis)
            self.assertEqual(n, len(g))


if __name__ == "__main__":
    unittest.main()
