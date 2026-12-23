import unittest

from experiments.circular_v2.r10.deck_constraints import DeckConstraints
from experiments.circular_v2.r10.optimizer_r10 import (
    optimize, optimize_exhaustive, optimize_hill_climb)


def _route(hand_min=None, deck_min=None, generic=None):
    return {"hand_min": hand_min or {}, "deck_min": deck_min or {},
            "generic": generic or []}


class TestDeckConstraints(unittest.TestCase):
    def test_basic_and_bounds(self):
        dc = DeckConstraints(main_size=6, max_copies=2,
                             fixed_cards={1: 2},
                             allowed_pool=[2, 3, 4, 5],
                             forbidden_cards=[5],
                             banlist={4: 1})
        self.assertTrue(dc.feasible)
        self.assertEqual(dc.bounds[2], (0, 2))
        self.assertEqual(dc.bounds[4], (0, 1))
        self.assertNotIn(5, dc.variable_codes)
        decks = dc.feasible_decks()
        self.assertTrue(all(sum(d.values()) == 6 for d in decks))
        self.assertTrue(all(d.get(2, 0) <= 2 and d.get(4, 0) <= 1
                            for d in decks))
        self.assertTrue(dc.count_size() > 0)

    def test_per_card_min_max_and_banlist(self):
        dc = DeckConstraints(main_size=5, max_copies=3,
                             allowed_pool=[1, 2, 3],
                             card_bounds={1: {"min": 1, "max": 2},
                                          2: {"max": 1}},
                             min_copies={3: 1}, banlist={2: 0})
        self.assertEqual(dc.bounds[1], (1, 2))
        self.assertNotIn(2, dc.bounds)
        self.assertEqual(dc.bounds[3], (1, 3))
        self.assertNotIn(2, dc.variable_codes)
        for vc in dc.enumerate_variable_counts():
            d = dc.deck_counts(vc)
            self.assertEqual(sum(d.values()), 5)
            self.assertGreaterEqual(d.get(1, 0), 1)
            self.assertLessEqual(d.get(1, 0), 2)
            self.assertNotIn(2, d)

    def test_fixed_forbidden_raises(self):
        with self.assertRaises(ValueError):
            DeckConstraints(main_size=5, fixed_cards={1: 1},
                            allowed_pool=[2], forbidden_cards=[1])

    def test_infeasible_flag(self):
        dc = DeckConstraints(main_size=5, max_copies=2,
                             allowed_pool=[1, 2])
        self.assertFalse(dc.feasible)
        with self.assertRaises(ValueError):
            optimize_exhaustive([], dc)

    def test_write_ydk(self):
        import tempfile
        from pathlib import Path
        dc = DeckConstraints(main_size=5, max_copies=1,
                             allowed_pool=[1, 2, 3, 4, 5],
                             extra_cards=[9, 10])
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "d.ydk"
            dc.write_ydk(p, {1: 1, 2: 1, 3: 1, 4: 1, 5: 1})
            text = p.read_text(encoding="utf-8")
        self.assertIn("#main", text)
        self.assertIn("#extra", text)
        self.assertIn("9", text)


class TestMonotonicity(unittest.TestCase):
    def _run(self, dc, routes):
        return optimize_exhaustive(routes, dc, top_k=1)

    def test_copy_limit_inclusion_and_value_monotone(self):
        routes = [
            _route({1: 1, 2: 1}),
            _route({3: 1}),
            _route({4: 1, 5: 1, 6: 1}),
            _route({7: 1, 1: 1}),
            _route(generic=[{"eligible": [1, 2, 3, 4, 5, 6, 7]}]),
            _route({2: 2}),
            _route({3: 2}),
            _route({1: 2, 2: 1}),
        ]
        pool = [1, 2, 3, 4, 5, 6, 7]
        dcs = [DeckConstraints(main_size=6, max_copies=m,
                               allowed_pool=pool) for m in (1, 2, 3)]
        sets = [set(tuple(sorted(d.items())) for d in dc.feasible_decks())
                for dc in dcs]
        self.assertTrue(sets[0] <= sets[1] <= sets[2])
        res = [self._run(dc, routes) for dc in dcs]
        vals = [r["best"]["primary"] for r in res]
        self.assertEqual(res[0]["candidate_count"], len(sets[0]))
        self.assertLessEqual(vals[0], vals[1])
        self.assertLessEqual(vals[1], vals[2])
        self.assertTrue(vals[0] > 0)

    def test_allowed_pool_inclusion_monotone(self):
        routes = [_route({1: 1, 8: 1}), _route({2: 1, 3: 1}),
                  _route({8: 2})]
        base = [1, 2, 3, 4, 5, 6]
        d1 = DeckConstraints(main_size=6, max_copies=2, allowed_pool=base)
        d2 = DeckConstraints(main_size=6, max_copies=2,
                             allowed_pool=base + [8])
        r1 = optimize_exhaustive(routes, d1, top_k=1)
        r2 = optimize_exhaustive(routes, d2, top_k=1)
        self.assertLessEqual(r1["best"]["primary"], r2["best"]["primary"])

    def test_single_copy_40_distinct_toy(self):
        dc = DeckConstraints(main_size=6, max_copies=1,
                             allowed_pool=list(range(1, 9)))
        self.assertEqual(dc.count_size(), 28)
        routes = [_route({1: 1, 2: 1}), _route({3: 1, 4: 1})]
        res = optimize_exhaustive(routes, dc, top_k=5)
        self.assertEqual(res["candidate_count"], 28)
        self.assertEqual(len(res["top"]), 5)
        self.assertGreater(res["best"]["primary"], 0)

    def test_hill_climb_matches_exhaustive_best(self):
        routes = [_route({1: 1, 2: 1}), _route({3: 1, 4: 1}),
                  _route({1: 1, 3: 1})]
        dc = DeckConstraints(main_size=5, max_copies=2,
                             allowed_pool=[1, 2, 3, 4, 5])
        ex = optimize_exhaustive(routes, dc, top_k=1)
        start = {1: 1, 2: 1, 3: 1, 4: 1, 5: 1}
        hc = optimize_hill_climb(routes, dc, start_vc=start)
        self.assertEqual(hc["primary"], ex["best"]["primary"])

    def test_dispatch_auto(self):
        routes = [_route({1: 1})]
        dc = DeckConstraints(main_size=5, max_copies=1,
                             allowed_pool=[1, 2, 3, 4, 5])
        res = optimize(routes, dc, mode="auto")
        self.assertEqual(res["mode"], "exhaustive")


if __name__ == "__main__":
    unittest.main()
