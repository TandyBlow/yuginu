import unittest

from experiments.circular_v2.r6.acceptance_match import _match_spec
from experiments.circular_v2.r6.card_overlay import (make_overlay_corpus,
                                                     missing_core_cards,
                                                     overlay_card_rows)
from experiments.circular_v2.r6.core import (NEW_CARD_IDS, R6_DATA,
                                             R6_RESULTS, read_json, root_path)
from experiments.circular_v2.r6.recovery_class import old_r5_class, r6_class
from experiments.circular_v2.r6.route_migration import CATEGORIES
from experiments.circular_v2.r6.route_ops import match_op, op_from_step, pass_choice
from experiments.circular_v2.r6.search_a import verify_frozen


class R6DataAcceptanceTests(unittest.TestCase):
    def test_overlay_new_cards_and_decks(self):
        rows, names = overlay_card_rows()
        self.assertEqual(set(rows), set(NEW_CARD_IDS))
        self.assertTrue(all(c in names for c in NEW_CARD_IDS))
        missing = missing_core_cards(root_path())
        self.assertEqual(missing["missing_in_base_cdb"], [])
        self.assertEqual(set(missing["missing_scripts_in_zip"]),
                         set(NEW_CARD_IDS))
        corpus = make_overlay_corpus(root=root_path())
        try:
            for cid in NEW_CARD_IDS:
                data = corpus.load(f"script/c{cid}.lua", mode="lua")
                self.assertGreater(len(data), 200)
                self.assertTrue(corpus.overlay_script_info(
                    f"script/c{cid}.lua")["sha256"])
        finally:
            corpus.close()
        card_data = read_json(R6_RESULTS / "card_data.json")
        self.assertEqual(card_data["smoke"]["math_candidate"]["errors"], [])
        self.assertEqual(card_data["smoke"]["elf_candidate"]["errors"], [])
        sizes = sorted((v["main"], v["extra"])
                       for v in card_data["decks"].values())
        self.assertEqual(sizes, [(40, 14), (40, 14), (40, 15), (41, 15)])
        for v in card_data["decks"].values():
            self.assertEqual(v["missing_in_merged_cdb"], [])
            self.assertEqual(v["missing_scripts"], [])
        overlay_ids = {c["code"] for v in card_data["decks"].values()
                       for c in v["new_cards"]}
        self.assertEqual(overlay_ids, set(NEW_CARD_IDS))
        self.assertTrue((R6_DATA / "manifest.json").exists())

    def test_acceptance_freeze_and_tight_matching(self):
        idx = verify_frozen(R6_RESULTS)
        self.assertTrue(idx.get("hash_ok"))
        self.assertEqual(len(idx.get("runs", ())), 15)
        fake = {"state": {"field_entries": [{"code": 64211118}],
                          "szone_codes": []}, "features": {}}
        self.assertTrue(_match_spec(fake, {"field": [64211118]}))
        self.assertFalse(_match_spec(
            fake, {"field": [64211118], "grave": [92422871]}))
        acc = read_json(R6_RESULTS / "acceptance.json")
        self.assertTrue(acc["acceptance_loaded_after_freeze"])
        self.assertTrue(acc["search_hash_ok"])
        self.assertEqual(acc["summary"]["math_found"], 5)
        self.assertEqual(acc["summary"]["math_total"], 7)
        self.assertEqual(acc["summary"]["elf_found"], 4)
        self.assertEqual(acc["summary"]["elf_total"], 27)
        for item in acc["mathmech"] + acc["elfnote"]:
            self.assertEqual(set(item["dimensions"]), {
                "field_exists", "activation_conditions", "legal_window",
                "effect_resolves", "co_usable_same_duel"})
        item = next(x for x in acc["mathmech"]
                    if x["item"] == "math.spell_trap_negate_via_grave")
        self.assertFalse(item["found_any"])
        cmp_ab = read_json(R6_RESULTS / "compare_ab.json")
        row = next(r for r in cmp_ab["rows"]
                   if r["target"] == "math.spell_trap_negate_via_grave")
        self.assertFalse(row["A_found"])
        self.assertTrue(row["B_found"])
        self.assertEqual(row["classification"], "A_missed_B_found")

    def test_recovery_refactor_counts(self):
        d = read_json(R6_RESULTS / "recovery.json")
        summaries = list(d["decks"].values())
        s0, s1 = summaries[0]["summary"], summaries[1]["summary"]
        self.assertEqual(s0["rows"], 61)
        self.assertEqual(s0["old_r5_class"], {
            "replan_old": 6, "fixed_old": 4, "immediate_old": 42,
            "budget_old": 9})
        self.assertEqual(s0["r6_class"], {
            "fixed_route_new": 51, "replan_new": 6,
            "no_new_after_interference": 4})
        self.assertEqual(s1["rows"], 70)
        self.assertEqual(s1["old_r5_class"], {
            "replan_old": 13, "fixed_old": 6, "immediate_old": 49,
            "budget_old": 2})
        self.assertEqual(s1["r6_class"], {
            "replan_new": 28, "fixed_route_new": 42})
        row = {"immediate_criteria_cumulative": {"extension": True},
               "fixed": {}, "replan": {}}
        self.assertEqual(old_r5_class(row), "immediate_old")
        self.assertEqual(r6_class(row), "no_new_after_interference")
        row["fixed"] = {"incremental": {"new_action_count": 1}}
        self.assertEqual(r6_class(row), "fixed_route_new")
        row["fixed"] = {}
        row["replan"] = {"incremental": {"new_resource_gain": 2}}
        self.assertEqual(r6_class(row), "replan_new")

    def test_route_migration_artifact_and_semantics(self):
        d = read_json(R6_RESULTS / "route_migration.json")
        s = d["summary"]
        self.assertEqual(s["same_hand"], {"attempts": 16, "success": 16})
        self.assertEqual(s["cross_hand"], {"attempts": 16, "success": 0})
        self.assertEqual(s["r5_same_hand_success"], 4)
        self.assertEqual(s["r5_cross_hand_success"], 0)
        self.assertGreater(s["new_optional_prompts_handled"], 0)
        self.assertGreater(s["index_shifts_handled"], 0)
        self.assertEqual(set(d["categories"]), set(CATEGORIES))
        for dr in d["decks"].values():
            for kind in ("cross_hand", "same_hand"):
                for r in dr[kind]:
                    self.assertIn(r["category"], CATEGORIES)
                    self.assertIn("trace", r)
                    if r.get("steps_executed", 0) > 0:
                        self.assertTrue(r["trace"])
        op = op_from_step("SELECT_IDLECMD", "sset:c87804365:2:3", 0, 0)
        hit, how = match_op(op, [{"label": "sset:c87804365:2:1"}],
                            "SELECT_IDLECMD")
        self.assertIsNotNone(hit)
        self.assertEqual(hit["label"], "sset:c87804365:2:1")
        place = op_from_step("SELECT_PLACE", "place:0/4/0", 0, 2)
        hit, how = match_op(place, [{"label": "place:0/4/2"}],
                            "SELECT_PLACE")
        self.assertEqual(how, "zone_index_shift")
        self.assertEqual(pass_choice(
            [{"label": "no_chain"}, {"label": "chain:0:c1:d:2:0"}])["label"],
            "no_chain")


if __name__ == "__main__":
    unittest.main()
