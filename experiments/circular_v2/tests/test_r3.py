"""Round-3 card-advantage, interference, math-model, and blocking tests."""
import unittest

from experiments.circular_v2.card_data import CIRC, SIGMA
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.r3.card_advantage import visible_ca, is_stable
from experiments.circular_v2.r3.accounting import run_accounting
from experiments.circular_v2.r3.interference import run_interference
from experiments.circular_v2.r3.math_model import (
    fixed_sequence, replan, both_choose,
)
from experiments.circular_v2.r3.shapley import shapley, pairwise_interactions
from experiments.circular_v2.r3.search_r3 import run_search
from experiments.circular_v2.r3.nine_blocks import with_block
from experiments.circular_v2.r3.horizon import root_horizon_summary


class Round3Tests(unittest.TestCase):
    def test_visible_ca_includes_fzone_and_excludes_grave_extra(self):
        snap = {"zones": {
            "0": {"hand": [{}, {}], "mzone": [{}], "szone": [], "fzone": [{}],
                  "grave": [{}, {}, {}], "extra": [{}, {}]},
            "1": {"hand": [{}], "mzone": [{}], "szone": [{}], "fzone": [],
                  "grave": [], "extra": []},
        }}
        ca = visible_ca(snap)
        self.assertEqual(ca["value"], 2 + 1 + 1 - 1 - 1 - 1)
        self.assertEqual(ca["self_field"], 2)
        self.assertEqual(ca["opp_field"], 2)
        self.assertTrue(is_stable({"name": "SELECT_IDLECMD"}, ()))
        self.assertFalse(is_stable({"name": "SELECT_CHAIN"}, (1,)))
        self.assertTrue(is_stable({"name": "SELECT_CHAIN"}, ()))

    def test_accounting_engine_values(self):
        r = run_accounting()
        self.assertEqual(r["pot_of_greed"]["initial_ca"]["value"], 1)
        self.assertEqual(r["pot_of_greed"]["target"]["ca"]["value"], 2)
        self.assertEqual(r["harpies_destroy_two"]["target"]["ca"]["value"], 0)
        self.assertEqual(r["cyber_dragon_from_hand"]["target"]["ca"]["value"], 0)
        self.assertEqual(r["call_of_the_haunted_from_grave"]["target"]["ca"]["value"], 2)
        self.assertEqual(r["stratos_search"]["target"]["ca"]["value"], 2)
        self.assertEqual(r["emergency_teleport"]["final_ca"]["value"], 0)
        self.assertEqual(r["xyz_two_to_one"]["target"]["ca"]["value"], 1)
        self.assertEqual(r["xyz_three_to_one"]["target"]["ca"]["value"], 1)
        self.assertEqual(r["scapegoat_tokens"]["target"]["ca"]["value"], 4)
        self.assertEqual(r["mind_control_steal"]["target"]["ca"]["value"], 1)
        self.assertEqual(r["mind_control_steal"]["final_ca"]["value"], -1)
        self.assertEqual(r["tour_guide_deck_ss"]["target"]["ca"]["value"], 2)
        self.assertEqual(r["card_trooper_mill"]["target"]["ca"]["value"], 1)

    def test_interference_real_engine(self):
        r = run_interference()
        d = r["differences"]
        self.assertEqual(d["pot_number38"], 2)
        self.assertEqual(d["baronne_stratos"], 2)
        self.assertEqual(d["baronne_ash"], 2)
        self.assertEqual(d["solemn_cyber"], 0)
        self.assertEqual(d["raigeki_sangan"], -1)
        self.assertEqual(d["diameter_granted_negate"], 2)
        joint = r["cases"]["three_negates_joint"]
        self.assertEqual([joint[str(k)]["target_ca"] for k in range(4)],
                         [-3, -2, -1, 0])
        self.assertEqual([joint[str(k)]["target_lp"][0] for k in range(4)],
                         [8000, 4000, 2000, 1000])

    def test_math_model_joint_values(self):
        t3 = ["draw2"] * 3
        self.assertEqual([fixed_sequence(t3, k) for k in range(4)],
                         [-6, -4, -2, 0])
        self.assertEqual([fixed_sequence(t3, k, initial=(0, 3),
                                         field_break=True) for k in range(4)],
                         [-3, -2, -1, 0])
        self.assertEqual([replan(["combo2"], k) for k in range(3)],
                         [-4, -1, -1])
        self.assertEqual([both_choose(t3, k, my_draws=1, rounds=4,
                                      initial=(1, 0)) for k in range(4)],
                         [-4, -2, -1, -1])

    def test_shapley_toy(self):
        players = ["a", "b"]
        vals = {frozenset(): 0, frozenset({"a"}): 1,
                frozenset({"b"}): 2, frozenset({"a", "b"}): 4}
        sh = shapley(vals, players)
        self.assertAlmostEqual(sh["a"], 1.5)
        self.assertAlmostEqual(sh["b"], 2.5)
        inter = pairwise_interactions(vals, players)
        self.assertEqual(inter["a|b"]["interaction"], 1)

    def test_block_circular_activation(self):
        spec = make_scenario()
        spec.update({"hand": [CIRC], "deck": [SIGMA],
                     "extra": [], "turn_limit": 1})
        base = run_search(spec, budget=80, timeout=30, order="default")
        blocked_spec = with_block(spec, "circular_activate")
        blocked = run_search(blocked_spec, budget=80, timeout=30, order="default")
        def acts(out):
            return {a[0] for r in out["summary"]["terminals"]
                    for a in (r["features"].get("activated") or ())}
        self.assertIn(CIRC, acts(base))
        self.assertNotIn(CIRC, acts(blocked))
        self.assertLess(blocked["summary"]["ca_hook"]["stable_peak"],
                        base["summary"]["ca_hook"]["stable_peak"])

    def test_root_horizon_lower_bound_label(self):
        hook = {"stable_by_rank": {"1": {"max": 4}, "3": {"max": 5}}}
        out = root_horizon_summary(hook, {"value": 3}, budget_hit=True)
        self.assertEqual(out["own_mp_end"]["P_T"], 1)
        self.assertEqual(out["opp_mp_end"]["P_T"], 2)
        self.assertTrue(out["own_mp_end"]["discovered_lower_bound"])
        exact = root_horizon_summary(hook, {"value": 3}, budget_hit=False)
        self.assertFalse(exact["own_mp_end"]["discovered_lower_bound"])


if __name__ == "__main__":
    unittest.main()
