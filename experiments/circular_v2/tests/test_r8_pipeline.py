"""R8 isolation, provenance, acceptance checks, extension, migration tests."""
import shutil
import tempfile
import unittest
from pathlib import Path

from experiments.circular_v2.r8 import core
from experiments.circular_v2.r8.acceptance import case_condition_check
from experiments.circular_v2.r8.goalcheck import normalize_goal
from experiments.circular_v2.r8.isolation import isolation_report
from experiments.circular_v2.r8.migration import (extract_route_templates,
                                                   make_variants,
                                                   pick_template,
                                                   template_applicability)
from experiments.circular_v2.r8.migration_exec import replay_abstract_plan
from experiments.circular_v2.r8.planner import plan_search
from experiments.circular_v2.r8.provenance import freeze, verify
from experiments.circular_v2.r8.semantics import SemanticSource
from experiments.circular_v2.r8.targets import extension_resources
from experiments.circular_v2.r8.executor import PlanExecutor

FORBIDDEN_CODES = (
    36521307, 27182739, 17946349, 87804365, 85692042, 59859086, 61245672,
    24842059, 88021907, 13597785, 59581480, 56651978, 64491754, 97556336,
    70488851, 25661743, 84815190, 50954680, 24092792, 79606837, 33158448,
)


class TestR8Isolation(unittest.TestCase):
    def test_generic_search_isolated_from_acceptance_and_cards(self):
        rep = isolation_report(FORBIDDEN_CODES)
        self.assertTrue(rep["isolated"], rep)
        self.assertEqual(rep["acceptance_reads"], [])
        self.assertEqual(rep["card_code_hits"], [])
        self.assertEqual(rep["cjk_name_hits"], [])

    def test_snapshot_condition_check(self):
        snap = {"zones": {"0": {
            "mzone": [{"code": 88021907, "sequence": 0,
                       "position": 1,
                       "overlays": [{"code": 17946349}]}],
            "szone": [{"code": 24092792, "sequence": 0, "position": 5}],
            "hand": [{"code": 56651978}], "grave": [], "removed": [],
            "extra": []}},
            "normal_summon_activity": [1, 0]}
        cond = {"field": [88021907], "overlays_contains": [17946349],
                "faceup_szone": [24092792],
                "hand": [56651978], "normal_used": True}
        chk = case_condition_check(cond, snap)
        self.assertTrue(chk["satisfied"], chk)
        self.assertEqual(chk["missing"], [])
        bad = case_condition_check({"field": [84815190]}, snap)
        self.assertFalse(bad["satisfied"])

    def test_freeze_and_verify_detects_no_change(self):
        spec = core.starter_spec(core.MATH_CAND, 36521307)
        out_sub = "r8_test_freeze_tmp"
        try:
            rec = freeze(out_sub, spec, {"algorithm": "greedy"})
            v = verify(rec["path"])
            self.assertTrue(v["ok"], v)
            path = Path(rec["path"])
            self.assertTrue(path.exists())
        finally:
            root = core.R8_DIR / out_sub
            if root.exists():
                shutil.rmtree(root)


class TestR8Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = SemanticSource("hybrid")
        cls.spec = core.starter_spec(core.MATH_CAND, 36521307)
        cls.facts = cls.src.load_all(core.semantic_scope(cls.spec))
        cls.elf_spec = core.starter_spec(core.ELF_CAND, 13597785)
        cls.elf_facts = cls.src.load_all(
            core.semantic_scope(cls.elf_spec))

    @classmethod
    def tearDownClass(cls):
        cls.src.close()

    def test_extension_resources_from_semantics(self):
        ext = extension_resources(
            self.elf_facts, core.semantic_scope(self.elf_spec))
        self.assertIn(24092792, ext["faceup_szone_candidates"])
        self.assertIn(64491754, ext["faceup_szone_candidates"])
        self.assertIn(13597785, ext["hand_keep_candidates"])
        self.assertIn(56651978, ext["hand_keep_candidates"])

    def test_migration_variants_and_template_reuse(self):
        route_goal = normalize_goal({"field": [85692042]})
        res = plan_search(self.spec, route_goal, source=self.src,
                          facts=self.facts, algorithm="greedy",
                          heuristic="goal_count", max_expansions=400,
                          time_limit=5.0)
        self.assertTrue(res["solved"])
        ex = PlanExecutor(self.spec, res["plan"], route_goal, self.facts,
                          corpus=self.src.corpus, script_source="lua")
        er = ex.run()
        self.assertTrue(er["solved"])
        replay = replay_abstract_plan(
            self.spec, res["plan"], route_goal, self.facts, self.src)
        self.assertTrue(replay["solved"])
        tpl_data = extract_route_templates(
            self.spec, er["entries"], self.facts, self.src, lengths=(1,))
        self.assertIn("templates", tpl_data)
        self.assertGreaterEqual(len(tpl_data["templates"]), 1)
        tpl = pick_template(tpl_data, self.spec, route_goal)
        self.assertIsNotNone(tpl)
        app = template_applicability(tpl, self.spec)
        self.assertTrue(app["applicable"], app)
        tactic = {"deck_requirements": {
            "cards": [{"code": 27182739}]}}
        variants = make_variants(self.spec, tactic)
        names = {v[0] for v in variants}
        self.assertIn("reversed_deck_order", names)
        self.assertIn("center_occupied", names)
        self.assertTrue(any(n.startswith("deck_27182739_copies_")
                            for n in names))


if __name__ == "__main__":
    unittest.main()
