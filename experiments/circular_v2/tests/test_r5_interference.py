"""Round-5 interference, replanning, public-information, and hidden-info tests."""
import unittest

from experiments.circular_v2.card_data import FILLERS
from experiments.circular_v2.native_duel import find_root
from experiments.circular_v2.r4.interference_api import visible_state
from experiments.circular_v2.r4.search import run_search
from experiments.circular_v2.r5 import (criteria, public_policy, replan, specs,
                                       windows)
from experiments.circular_v2.r5.defaults import make_cfg
from experiments.circular_v2.r5.window_apply import apply_window


class Round5InterferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = find_root()
        cls.math = specs.load_deck("原神.ydk")
        cls.ys = specs.load_deck("耀圣.ydk")
        cls.cfg = make_cfg(node_budget=30, time_budget=8.0)
        cls.spec = specs.opening_spec(cls.math, 7, opp_deck=cls.ys, opp_seed=101)
        cls.res = run_search(cls.spec, make_cfg(node_budget=40, time_budget=10.0),
                             root=cls.root)["result"]
        cls.best = criteria.best_terminal(cls.res["terminals"])
        cls.wi = windows.enumerate_windows(cls.spec, cls.best["prefix"], cls.cfg,
                                           cls.root, include_snap=True)

    def test_apply_fixed_replan_public(self):
        w = self.wi["windows"][0]
        label = w["active_choices"][0]
        res = apply_window(self.spec, self.best["prefix"], w, label, self.cfg,
                           self.root, max_outcomes=4)
        self.assertTrue(res["ok"])
        out = res["outcomes"][0]
        self.assertIn("prefix", out)
        self.assertGreater(len(out["prefix"]), w["step"])
        suffix = self.best["prefix"][w["step"] + 1:]
        fx = replan.fixed_route_continue(self.spec, out, suffix, self.cfg,
                                         self.root)
        self.assertTrue(fx["ok"])
        self.assertIn("criteria", fx)
        rp = replan.replan_after(
            out, self.spec, self.cfg, node_budget=5, time_budget=6.0,
            root=self.root,
            initial_snap=replan.root_initial(self.spec, self.cfg, self.root))
        self.assertTrue(rp["ran"])
        self.assertIn(rp["status"]["primary"],
                      ("found", "budget_exhausted", "exhausted_no_solution",
                       "unsupported", "engine_error"))
        vis = visible_state(w["snapshot_before"], viewer=1)
        self.assertEqual(vis["zones"]["0"]["hand"], [])
        self.assertEqual(vis["opponent_hand_count"],
                         len(w["snapshot_before"]["zones"]["0"]["hand"]))
        self.assertTrue(public_policy.window_trigger(
            {"chain": [[123, 0]], "turn_player": 0, "step": 1}, "first_own_chain"))
        self.assertFalse(public_policy.window_trigger(
            {"chain": [[123, 1]], "turn_player": 1, "step": 1}, "first_own_chain"))

    def test_hidden_public_features_equal(self):
        h1 = [36521307, 14558127, 23434538, 59438930, 94145021]
        h2 = [36521307, 14558127, 23434538, 59438930, 10045474]
        opp = [59438930] + list(FILLERS[:4])
        s1 = specs.hand_spec(self.math, h1, seed=7001, opp_deck=self.ys,
                             opp_hand=opp)
        s2 = specs.hand_spec(self.math, h2, seed=7002, opp_deck=self.ys,
                             opp_hand=opp)
        sn1 = replan.root_initial(s1, self.cfg, self.root)
        sn2 = replan.root_initial(s2, self.cfg, self.root)
        f1 = public_policy.public_features(sn1, viewer=1)
        f2 = public_policy.public_features(sn2, viewer=1)
        self.assertEqual(f1, f2)
        self.assertEqual(f1["hidden"], [])


if __name__ == "__main__":
    unittest.main()
