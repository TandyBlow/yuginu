"""R23 dynamic card role model regression tests."""
import itertools
import math
import pathlib
import unittest

from experiments.circular_v2.r23 import (acceptance as AC, analyze_hand as AH,
                                         compat as CP, counterfactual as CF,
                                         decks as DK, engine_validation as EV,
                                         extra_deck as ED, identity as ID,
                                         materials as MAT, paths,
                                         probability as PR, role_contexts as RC,
                                         roles as RL)


class TestR23Model(unittest.TestCase):
    def test_materials_parser_and_link_fusion(self):
        f2 = MAT.parse_materials(46640168)
        self.assertEqual(f2["kind"], "fusion")
        self.assertEqual(f2["parts"][0]["count"], 2)
        self.assertEqual(f2["status"], "ok")
        lk = MAT.parse_materials(2463794)
        self.assertEqual(lk["kind"], "link")
        self.assertIn("恶魔族", lk["text"])

    def test_virtual_identity_overlay_no_db_edit(self):
        vid = ID.register_virtual(991000001, 36521307,
                                  {"race_id": 8, "attr_id": 32})
        try:
            i = ID.identity(vid)
            self.assertEqual(i["race"], "FIEND")
            self.assertEqual(i["attr"], "DARK")
            self.assertEqual(i["virtual_base"], 36521307)
            f = {"codes": [36521307], "type_groups": [], "race_groups": [],
                 "attr_groups": [], "setcards": []}
            self.assertTrue(ID.match_filter(i, f))
        finally:
            ID._VIRTUAL.pop(vid, None)
        self.assertIsNone(ID.virtual_base(vid))

    def test_core_role_cases(self):
        cases = [
            (36521307, "zhanji", "starter_direct"),
            (81275020, "speedroid", "starter_direct"),
            (18319762, "icebarrier_built", "starter_pseudo"),
            (9396662, "icebarrier_built", "extender_pre"),
            (83764718, "zhanji", "revive_utility"),
            (35552985, "fiendsmith", "starter_direct"),
        ]
        for cid, deck, role in cases:
            r = RL.analyze_card(cid, deck, depth=4, budget=240,
                                choice_cap=3)
            self.assertIn(role, r["roles"], (cid, r["roles"]))
            self.assertNotIn(r["overall_status"], ("no_evidence",
                                                   "semantic_unsupported"))
        draw = RL.analyze_card(55144522, "zhanji", depth=4, budget=240,
                               choice_cap=3)
        self.assertIn("plus_earner", draw["roles"])
        self.assertFalse(draw["starter"])
        no_start = [RL.analyze_card(c, d, depth=4, budget=240, choice_cap=3)
                    for c, d in ((18319762, "icebarrier_built"),
                                 (9396662, "icebarrier_built"),
                                 (83764718, "zhanji"),
                                 (2463794, "fiendsmith"))]
        for r in no_start:
            self.assertNotIn("starter_direct", r["roles"],
                             (r["name"], r["roles"]))
            self.assertFalse((r.get("contexts") or {}).get(
                "S0_lone", {}).get("effective"))
        self.assertTrue(all("未知" in (r.get("unknown_note") or "")
                            or "不等同" in (r.get("unknown_note") or "")
                            for r in no_start))

    def test_probability_exact_matches_bruteforce(self):
        deck = {"main": [1] * 4 + [2] * 4 + [3] * 2, "extra": []}
        roles_map = {
            "1": {"roles": {"starter_direct": {"status": "confirmed"}}},
            "2": {"roles": {"extender_pre": {"status": "confirmed"}}},
            "3": {"roles": {"interaction": {"status": "confirmed"}}},
        }
        ex = PR.exact_opening(deck, roles_map, hand_size=3)
        copies = ["s"] * 4 + ["e"] * 4 + ["i"] * 2
        combos = list(itertools.combinations(range(10), 3))
        p_s = sum(1 for c in combos if any(copies[i] == "s" for i in c))
        p_sp = sum(1 for c in combos if any(copies[i] == "s" for i in c) and
                   any(copies[i] == "e" for i in c))
        self.assertAlmostEqual(ex["present_prob"]["starter_any"],
                               p_s / len(combos), places=6)
        self.assertAlmostEqual(ex["joint"]["starter_and_extender"],
                               p_sp / len(combos), places=6)
        self.assertAlmostEqual(ex["present_prob"]["interaction"],
                               1 - math.comb(8, 3) / math.comb(10, 3),
                               places=6)
        self.assertAlmostEqual(sum(ex["primary_role_card_distribution"]
                                   .values()), 1.0, places=6)

    def test_compat_matrix_hyperedges_and_conflicts(self):
        d = DK.load_deck("hero")
        c = CP.analyze_compat(d)
        self.assertTrue(c["matrix"]["edges"])
        self.assertTrue(c["hyperedges"])
        ev = c["matrix"]["edges"].get("32807846>40044918")
        self.assertIsNotNone(ev)
        self.assertIn("fetched_by", ev["kinds"])
        self.assertTrue(all(x["category"] in CP.CONFLICT_ZH
                            for x in c["conflicts"]))
        self.assertTrue(any(x["kind"] == "supply_targets"
                            for x in c["hyperedges"]))

    def test_extra_structure_and_replacement_impact(self):
        d = DK.load_deck("zhanji")
        st = ED.extra_structure(d)
        self.assertTrue(st["extras"])
        self.assertTrue(any(v["support_main"] for v in st["extras"].values()))
        exts = sorted(st["extras"])
        imp = ED.extra_impact(d, remove_cid=exts[0], add_cid=24842059,
                              depth=3, budget=150, choice_cap=3)
        self.assertIn("affected_main_cards", imp)
        self.assertIn("role_deltas", imp)
        self.assertIn("structure_after", imp)

    def test_counterfactual_identity_only(self):
        ov = CF.BOUNDARY_CASES[0]["overlay"]
        r = CF.run_change(81275020, "speedroid", ov, depth=3, budget=150,
                          choice_cap=3)
        self.assertTrue(r["effects_semantics_equal"])
        self.assertIn("starter_direct", r["base_roles"])
        self.assertIn("starter_direct", r["virtual_roles"])
        self.assertIn("material_for_extra", r["removed_roles"])
        self.assertIsNone(ID.virtual_base(r["virtual_id"]))
        m = CF.run_identity_matrix(depth=2, budget=80, choice_cap=2)
        self.assertEqual(len(m), len(CF.VIRTUAL_MATRIX))
        self.assertTrue(all(x["result"]["effects_semantics_equal"]
                            for x in m))

    def test_engine_context_evidence(self):
        try:
            no_grave = EV.probe_initial(83764718)
            with_grave = EV.probe_initial(83764718, grave=[16360142])
            gy = EV.probe_initial(81275020)
        except Exception as exc:
            self.skipTest("ocgcore unavailable: %r" % (exc,))
        self.assertFalse(any(str(x).startswith("activate:")
                             for x in no_grave["labels"]))
        self.assertTrue(any(str(x).startswith("activate:")
                            for x in with_grave["labels"]))
        self.assertTrue(any(str(x).startswith("spsummon:")
                            for x in gy["labels"]))

    def test_acceptance_isolation_and_match(self):
        base = pathlib.Path(__file__).resolve().parents[1] / "r23"
        for fn in ("roles.py", "explore.py", "effect_parse.py",
                   "role_scan.py"):
            src = (base / fn).read_text(encoding="utf-8")
            self.assertNotIn("acceptance", src, fn)
        r = RL.analyze_card(36521307, "zhanji", depth=4, budget=240,
                            choice_cap=3)
        row = AC.check_card(36521307, "zhanji", ["starter_direct"],
                            ["brick_in_hand"], model_output=r)
        self.assertTrue(row["matched"])

    def test_hand_pseudo_partner_condition(self):
        d = DK.load_deck("icebarrier_built")
        alone = AH.evaluate_hand("icebarrier_built", d, [18319762],
                                 depth=3, budget=160, choice_cap=3)
        self.assertFalse(alone["summary"]["has_playable_starter"])
        with_f = AH.evaluate_hand("icebarrier_built", d,
                                  [18319762, 12580477], depth=3,
                                  budget=160, choice_cap=3)
        self.assertTrue(with_f["summary"]["has_playable_starter"])
        self.assertTrue(any(x["pseudo_condition_satisfied"]
                            for x in with_f["cards"]))


if __name__ == "__main__":
    unittest.main()
