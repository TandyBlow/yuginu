"""V2 support status, snapshot fields and explicit unsupported prompts."""
import unittest

from script_model.engine.corpus import Corpus
from experiments.circular_v2.card_data import NINE, FILLERS
from experiments.circular_v2.native_choices import UnsupportedPrompt, choices
from experiments.circular_v2.native_duel import DuelSession, find_root
from experiments.circular_v2.resources import board_signature
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.semantic_support import build_support
from .common import traced


class SupportAndProtocolTests(unittest.TestCase):
    def test_v2_support_all_nine(self):
        corpus = Corpus(root=find_root())
        try:
            support = build_support(corpus, [
                {"name": "primary", "trace": traced("primary")[2]}])
        finally:
            corpus.close()
        self.assertEqual(len(support), 9)
        self.assertEqual([x["id"] for x in support], NINE)
        for item in support:
            self.assertTrue(item["v2_complete"], item["id"])
            self.assertEqual(item["format_version"], "2.0")
            self.assertEqual(item["encoder_status"], "complete")
            self.assertEqual(item["unexplained_ids"], [])
            self.assertGreater(item["function_count"], 0)
            self.assertGreater(item["generated_bytes"], 0)
            self.assertTrue(item["uncovered"])
        observed = {x["id"]: x["observed"] for x in support}
        self.assertTrue(observed[36521307])
        self.assertTrue(observed[85692042])

    def test_snapshot_deck_order_and_activities(self):
        spec = make_scenario()
        session = DuelSession(spec, "v2")
        try:
            session.advance()
            snap = session.snapshot()
            self.assertEqual(len(snap), 22)
            self.assertEqual(len(snap[20]), 2)
            self.assertEqual(len(snap[20][0]), 35)
            self.assertEqual(len(snap[21]), 2)
            self.assertEqual(len(snap[21][0]), 8)
            self.assertEqual(board_signature(snap), board_signature(snap))
            codes = [c[0] for c in snap[20][0]]
            self.assertEqual(codes, spec["deck"])
        finally:
            session.close()

    def test_unsupported_prompts_explicit(self):
        for t in (22, 23, 25, 142, 144):
            with self.assertRaises(UnsupportedPrompt):
                choices({"type": t, "name": f"P{t}"})
        self.assertTrue(FILLERS)

    def test_remaining_has_engine_choices(self):
        tr = traced("primary")[2]
        rem = tr["remaining"]
        self.assertIn("prompt", rem)
        self.assertIn("engine_choices", rem)
        self.assertIsInstance(rem["engine_choices"], list)
        self.assertEqual(tr["final"]["hand_net"], -1)


if __name__ == "__main__":
    unittest.main()
