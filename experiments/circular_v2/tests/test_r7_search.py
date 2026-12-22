"""Tests for R7 generic planning, plan-guided search, auto targets, V2."""
import unittest

from experiments.circular_v2.r7.auto_targets import generate_auto_targets
from experiments.circular_v2.r7.core import ELF_CAND, lucina_spec
from experiments.circular_v2.r7.experiment_a import run_a_generic_subgoals
from experiments.circular_v2.r7.experiment_b import run_b_plan
from experiments.circular_v2.r7.experiment_perf import run_v2_pair
from experiments.circular_v2.r7.search_goals import B_ENDBOARD_GOAL
from experiments.circular_v2.r7.semantics import SemanticIndex
from experiments.circular_v2.r7.symbolic_planner import plan_goal


class TestR7Search(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = lucina_spec(ELF_CAND)
        cls.idx = SemanticIndex()
        cls.auto = generate_auto_targets(cls.spec, index=cls.idx)
        cls.plan = plan_goal(cls.spec, B_ENDBOARD_GOAL, index=cls.idx,
                             max_expansions=30000, time_limit=20.0)
        cls.b = run_b_plan(cls.spec, node_budget=300, time_budget=30.0,
                           index=cls.idx)
        cls.v2 = run_v2_pair(cls.spec, node_budget=100, time_budget=10.0,
                             index=cls.idx)

    @classmethod
    def tearDownClass(cls):
        cls.idx.close()

    def test_symbolic_plan_finds_goal(self):
        self.assertTrue(self.plan["found"])
        self.assertTrue(self.plan["plan"])
        self.assertLessEqual(len(self.plan["plan"]), 30)
        self.assertEqual(self.plan["goal_left"], [])
        ops = {st.get("op") for st in self.plan["plan"]}
        self.assertIn("synchro", ops)
        self.assertTrue({"self_special", "normal_summon", "search",
                         "place_zone", "special_summon"} & ops)

    def test_plan_guided_search_reaches_specified_endboard(self):
        self.assertTrue(self.b["found"])
        self.assertLessEqual(self.b["goal_hit"]["node_index"], 300)
        self.assertGreater(self.b["goal_hit"]["prefix_len"], 20)
        self.assertTrue(all(
            name in self.b["milestones"]["first"]
            for name in ("crystal_wing", "baronne", "both", "full_endboard")))
        self.assertEqual(self.b["milestones"]["missing"], [])
        self.assertEqual(self.b["stats"]["pruned_duplicate_states"], 0)
        self.assertGreater(self.b["stats"]["python_peak_kb"], 0)
        self.assertTrue(self.b["planning"]["plan_found"])

    def test_v2_and_lua_agree_on_plan_guided_goal(self):
        for src in ("lua", "v2"):
            self.assertTrue(self.v2[src]["found"], src)
            self.assertEqual(self.v2[src]["goal_hit"]["node_index"], 59)
        self.assertIsNone(self.v2["lua"]["stats"]["script_fallbacks"])

    def test_auto_targets_are_generic_and_generic_subgoal_finds(self):
        self.assertEqual(len(self.auto["extra_targets"]), 15)
        self.assertGreaterEqual(len(self.auto["reachable_extras"]), 10)
        self.assertTrue(self.auto["pairs"])
        self.assertTrue(self.auto["effect_graph_edges"])
        self.assertTrue(self.auto["mutual_resource_support"])
        self.assertTrue(self.auto["subgoals"])
        res = run_a_generic_subgoals(
            self.spec, count=2, node_budget=60, time_budget=10.0,
            auto=self.auto, index=self.idx)
        self.assertTrue(any(r["plan_found"] for r in res["rows"]))
        self.assertTrue(any(r["search_found"] for r in res["rows"]))


if __name__ == "__main__":
    unittest.main()
