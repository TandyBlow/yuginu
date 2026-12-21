"""Removal experiments: blocked targets, alternate routes, bounded search."""
import unittest

from experiments.circular_v2.card_data import (CIRC, SIGMA, DIA, FACT, DAL,
                                                SPLASH, HEAT, RIBO, LAP)
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.solver import solve


def _remove(card, nodes, timeout):
    spec = make_scenario(name=f"test_remove_{card}", remove=card)
    return solve(spec, "primary", max_nodes=nodes, max_depth=140,
                 timeout=timeout)


class RemovalTests(unittest.TestCase):
    def test_core_blockers_exhausted(self):
        for card in (CIRC, SIGMA):
            res = _remove(card, 200, 5.0)
            self.assertEqual(res["status"], "exhausted_no_solution")
            self.assertIsNone(res["solution"])

    def test_alternate_routes_found(self):
        for card, nodes, timeout in ((SPLASH, 100, 5.0), (HEAT, 100, 5.0),
                                     (RIBO, 500, 15.0)):
            res = _remove(card, nodes, timeout)
            self.assertEqual(res["status"], "found", card)
            self.assertIsNotNone(res["solution"])
            codes = {e["code"] for e in res["solution"]["events"]
                     if e.get("kind") == "chain_activate"}
            self.assertNotIn(card, codes)

    def test_required_target_cards_not_found_in_budget(self):
        for card in (FACT, DIA, DAL, LAP):
            res = _remove(card, 80, 3.0)
            self.assertIsNone(res["solution"])
            self.assertIn(res["status"], ("budget_exhausted",
                                          "exhausted_no_solution"))


if __name__ == "__main__":
    unittest.main()
