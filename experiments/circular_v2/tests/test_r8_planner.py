"""R8 planner A*, target enumeration, repair, chain, and tactic tests."""
import unittest

from experiments.circular_v2.r8 import core
from experiments.circular_v2.r8.executor import PlanExecutor
from experiments.circular_v2.r8.executor_select import match_chain
from experiments.circular_v2.r8.goalcheck import normalize_goal
from experiments.circular_v2.r8.planner import plan_search
from experiments.circular_v2.r8.repair import ConstraintSet, analyze_failure
from experiments.circular_v2.r8.repair import plan_with_repair
from experiments.circular_v2.r8.semantics import SemanticSource
from experiments.circular_v2.r8.tactics import extract_tactic
from experiments.circular_v2.r8.tactics_deps import remove_one, reduce_copies
from experiments.circular_v2.r8.targets import enumerate_targets


class TestR8Planner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = SemanticSource("hybrid")
        cls.spec = core.starter_spec(core.MATH_CAND, 36521307)
        cls.facts = cls.src.load_all(core.semantic_scope(cls.spec))

    @classmethod
    def tearDownClass(cls):
        cls.src.close()

    def test_astar_plan_fields_and_engine(self):
        goal = normalize_goal({"field": [85692042]})
        for algo, heur in (("greedy", "goal_count"), ("astar", "h_add")):
            res = plan_search(self.spec, goal, source=self.src,
                              facts=self.facts, algorithm=algo,
                              heuristic=heur, max_expansions=400,
                              time_limit=5.0)
            self.assertTrue(res["solved"], (algo, heur))
            st = res["stats"]
            for k in ("expansions", "generated", "stop_reason",
                      "reopened_lower_g", "stale_skipped", "best_h"):
                self.assertIn(k, st)
            ex = PlanExecutor(self.spec, res["plan"], goal, self.facts,
                              corpus=self.src.corpus, script_source="lua")
            er = ex.run()
            self.assertTrue(er["solved"], (algo, er.get("failure")))

    def test_target_enumeration_counts_and_duplicates(self):
        from collections import Counter
        mult = Counter({c: 1 for c in range(1, 16)})
        ts = enumerate_targets(mult, sizes=(1, 2, 3))
        self.assertEqual(sum(1 for t in ts if t["size"] == 1), 15)
        self.assertEqual(sum(1 for t in ts if t["size"] == 2), 105)
        self.assertEqual(sum(1 for t in ts if t["size"] == 3), 455)
        dup = enumerate_targets(Counter({1: 2, 2: 1}), sizes=(1, 2, 3))
        codes = [tuple(t["codes"]) for t in dup]
        self.assertIn((1, 1), codes)
        self.assertIn((1, 1, 2), codes)
        self.assertNotIn((2, 2), codes)

    def test_constraints_failure_and_repair_pipeline(self):
        cs = ConstraintSet()
        step = {"op": "link", "target": 1, "materials": [2, 3]}
        self.assertTrue(cs.add_block(step, "test"))
        self.assertFalse(cs.allows(dict(step)))
        self.assertFalse(cs.add_block(step, "test"))
        diag = analyze_failure(
            {"failure": {"reason": "no_matching_action_at_step",
                         "position": 2, "expected_step": step}},
            [step])
        self.assertEqual(diag["category"], "action_not_available_at_engine")
        goal = normalize_goal({"field": [85692042]})
        rr = plan_with_repair(self.spec, goal, self.src, self.facts,
                              max_expansions=400, time_limit=5.0,
                              max_repairs=1)
        self.assertTrue(rr["solved"])

    def test_chain_reorder_rejects_future_quick(self):
        facts = {1: {"effects": [{"id": "e1", "kind": "quick",
                                   "actions": ["special_summon"]}]}}
        plan = [{"op": "synchro", "target": 9, "materials": [2, 3]},
                {"op": "search", "actor": 1, "target": 5,
                 "effect_id": "e1"}]
        legal = [{"label": "chain:0:c1:d16:4:0"},
                 {"label": "no_chain"}]
        idx, st, choice = match_chain(legal, plan, 0, facts)
        self.assertIsNone(st)
        self.assertEqual(choice["label"], "no_chain")

    def test_tactic_extract_and_copy_helpers(self):
        plan = [
            {"op": "self_summon", "actor": 36521307, "target": 36521307,
             "from": "hand", "effect_id": "e1", "cost": 27182739,
             "cost_from": "LOCATION_DECK"},
            {"op": "xyz", "target": 85692042,
             "materials": [27182739, 36521307], "zone": 0},
            {"op": "search", "actor": 85692042, "target": 17946349,
             "effect_id": "e1", "cost_detach": [27182739, 36521307]},
        ]
        goal = normalize_goal({"field": [85692042]})
        tac = extract_tactic(goal, self.spec, plan, {"final": {}},
                             self.facts)
        self.assertEqual(tac["normal_summon_rights"], 0)
        self.assertTrue(tac["deck_requirements"]["cards"])
        deps = [x["code"] for x in tac["extra_requirements"]]
        self.assertIn(85692042, deps)
        v, zone = remove_one(self.spec, 36521307, "hand")
        self.assertEqual(zone, "hand")
        self.assertNotIn(36521307, v["hand"])
        r = reduce_copies(self.spec, 27182739, 0, "deck")
        self.assertIsNotNone(r)
        self.assertNotIn(27182739, r.get("deck", ()))


if __name__ == "__main__":
    unittest.main()
