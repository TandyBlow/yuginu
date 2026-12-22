"""R8 semantic extraction and V2 text rendering tests."""
import unittest

from experiments.circular_v2.r8 import core
from experiments.circular_v2.r8.filters import (analyze_filter_text,
                                                card_matches_filter)
from experiments.circular_v2.r8.semantics import SemanticSource
from experiments.circular_v2.r8.v2_text import expr, functions_text


class TestR8Semantics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = SemanticSource("hybrid")
        cls.math_spec = core.starter_spec(core.MATH_CAND, 36521307)
        cls.elf_spec = core.starter_spec(core.ELF_CAND, 13597785)
        codes = set(core.semantic_scope(cls.math_spec)) | set(
            core.semantic_scope(cls.elf_spec)) | {61245672}
        cls.facts = cls.src.load_all(codes)
        cls.cards = core.load_cards()

    @classmethod
    def tearDownClass(cls):
        cls.src.close()

    def test_filter_parse_any_not_and_link_level(self):
        f = analyze_filter_text(
            "return c:IsSetCard(0x132) and not c:IsCode(36521307)")
        self.assertEqual(f["setcards"], [306])
        self.assertEqual(f["not_codes"], [36521307])
        self.assertIsNone(f["code_eq"])
        anyf = {"any_of": [{"is_tuner": True},
                           {"attribute_bits": 48}]}
        self.assertTrue(card_matches_filter(
            self.cards[36521307], anyf))
        link_db = self.cards[30342076]
        self.assertFalse(card_matches_filter(link_db, {"level_eq": 4}))
        db = dict(self.cards[36521307], normal_summoned=False)
        self.assertFalse(card_matches_filter(
            db, {"summon_type_normal": True}))
        self.assertTrue(card_matches_filter(
            self.cards[36521307], {"summon_type_normal": True}))

    def test_procedures_mix_and_distinct_link_attributes(self):
        mix = self.facts[22850702]["procedure"]
        self.assertTrue(mix["mix"])
        self.assertTrue(mix["mix_slot_filters"])
        self.assertEqual(mix["min_materials"], 2)
        mix3 = self.facts[5914858]["procedure"]
        self.assertEqual(mix3["min_materials"], 3)
        self.assertEqual(mix3["max_materials"], 3)
        link = self.src.card(61245672)["procedure"]
        self.assertTrue(link["distinct_link_attributes"])
        self.assertEqual(link["min_materials"], 2)
        self.assertEqual(link["max_materials"], 3)

    def test_trigger_conditions_and_filters(self):
        f = self.facts[36521307]["effects"]
        e2 = next(e for e in f if e["id"] == "e2")
        self.assertTrue(e2["trigger_exclude_self"])
        self.assertEqual(e2["trigger_event_filter"]["setcards"], [306])
        d = self.facts[30342076]["effects"][0]
        self.assertEqual(d["trigger_event_filter"]["attack_min"], 2300)
        self.assertIn({"mask": 0x4000000, "all": False},
                      d["trigger_event_filter"]["type_masks"])
        e2 = next(e for e in f if e["id"] == "e2")
        self.assertEqual(e2["count_limit_group"], "36521308")
        e3 = next(e for e in f if e["id"] == "e3")
        self.assertEqual(e2["count_limit_group"], e3["count_limit_group"])
        self.assertTrue(
            "EFFECT_TYPE_SINGLE" in self.facts[17946349]["effects"][0]["types"])

    def test_cost_semantics_detach_emz_lp(self):
        es = self.facts[85692042]["effects"]
        det = {e["id"]: e.get("cost_detach") for e in es[:3]}
        self.assertEqual(det, {"e1": 2, "e2": 3, "e3": 4})
        f1 = es[0]["selection"]["filter"]
        f2 = es[1]["selection"]["filter"]
        f3 = es[2]["selection"]["filter"]
        self.assertEqual(f1["setcards"], [306])
        self.assertEqual(f2["level_eq"], 4)
        self.assertTrue(any(t["mask"] == 6 for t in f3["type_masks"]))
        self.assertTrue(self.facts[27182739]["effects"][0]["requires_emz_empty"])
        e2 = next(e for e in self.facts[61245672]["effects"]
                  if e["id"] == "e2")
        self.assertTrue(e2["lp_gate"])

    def test_v2_unop_and_functions_text(self):
        out = expr({"node": "UnOp", "op": "not",
                    "operand": {"node": "Name", "id": "c"}})
        self.assertEqual(out, "(not c)")
        doc = self.src.v2_doc(36521307)
        funcs = functions_text(doc)
        self.assertIn("not", funcs.get("c36521307.costfilter", ""))
        self.assertIn("IsCode", funcs.get("c36521307.costfilter", ""))


if __name__ == "__main__":
    unittest.main()
