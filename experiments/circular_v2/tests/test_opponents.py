"""Controlled opponent scenarios: send-to-GY and granted negation."""
import unittest

from experiments.circular_v2.card_data import DIA, FACT, LAP, DDCROW
from .common import traced


class OpponentTests(unittest.TestCase):
    def test_send_scenario(self):
        spec, res, tr = traced("opp_send", "send")
        self.assertEqual(res["status"], "found")
        opp = tr["final"]["opponent"]
        self.assertEqual(opp["mzone"], [])
        self.assertEqual(opp["szone"], [])
        self.assertLess(len(opp["hand"]), len(spec["opp_hand"]))
        self.assertGreaterEqual(len(opp["grave"]), len(spec["opp_hand"]))
        self.assertTrue(any(e["code"] == LAP and e["desc_code"] == LAP
                            for e in tr["activated"]))
        self.assertEqual(tr["goal"]["goal"], "opp_send")
        self.assertFalse(tr["remaining"]["chain_active"])

    def test_negate_scenario(self):
        spec, res, tr = traced("opp_negate", "negate")
        self.assertEqual(res["status"], "found")
        acts = tr["activated"]
        self.assertTrue(any(e["code"] == LAP and e["desc_code"] == DIA
                            and e["desc_index"] == 1 for e in acts))
        self.assertTrue(any(e["code"] == DDCROW for e in acts))
        self.assertFalse(tr["goal"]["default_negate_used"] is False)
        neg = tr["interference"]["negated_events"]
        self.assertTrue(any(n["kind"] in ("chain_negated", "chain_disabled")
                            for n in neg))
        self.assertNotIn(FACT, tr["final"]["removed"])
        opp = tr["final"]["opponent"]
        self.assertEqual(opp["mzone"], [])
        self.assertEqual(opp["szone"], [])
        self.assertEqual(opp["hand"], [])
        self.assertFalse(tr["remaining"]["chain_active"])


if __name__ == "__main__":
    unittest.main()
