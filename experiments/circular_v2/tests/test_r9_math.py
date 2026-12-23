"""R9 exact probability, route constraint, and validation helper tests."""
import unittest
from collections import Counter

from experiments.circular_v2.r9 import probability, validation


class TestR9Probability(unittest.TestCase):
    def test_generating_function_matches_bruteforce(self):
        deck = {1: 3, 2: 2, 3: 5}
        routes = [{"hand_min": {1: 1}, "deck_min": {2: 1}, "generic": []}]
        bf = probability.brute_force_coverage(routes, deck)
        got = probability.coverage(routes, deck)
        self.assertEqual(tuple(bf), (got["numerator"], got["denominator"]))
        self.assertEqual(got["denominator"], 252)

    def test_union_not_summed_and_generic_matching(self):
        deck = {1: 3, 2: 2, 3: 5}
        routes = [
            {"hand_min": {1: 1}, "deck_min": {}, "generic": []},
            {"hand_min": {}, "generic": [{"eligible": [1, 2]}]},
        ]
        bf = probability.brute_force_coverage(routes, deck)
        got = probability.coverage(routes, deck)
        self.assertEqual(tuple(bf), (got["numerator"], got["denominator"]))
        single = probability.coverage([routes[0]], deck)
        self.assertLessEqual(got["numerator"],
                             single["numerator"] +
                             probability.coverage([routes[1]], deck)["numerator"])

    def test_missing_required_code_is_zero(self):
        deck = {1: 3, 2: 37}
        route = {"hand_min": {99: 1}, "deck_min": {}, "generic": []}
        got = probability.coverage([route], deck)
        self.assertEqual(got["numerator"], 0)

    def test_40_card_integer_counts(self):
        deck = {1: 3, 2: 3, 3: 34}
        route = {"hand_min": {1: 1}, "deck_min": {2: 1}, "generic": []}
        got = probability.coverage([route], deck)
        self.assertEqual(got["denominator"], 658008)
        self.assertTrue(0 < got["numerator"] < got["denominator"])

    def test_generic_assignment_and_plan_instantiation(self):
        route = {"hand_min": {1: 1},
                 "generic": [{"step": 0, "eligible": [1, 2, 3]}]}
        hand = Counter({1: 1, 2: 1})
        self.assertIsNotNone(validation.generic_assignment(route, hand))
        self.assertIsNone(validation.generic_assignment(
            {"hand_min": {1: 1}, "generic": [{"step": 0, "eligible": [2]}]},
            Counter({1: 1})))
        tac = {"symbolic_actions": [{"op": "special_summon", "cost": 2}]}
        plan = validation.instantiate_plan(tac, [(0, 2)])
        self.assertEqual(plan[0]["cost"], 2)


if __name__ == "__main__":
    unittest.main()
