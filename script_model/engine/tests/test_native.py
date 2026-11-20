"""同哈希真引擎场景差分；同一状态和响应，禁止预填返回值。"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from script_model.engine.corpus import Corpus, ENGINE
from script_model.engine.extended import cases_extra
from script_model.engine.run import run
from script_model.engine.scenarios import cases
from script_model.engine.verify import mutation_check

AVAILABLE = sys.platform == "win32" and (ENGINE / "MDPro3_Data/Plugins/x86_64/ocgcore.dll").exists()


@unittest.skipUnless(AVAILABLE, "同版 Windows 引擎不在本机")
class TestNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = Corpus()

    @classmethod
    def tearDownClass(cls):
        cls.corpus.close()

    def compare(self, case):
        left = run(self.corpus, case, "lua")
        right = run(self.corpus, case, "v2")
        self.assertEqual(left["errors"], [])
        self.assertEqual(right["errors"], [])
        self.assertEqual(left, right)
        self.assertEqual(right["states"][-1][0], "after")
        return right

    def test_six_fixed_cards(self):
        for case in cases():
            with self.subTest(case=case["name"]):
                self.compare(case)

    def test_dice_draw_branch_and_discard_branch(self):
        draw = self.compare(cases_extra()[0])
        discard = self.compare(cases()[1])
        self.assertIn("Duel.Draw", {e["name"] for e in draw["events"]})
        self.assertIn("Duel.DiscardDeck", {e["name"] for e in discard["events"]})

    def test_ritual_cancel_goto_and_complete_procedure(self):
        result = self.compare(cases_extra()[1])
        events = result["events"]
        self.assertEqual(sum(e["name"] == "Duel.SelectMatchingCard" for e in events), 2)
        self.assertIn("Card.CompleteProcedure", {e["name"] for e in events})
        self.assertIn("Duel.BreakEffect", {e["name"] for e in events})

    def test_related_and_unrelated_live_chain(self):
        related = self.compare(cases_extra()[2])
        unrelated = self.compare(cases_extra()[3])
        self.assertIn("Duel.SendtoDeck", {e["name"] for e in related["events"]})
        self.assertNotIn("Duel.SendtoDeck", {e["name"] for e in unrelated["events"]})

    def test_thomas_grants_two_effects_to_summoned_card(self):
        result = self.compare(cases_extra()[4])
        events = result["events"]
        grant = [e for e in events if e["name"] == "Card.RegisterEffect"
                 and e["args"][0].get("code") == 20715411]
        self.assertGreaterEqual(len(grant), 2)
        self.assertIn("Duel.SpecialSummonStep", {e["name"] for e in events})

    def test_v2_mutation_changes_engine_state(self):
        result = mutation_check(self.corpus)
        self.assertTrue(result["detected"])
        self.assertEqual(result["reference_after"][1], 7300)
        self.assertEqual(result["mutated_after"][1], 7301)

    def test_wrong_dll_hash_refuses_before_execution(self):
        with patch("script_model.engine.corpus.DLL_SHA", "0" * 64):
            with self.assertRaisesRegex(ValueError, "哈希拒绝"):
                Corpus()
