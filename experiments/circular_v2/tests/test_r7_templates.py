"""Tests for R7 template extraction, migration, and variations."""
import unittest

from experiments.circular_v2.r7.core import ELF_CAND, lucina_spec
from experiments.circular_v2.r7.experiment_b import run_b_plan
from experiments.circular_v2.r7.route_replay import replay_route
from experiments.circular_v2.r7.semantics import SemanticIndex
from experiments.circular_v2.r7.template_variations import (
    run_variations)
from experiments.circular_v2.r7.templates_r7 import extract_templates


class TestR7Templates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = lucina_spec(ELF_CAND)
        cls.idx = SemanticIndex()
        cls.b = run_b_plan(cls.spec, node_budget=300, time_budget=30.0,
                           index=cls.idx, keep_prefix=True)
        cls.tpl = extract_templates(
            cls.spec, cls.b["prefix"], cls.idx,
            source_tag="program-discovered")
        cls.vars = run_variations(cls.tpl, cls.spec)
        cls.by_name = {r["variant"]: r for r in cls.vars["variants"]}

    @classmethod
    def tearDownClass(cls):
        cls.idx.close()

    def test_extracted_template_structure(self):
        self.assertEqual(self.tpl["source_tag"], "program-discovered")
        self.assertEqual(self.tpl["unit_count"], 16)
        self.assertEqual(self.tpl["unique_templates"], 45)
        self.assertEqual(self.tpl["chain_blocks"], 6)
        self.assertTrue(self.tpl["unit_templates"])
        for tpl in self.tpl["chain"]:
            self.assertEqual(tpl["source_tag"], "program-discovered")
            self.assertTrue(tpl["entries"])
            self.assertIn("preconditions", tpl)
            self.assertIn("resources", tpl)
            self.assertIn("count_limits_used", tpl["preconditions"])
            self.assertTrue(tpl["unit_range"])
        self.assertTrue(any(
            c["preconditions"]["center_zones_free"]
            for c in self.tpl["chain"]))

    def test_base_and_compatible_variations_reach_full_endboard(self):
        names = ("base", "deck_order_changed", "other_hand_fillers",
                 "hand_order_changed", "extra_optional_activation",
                 "partial_material_in_hand", "monster_zone_occupied")
        for name in names:
            row = self.by_name[name]
            self.assertTrue(row["fully_succeeded"], name)
            self.assertTrue(row["goal"]["full_endboard"], name)
        partial = self.by_name["partial_material_in_hand"]
        self.assertGreaterEqual(partial["adaptation_count"], 0)
        self.assertTrue(partial["precondition_failures"])
        self.assertIn("fallback_units",
                      {k for k in partial["status_counts"]})
        zone = self.by_name["monster_zone_occupied"]
        self.assertGreater(zone["adaptation_count"], 2)
        notes = [a.get("note") for a in zone["adaptations"]]
        self.assertIn("place_zone_adapted_avoid_center", notes)

    def test_missing_targets_stop_gracefully(self):
        for name in ("deck_missing_search_target",
                     "extra_deck_content_changed"):
            row = self.by_name[name]
            self.assertFalse(row["fully_succeeded"], name)
            self.assertFalse(row["goal"]["full_endboard"], name)
            self.assertGreaterEqual(row["blocks_applied"], 0)
            self.assertTrue(row["precondition_failures"], name)

    def test_extra_deck_removal_leaves_partial_board(self):
        row = self.by_name["extra_deck_content_changed"]
        self.assertEqual(row["goal"]["field_targets"], [84815190])
        self.assertEqual(row["goal"]["hand_targets"], [56651978])
        self.assertTrue(row["goal"]["szone_targets"])

    def test_player_route_only_for_manual_template_unit_test(self):
        rep = replay_route(ELF_CAND, write=False)
        prefix = rep["entries"][:90]
        manual = extract_templates(
            self.spec, prefix, self.idx, source_tag="manual",
            lengths=(1,), chain_block=2)
        self.assertEqual(manual["source_tag"], "manual")
        self.assertGreater(manual["unit_count"], 0)
        self.assertTrue(all(t["source_tag"] == "manual"
                            for t in manual["templates"]))


if __name__ == "__main__":
    unittest.main()
