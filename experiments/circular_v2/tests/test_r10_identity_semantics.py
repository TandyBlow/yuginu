"""R10 identity mapping, setcode filter fix, option map, flow add_target."""
import unittest

from experiments.circular_v2.r8 import core
from experiments.circular_v2.r10 import flow, identity, semantics_r10


class TestR10IdentityAndSemantics(unittest.TestCase):
    def test_known_alias_mapping_and_audit(self):
        cards = core.load_cards()
        self.assertEqual(identity.ALIASES["小鸡"], 12375297)
        self.assertEqual(identity.db_name(12375297, cards), "耀圣诗之狱神精")
        self.assertEqual(identity.ALIASES["学弟"], 97556336)
        self.assertEqual(identity.db_name(97556336, cards), "无垢者 米底乌斯")
        bad = identity.audit_declared([("小鸡", 97556336)], cards=cards)
        self.assertFalse(bad[0]["consistent"])
        good = identity.audit_declared(
            [("小鸡", 12375297), ("学弟", 97556336)], cards=cards)
        self.assertTrue(all(x["consistent"] for x in good))
        for code in (12375297, 97556336, 13597785, 70488851, 25661743):
            self.assertTrue(identity.script_present(code))

    def test_setcode_word_matching(self):
        cards = core.load_cards()
        for code in (12375297, 10266279):
            row = cards[code]
            self.assertTrue(semantics_r10.card_matches_filter(
                row, {"setcards": [0x1ce]}))
            self.assertTrue(semantics_r10.card_matches_filter(
                row, {"setcards": [0x1d8]}))
        self.assertFalse(semantics_r10.card_matches_filter(
            cards[97556336], {"setcards": [0x1ce]}))
        self.assertEqual(semantics_r10.setcode_values(0x1CE01D8),
                         {0x1D8, 0x1CE})

    def test_option_action_map(self):
        mapping = semantics_r10._option_map_from_lua(
            "Duel.SelectOption(tp,1190,1152)")
        self.assertEqual(mapping[1190], "to_hand")
        self.assertEqual(mapping[1152], "special_summon")
        self.assertEqual(semantics_r10._classify_option_text("送去墓地"),
                         "send_to_grave")

    def test_flow_add_target_tracks_deck_not_hand(self):
        spec = {"hand": [9], "deck": [10, 20, 9, 9, 9], "extra": []}
        plan = [
            {"op": "send_to_grave", "actor": 5, "target": 20,
             "from": "LOCATION_DECK", "add_target": 10,
             "add_from": "LOCATION_DECK"},
            {"op": "normal_summon", "actor": 10, "target": 10,
             "zone": 0, "tributes": [], "tribute_codes": []},
        ]
        led = flow.simulate(spec, plan, {})
        s = flow.summarize(led)
        self.assertEqual(s["deck_requirements"].get("20"), 1)
        self.assertEqual(s["deck_requirements"].get("10"), 1)
        self.assertNotIn("10", s["hand_requirements"])
        self.assertEqual(s["flow_errors"], [])


if __name__ == "__main__":
    unittest.main()
