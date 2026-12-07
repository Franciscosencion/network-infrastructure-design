"""Tests for netdesign_calc.py. Run from the repository root:
    python3 -m unittest discover -s tests
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import netdesign_calc as nc  # noqa: E402


class ArticleExamples(unittest.TestCase):
    """The numbers printed in the article."""

    def test_oversubscription(self):
        self.assertAlmostEqual(nc.oversubscription(48, 100, 8, 400), 1.5)

    def test_utilization(self):
        self.assertAlmostEqual(nc.utilization(960, 3200), 0.30)
        self.assertAlmostEqual(nc.utilization(960, 2800), 960 / 2800)

    def test_after_failure(self):
        self.assertAlmostEqual(nc.oversubscription_after_failure(48, 100, 8, 400, 1), 4800 / 2800)
        self.assertAlmostEqual(nc.oversubscription_after_failure(48, 100, 8, 400, 2), 2.0)

    def test_two_tier(self):
        self.assertEqual(nc.max_servers_two_tier(128, 4, 48), (62, 2976))
        self.assertEqual(nc.max_servers_two_tier(128, 4, 32), (62, 1984))

    def test_bisection(self):
        self.assertEqual(nc.bisection(124, 8, 400), 198400)

    def test_ecmp_table(self):
        expected = {2: (0.125, 6.13, 1.75, 0.13), 3: (0.344, 5.36, 2.30, 0.34),
                    4: (0.590, 4.69, 2.68, 0.63), 8: (0.998, 2.75, 3.14, 2.11)}
        for m, (p, e0, e1, e2) in expected.items():
            self.assertAlmostEqual(round(nc.ecmp_collision(8, m), 3), p)
            got = nc.ecmp_expected_paths(8, m)
            self.assertEqual([float(nc.r2(x)) for x in got], [e0, e1, e2])

    def test_availability(self):
        self.assertAlmostEqual(nc.availability_parallel(0.999), 0.999999)
        self.assertAlmostEqual(nc.availability_shared(0.999, 0.9995), 0.9994990005)
        self.assertAlmostEqual(nc.downtime_minutes(nc.availability_shared(0.999, 0.9995)), 263.5057, places=3)

    def test_mtu(self):
        self.assertEqual(nc.vxlan_underlay_mtu(9000), (9050, 9070))
        self.assertEqual(nc.vxlan_underlay_mtu(9000, inner_vlan_tags=1), (9054, 9074))


class EdgeCases(unittest.TestCase):

    def test_all_uplinks_failed_is_isolated(self):
        self.assertIsNone(nc.oversubscription_after_failure(48, 100, 8, 400, 8))

    def test_invalid_failure_counts(self):
        for f in (-1, 9, 1.5):
            with self.assertRaises(ValueError):
                nc.oversubscription_after_failure(48, 100, 8, 400, f)

    def test_zero_uplinks_or_capacity(self):
        with self.assertRaises(ValueError):
            nc.oversubscription(48, 100, 0, 400)
        with self.assertRaises(ValueError):
            nc.utilization(8, 0)

    def test_reserved_more_than_ports(self):
        with self.assertRaises(ValueError):
            nc.max_servers_two_tier(4, 6, 48)

    def test_odd_leaf_count(self):
        self.assertEqual(nc.bisection(3, 8, 400), 3200)

    def test_ecmp_domains(self):
        self.assertEqual(nc.ecmp_expected_paths(1, 0), (1.0, 0.0, 0.0))
        self.assertEqual(nc.ecmp_collision(8, 9), 1.0)
        self.assertEqual(nc.ecmp_collision(8, 0), 0.0)
        with self.assertRaises(ValueError):
            nc.ecmp_collision(0, 2)

    def test_invalid_probabilities(self):
        for bad in (1.1, -0.1, float("nan")):
            with self.assertRaises(ValueError):
                nc.availability_parallel(bad)

    def test_invalid_mtu(self):
        with self.assertRaises(ValueError):
            nc.vxlan_underlay_mtu(0)


if __name__ == "__main__":
    unittest.main()
