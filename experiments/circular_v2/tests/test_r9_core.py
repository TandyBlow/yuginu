"""R9 P0 regression tests: strict fillers, audit, corrected acceptance."""
import unittest

from experiments.circular_v2.card_data import FILLERS
from experiments.circular_v2.r8 import core
from experiments.circular_v2.r8.acceptance import load_cases
from experiments.circular_v2.r9 import (acceptance_corrected, constraints,
                                        patches, specs)


class TestR9P0(unittest.TestCase):
    def test_strict_spec_fillers_forbidden_all_roles(self):
        sp = specs.strict_hand_spec(core.ELF_CAND, [13597785], seed=7)
        self.assertTrue(specs.is_strict_filler_spec(sp))
        self.assertFalse(sp.get("forbidden_action_only"))
        self.assertTrue(set(int(x) for x in FILLERS) <=
                        set(int(x) for x in sp.get("forbidden", ())))
        pool = constraints._pool_codes(sp)
        self.assertFalse(set(pool) & set(int(x) for x in FILLERS))

    def test_declared_hand_mismatch_raises(self):
        sp = specs.strict_hand_spec(core.ELF_CAND, [13597785], seed=7)
        wrong = list(sp["hand"])
        wrong[0] = int(FILLERS[-1]) if wrong[0] != int(FILLERS[-1]) else 14558127
        if sorted(wrong) == sorted(sp["hand"]):
            wrong = wrong[:-1] + [14558127]
        with self.assertRaises(ValueError):
            specs.audit_spec(sp, wrong)
        with self.assertRaises(ValueError):
            specs.audit_spec(sp, list(sp["hand"]) + [0])

    def test_arbitrary_cost_experiment_has_separate_config_hash(self):
        sp = specs.strict_hand_spec(core.ELF_CAND, [64491754], seed=7)
        a = specs.audit_spec(sp, sp["hand"],
                             cfg={"allow_generic_cost": False, "seed": 7})
        b = specs.audit_spec(sp, sp["hand"],
                             cfg={"allow_generic_cost": True, "seed": 7})
        self.assertNotEqual(a["config_hash"], b["config_hash"])
        self.assertIsNotNone(a.get("deck_hash"))

    def test_self_summon_event_added_and_attr_filter_enriched(self):
        ev = patches.events_after({}, {}, {"op": "self_summon",
                                            "target": 56651978})
        self.assertIn(("EVENT_SPSUMMON_SUCCESS", 56651978), ev)
        class Src:
            def raw_lua(self, cid):
                return "c:GetOriginalAttribute()&attr==0"
        fact = {"effects": [{"selection": {"filter": {"setcards": [472]}}}]}
        patches.enrich_fact(Src(), 24092792, fact)
        self.assertTrue(fact["effects"][0]["selection"]["filter"]
                        ["attribute_diff"])

    def test_corrected_acceptance_per_target_starter_and_condition(self):
        cases = load_cases()
        targets = acceptance_corrected.all_targets(cases)
        self.assertEqual(len(targets), 26)
        by_name = {t["name"]: t for t in targets}
        expected = {
            "case_59581480_play_around": 59581480,
            "case_56651978_unprotected": 56651978,
            "case_64491754_play_around": 64491754,
            "case_97556336_variant": 97556336,
            "case_70488851_variant": 70488851,
            "case_25661743_variant": 25661743,
        }
        for name, starter in expected.items():
            self.assertEqual(by_name[name]["starter"], starter)
        opt0 = by_name["math_optional_0_link"]
        self.assertIn(74652966, opt0["meta"]["condition_extended"]
                      ["grave_contains"])
        chk = acceptance_corrected.check_summary(
            opt0["raw_condition"], opt0["meta"]["condition_extended"],
            {"field_codes": [13203964], "faceup_szone": [], "set_szone": [],
             "hand_codes": [], "grave": []})
        self.assertFalse(chk["satisfied"])
        self.assertIn(["grave_contains", 74652966], chk["missing"])


if __name__ == "__main__":
    unittest.main()
