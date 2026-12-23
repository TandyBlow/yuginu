"""R10 goal implication, probability algebra, dedupe, and monotonicity."""
import unittest

from experiments.circular_v2.r9 import probability as r9_prob
from experiments.circular_v2.r10 import (goal_model, probability_r10,
                                            routes as routes_lib)


def _route(rid, hand_min, state_goal, extra_min=None, generic=None):
    return {
        "route_id": rid, "tactic_ids": [rid],
        "hand_min": dict(hand_min), "deck_min": {},
        "extra_min": dict(extra_min or {}), "generic": list(generic or []),
        "states": [goal_model.state_from_goal(state_goal)],
    }


A = {"field": [1, 2], "faceup_szone": [3]}
B = {"field": [1, 2]}
C = {"field": [1]}
D = {"field": [2]}
GOALS = {"A": A, "B": B, "C": C, "D": D}
DECK = {1: 3, 2: 3, 3: 3, 4: 3, 5: 28}


def _routes():
    return [
        _route("rA", {1: 1}, A),
        _route("rB", {2: 1}, B),
        _route("rC", {3: 1}, C),
        _route("rD", {4: 1}, D),
    ]


class TestR10GoalsAndProbability(unittest.TestCase):
    def test_goal_implication_structure(self):
        for a, b in [("A", "B"), ("A", "C"), ("A", "D"),
                     ("B", "C"), ("B", "D")]:
            self.assertTrue(goal_model.goal_implies(GOALS[a], GOALS[b]))
        self.assertFalse(goal_model.goal_implies(C, B))
        self.assertFalse(goal_model.goal_implies(B, A))
        self.assertTrue(goal_model.goals_equivalent(
            {"field": [1], "all_of": [{"hand_count_min": 1}]},
            {"field": [1], "hand_count_min": 1}))

    def test_state_conditions_and_bounds(self):
        st = goal_model.state_from_final({
            "field": [{"code": 1, "overlays": [7]}],
            "szone": [{"code": 2, "position": 1},
                      {"code": 3, "position": 8}],
            "hand": [4, 4], "grave": [5], "normal_used": True,
        })
        g = {"field": [1], "faceup_szone": [2], "set_szone": [3],
             "hand": [4, 4], "grave": [5], "overlays": [7],
             "normal_used": True,
             "counts": {"field": {"min": 1}, "hand": {"max": 2},
                        "total": {"min": 5}}}
        self.assertTrue(goal_model.state_satisfies(st, g))
        self.assertFalse(goal_model.state_satisfies(
            st, dict(g, normal_used=False)))
        self.assertFalse(goal_model.state_satisfies(
            st, dict(g, counts={"field": {"max": 0}})))

    def test_implication_and_probability_inequalities(self):
        routes = _routes()
        cov = probability_r10.coverage_per_goal(routes, GOALS, DECK)
        self.assertEqual(cov["A"]["coverage"]["numerator"],
                         cov["A"]["coverage"]["numerator"])
        self.assertLessEqual(cov["A"]["coverage"]["numerator"],
                             cov["B"]["coverage"]["numerator"])
        self.assertLessEqual(cov["B"]["coverage"]["numerator"],
                             cov["C"]["coverage"]["numerator"])
        self.assertLessEqual(cov["B"]["coverage"]["numerator"],
                             cov["D"]["coverage"]["numerator"])
        self.assertEqual(probability_r10.implication_violations(
            routes, GOALS, DECK), [])
        checks = probability_r10.composite_checks(routes, GOALS, DECK)
        self.assertEqual(checks["violations"], [])
        for p in checks["pairs"]:
            self.assertLessEqual(p["and"], min(p["pa"], p["pb"]))
            self.assertGreaterEqual(p["or"], max(p["pa"], p["pb"]))
            self.assertLessEqual(p["or"], p["pa"] + p["pb"])
        # OR bound: union probability <= sum of individual probabilities.
        union_cov, _ = probability_r10.prob_any_goals(
            routes, [C, D], DECK)
        pc = cov["C"]["coverage"]["numerator"]
        pd = cov["D"]["coverage"]["numerator"]
        self.assertLessEqual(union_cov["numerator"], pc + pd)

    def test_duplicate_and_alias_routes_do_not_double_count(self):
        r = _route("r1", {1: 1}, A)
        dup = dict(r, route_id="alias", tactic_ids=["alias"])
        c1 = r9_prob.coverage([r], DECK)
        c2 = r9_prob.coverage([r, dup], DECK)
        c3 = probability_r10.coverage_routes_union([[r], [dup]], DECK)
        self.assertEqual(c1["numerator"], c2["numerator"])
        self.assertEqual(c1["numerator"], c3["numerator"])
        self.assertEqual(routes_lib.route_signature(r),
                         routes_lib.route_signature(dup))

    def test_route_addition_and_deletion_monotonicity(self):
        routes = _routes()
        pairs = [(routes[:1], routes[:2]), (routes[:2], routes[:3]),
                 (routes[:3], routes[:4])]
        for small, big in pairs:
            self.assertLessEqual(r9_prob.coverage(small, DECK)["numerator"],
                                 r9_prob.coverage(big, DECK)["numerator"])
        # Weakening a target (A -> B -> C) never decreases coverage.
        for strong, weak in [(A, B), (B, C), (B, D)]:
            ps = probability_r10.coverage_for_goal(
                routes, strong, DECK)[0]["numerator"]
            pw = probability_r10.coverage_for_goal(
                routes, weak, DECK)[0]["numerator"]
            self.assertLessEqual(ps, pw)

    def test_extra_filter_and_embeddable_validation(self):
        r = _route("rx", {1: 1}, A, extra_min={99: 1})
        self.assertEqual(len(routes_lib.filter_routes_for_extra(
            [r], [1, 2, 3])), 0)
        self.assertEqual(len(routes_lib.filter_routes_for_extra(
            [r], [99])), 1)
        bad = _route("bad", {1: 2}, A)
        bad["deck_min"] = {1: 2}
        res = routes_lib.route_embeddable(bad, [1, 2, 3], max_copies=3)
        self.assertFalse(res["ok"])
        self.assertIn("copy_limit:1", res["reasons"])
        good = _route("good", {1: 1}, A)
        self.assertTrue(routes_lib.route_embeddable(
            good, [1, 2, 3], extra_counts={}, max_copies=3)["ok"])

    def test_bruteforce_crosscheck(self):
        deck = {1: 3, 2: 2, 3: 5}
        routes = [{"hand_min": {1: 1}, "deck_min": {2: 1},
                   "generic": []},
                  {"hand_min": {}, "deck_min": {},
                   "generic": [{"eligible": [1, 2]}]}]
        bf = r9_prob.brute_force_coverage(routes, deck)
        got = r9_prob.coverage(routes, deck)
        self.assertEqual(tuple(bf), (got["numerator"], got["denominator"]))


if __name__ == "__main__":
    unittest.main()
