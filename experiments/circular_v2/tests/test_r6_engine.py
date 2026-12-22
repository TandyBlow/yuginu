import unittest

from experiments.circular_v2.r6.card_overlay import make_overlay_corpus
from experiments.circular_v2.r6.continuation import make_controlled_spec
from experiments.circular_v2.r6.core import (ELF_CAND, R6_RESULTS, load_r6_deck,
                                             read_json, root_path)
from experiments.circular_v2.r6.fulfillment_elf_base import (
    arc_light, baronne, crystal_wing, elfnote_june_pride, formula_athlete)
from experiments.circular_v2.r6.fulfillment_elf_trap import rhapsodia_trap
from experiments.circular_v2.r6.fulfillment_math import (
    accord_three_color, b_route_spell_trap_negate)
from experiments.circular_v2.r6.fulfillment_math_extra import (
    accel_link_13203964, darkfluid_counter_negate, superfact_flow)
from experiments.circular_v2.r6.tianjiulong_extra import (
    avoidance_probes, hand_prob)
from experiments.circular_v2.scenarios import setup_lua


class R6EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = root_path()
        cls.corpus = make_overlay_corpus(root=cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.corpus.close()

    def test_accord_and_superfact_fulfillment(self):
        out = accord_three_color(self.root, self.corpus)
        for rec in out[:3]:
            self.assertTrue(all(rec["checks"].values()), rec["id"])
        self.assertTrue(all(out[3]["checks"].values()))
        self.assertTrue(all(out[4]["checks"].values()))
        sf = superfact_flow(self.root, self.corpus)
        self.assertTrue(all(sf["send_checks"].values()))
        self.assertTrue(all(sf["checks"].values()))
        self.assertEqual(sf["granted_negate"]["chain_disabled"], 1)
        self.assertEqual(sf["granted_negate"]["chain_negated"], 0)

    def test_b_route_and_optional_math_fulfillment(self):
        b = b_route_spell_trap_negate(self.root, self.corpus)
        self.assertGreaterEqual(b["chain_negated"], 1)
        self.assertEqual(b["chain_disabled"], 0)
        self.assertTrue(b["checks"]["opponent_spell_activation_negated"])
        self.assertTrue(b["checks"]["our_field_kept"])
        for fn in (accel_link_13203964, darkfluid_counter_negate):
            rec = fn(self.root, self.corpus)
            self.assertTrue(all(rec["checks"].values()), rec["id"])

    def test_elf_base_and_trap_fulfillment(self):
        for fn in (baronne, arc_light, formula_athlete, elfnote_june_pride,
                   rhapsodia_trap):
            rec = fn(self.root, self.corpus)
            self.assertTrue(all(rec["checks"].values()), rec["id"])
        for rec in crystal_wing(self.root, self.corpus):
            self.assertTrue(all(rec["checks"].values()), rec["id"])

    def test_tianjiulong_windows_and_probabilities(self):
        self.assertAlmostEqual(hand_prob(3, 40, 5), 0.33755060728744934,
                               places=10)
        self.assertAlmostEqual(hand_prob(3, 40, 5) +
                               (1 - hand_prob(3, 40, 5)), 1.0)
        probes = avoidance_probes(self.root, self.corpus)
        by_id = {p["id"]: p for p in probes}
        self.assertTrue(by_id["mzone_monster_effect"]["tj_window_opened"])
        self.assertFalse(by_id["spell_effect"]["tj_window_opened"])
        self.assertFalse(by_id["hand_monster_effect"]["tj_window_opened"])
        passive = by_id["proactive_passive_no_mzone_effect"]
        self.assertTrue(all(passive["checks"].values()))
        tj = read_json(R6_RESULTS / "tianjiulong.json")
        self.assertEqual(len(tj["baseline"]["windows"]), 2)
        self.assertEqual(len(tj["scenarios"]), 10)
        self.assertIn("public-info", tj["hidden_information_note"])
        self.assertGreaterEqual(len(tj["conditional_expectations"]), 3)

    def test_opponent_extra_deck_setup(self):
        deck = load_r6_deck(ELF_CAND, self.root)
        sp = make_controlled_spec(deck, [89631139] * 5,
                                  opp_extra=[79606837])
        self.assertEqual(sp["opp_extra"], [79606837])
        lua = setup_lua(sp).decode()
        self.assertIn("Debug.AddCard(79606837,1,1,64,0,8)", lua)


if __name__ == "__main__":
    unittest.main()
