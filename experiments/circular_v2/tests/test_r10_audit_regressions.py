import unittest

from experiments.circular_v2.r10 import (
    deadcard_core as DC, exchange_core as XC, loader, metrics,
    probability_r10, routes as R)
from experiments.circular_v2.r9 import deck_config, probability


class TestR10AuditRegressions(unittest.TestCase):
    def test_corrected_r9_goal_containment_and_probability(self):
        world = loader.load_world(apply_semantics=True, include_r10=False)
        decks = loader.r9_decks()
        deck = decks["program_r9"]
        extra = world["extra"]
        names = ("full", "pair", "hana", "crystal")
        cov = {}
        for n in names:
            rs = R.routes_for_goal(world["routes"], world["goals"][n],
                                   extra_codes=extra)
            cov[n] = probability.coverage(rs, deck)["numerator"]
        self.assertLessEqual(cov["full"], cov["pair"])
        self.assertLessEqual(cov["full"], cov["hana"])
        self.assertLessEqual(cov["full"], cov["crystal"])

    def test_r9_original_missing_extra_route(self):
        world = loader.load_world(apply_semantics=True, include_r10=False)
        decks = loader.r9_decks()
        goal = world["goals"]["t0015_s1_5559570"]
        rs = R.routes_for_goal(world["routes"], goal,
                               extra_codes=world["original_extra"])
        self.assertEqual(len(rs), 0)
        rs2 = R.routes_for_goal(world["routes"], goal,
                                extra_codes=world["extra"])
        self.assertGreater(len(rs2), 0)

    def test_duplicate_and_direct_starter_metrics(self):
        d1 = {1: 1, 2: 1, 3: 1, 4: 1, 5: 1}
        d2 = {1: 3, 2: 2}
        self.assertEqual(metrics.duplicate_draw_probability(d1)["numerator"], 0)
        self.assertEqual(metrics.duplicate_draw_probability(d2)["probability"], 1.0)
        self.assertEqual(metrics.direct_starter_probability(d1, [1])["probability"], 1.0)
        self.assertEqual(metrics.direct_starter_probability(d2, [3])["probability"], 0.0)

    def test_deadcard_modes(self):
        r = {"hand_min": {1: 1}, "deck_min": {2: 1},
             "generic": [{"eligible": [4, 5]}], "sources": []}
        comps = DC.compile_roles([r])
        hand, remain = {1: 1, 5: 1}, {2: 1}
        self.assertTrue(DC.mode_ok(comps, [0], hand, remain, 1, "A"))
        self.assertFalse(DC.mode_ok(comps, [0], hand, remain, 1, "D"))
        self.assertFalse(DC.mode_ok(comps, [0], hand, remain, 5, "C"))

    def test_exchange_helpers(self):
        deck = {1: 3, 2: 2, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1}
        out = XC.swap(deck, 9, 1)
        self.assertEqual(sum(out.values()), sum(deck.values()))
        self.assertEqual(out[1], 2)
        ref, rel = XC.build_ref(deck, 1, 1)
        self.assertEqual(ref[1], 1)
        self.assertEqual(sum(ref.values()), sum(deck.values()))
        self.assertTrue(rel)


if __name__ == "__main__":
    unittest.main()
