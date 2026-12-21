"""Fixed-response original Lua vs V2 differential tests."""
import unittest

from .common import diff


class DifferentialTests(unittest.TestCase):
    def test_primary_differential(self):
        d = diff("primary")
        self.assertTrue(d["equal"], d["first_diff"])
        self.assertGreaterEqual(d["steps_compared"], 73)
        self.assertEqual(d["digest_lua"], d["digest_v2"])
        self.assertEqual(d["v2"]["fallbacks"], [])
        self.assertEqual(len(d["v2"]["sources"]), 9)
        for path, meta in d["v2"]["sources"].items():
            self.assertEqual(meta["loader"], "v2_sqlite_compiled")
            self.assertTrue(meta["source_sha256"])
            self.assertTrue(meta["generated_sha256"])

    def test_opponent_differentials(self):
        for goal, opp in (("opp_send", "send"), ("opp_negate", "negate")):
            d = diff(goal, opp)
            self.assertTrue(d["equal"], (goal, d["first_diff"]))
            self.assertGreater(d["steps_compared"], 70)
            self.assertEqual(d["digest_lua"], d["digest_v2"])
            self.assertEqual(d["v2"]["fallbacks"], [])

    def test_heatsoul_differential(self):
        d = diff("heatsoul_draw")
        self.assertTrue(d["equal"], d["first_diff"])
        self.assertGreaterEqual(d["steps_compared"], 114)
        self.assertEqual(d["digest_lua"], d["digest_v2"])


if __name__ == "__main__":
    unittest.main()
