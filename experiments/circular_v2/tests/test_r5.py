"""Round-5 real-deck, probability, interference, and hidden-info tests."""
import unittest
from math import comb

from experiments.circular_v2.card_data import FILLERS
from experiments.circular_v2.native_choices_extra import announce_choices, select_sum_choices
from experiments.circular_v2.native_duel import find_root
from experiments.circular_v2.r4.config import SearchConfig
from experiments.circular_v2.r4.interference_api import visible_state
from experiments.circular_v2.r4.search import run_search
from experiments.circular_v2.r5 import (criteria, decks_audit, hybrid, openings,
                                       route_usage, specs, starter_scan, windows)
from experiments.circular_v2.r5.defaults import make_cfg


class Round5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = find_root()
        cls.math = specs.load_deck("原神.ydk")
        cls.ys = specs.load_deck("耀圣.ydk")
        cls.cfg = make_cfg(node_budget=30, time_budget=8.0)
        cls.spec = specs.opening_spec(cls.math, 7, opp_deck=cls.ys, opp_seed=101)
        cls.res = run_search(cls.spec, make_cfg(node_budget=40, time_budget=10.0),
                             root=cls.root)["result"]
        cls.best = criteria.best_terminal(cls.res["terminals"])
        cls.wi = windows.enumerate_windows(cls.spec, cls.best["prefix"], cls.cfg,
                                           cls.root, include_snap=True)

    def test_deck_parse_bom_and_config(self):
        self.assertEqual((len(self.math["main"]), len(self.math["extra"]),
                          len(self.math["side"])), (40, 14, 0))
        self.assertEqual(len(specs.load_deck("耀圣_45.ydk")["main"]), 45)
        self.assertEqual(len(specs.load_deck(specs.BEST_FILE)["main"]) , 40)
        path = specs.R5_DIR / "原神.ydk"
        info = decks_audit.raw_ydk_info(path)
        self.assertTrue(info["bom"])
        self.assertEqual(info["raw_counts"], {"main": 40, "extra": 14})
        self.assertTrue(any(x.startswith("#pickup") for x in info["config_tail"]))
        self.assertFalse(decks_audit.raw_ydk_info(specs.R5_DIR / "math_minus_1.ydk")["bom"])
        one = specs.single_card_spec(self.math, 36521307)
        self.assertEqual((len(one["hand"]), len(one["deck"]), len(one["extra"])),
                         (5, 39, 14))
        pair = specs.pair_spec(self.math, 36521307, 20455229)
        self.assertEqual((len(pair["hand"]), len(pair["deck"])), (5, 38))
        opp = [59438930] + list(FILLERS[:4])
        cond = specs.hand_spec(self.math, [36521307] + list(FILLERS[:4]),
                               opp_deck=self.ys, opp_hand=opp)
        self.assertEqual((len(cond["hand"]), len(cond["deck"]),
                          len(cond["opp_hand"]), len(cond["opp_deck"])),
                         (5, 39, 5, 39))

    def test_deck_audit_records_missing_and_banlist(self):
        audit = decks_audit.audit_all(root=self.root, probe=False)
        math = audit["decks"]["原神.ydk"]
        self.assertEqual(math["missing_ids"], [])
        self.assertEqual(math["missing_scripts_nonvanilla"], [])
        self.assertEqual(math["v2_missing_scripted"], [])
        viol = {v["code"] for v in math["banlist"]["violations"]}
        self.assertTrue({36521307, 14558127, 59859086} <= viol)
        best = audit["decks"][specs.BEST_FILE]
        self.assertIn(1186447, best["missing_scripts_nonvanilla"])
        self.assertTrue(any(c["code"] == 1186447 for c in best["cards"]))
        self.assertEqual(audit["lflist"]["section"], "2026.1")

    def test_openings_exact_probabilities_and_sampling(self):
        s1 = openings.summarize(self.math["main"])
        s2 = openings.summarize(self.ys["main"])
        self.assertEqual(s1["distinct_multisets"], 75830)
        self.assertEqual(s2["distinct_multisets"], 24882)
        self.assertAlmostEqual(openings.p_any_codes(self.math["main"], [36521307]),
                               openings.p_at_least_one(self.math["main"], 36521307))
        self.assertGreater(openings.p_any_codes(self.math["main"],
                                                [20455229, 57160136]), 0.0)
        self.assertEqual(s1["weight_sum"], comb(40, 5))
        self.assertAlmostEqual(s1["normalized_sum"], 1.0, places=12)
        self.assertAlmostEqual(openings.p_at_least_one(self.math["main"], 36521307),
                               0.33755, places=5)
        self.assertAlmostEqual(openings.p_at_least_one([36521307] * 2 + [1] * 38,
                                                       36521307), 0.23718, places=4)
        self.assertAlmostEqual(openings.p_at_least_one([36521307] + [1] * 39,
                                                       36521307), 0.125, places=6)
        self.assertEqual(openings.p_at_least_one([1] * 40, 36521307), 0.0)
        deck45 = specs.load_deck("原神_45.ydk")["main"]
        self.assertAlmostEqual(openings.p_at_least_one(deck45, 36521307),
                               0.30374, places=4)
        self.assertGreater(s1["p_duplicate_any"], 0.0)
        rows = openings.sample_openings(self.math["main"], 4000, seed=99)
        hits = [1 if 36521307 in r["hand"] else 0 for r in rows]
        est = openings.estimate_rate(rows, hits)
        self.assertLess(est["ci_low"], 0.33755)
        self.assertGreater(est["ci_high"], 0.33755)
        again = openings.sample_openings(self.math["main"], 5, seed=99)
        self.assertEqual([r["hand"] for r in again],
                         [r["hand"] for r in rows[:5]])

    def test_choice_protocols_and_route_usage(self):
        ch = announce_choices({"options": [100, 0x40000100, 36521307, 0x40000005]})
        self.assertEqual([c["label"] for c in ch], ["announce:c100", "announce:c36521307"])
        info = {"player": 0, "location": 4, "sequence": 0}
        p = {"mode": 0, "acc": 4, "min": 1, "max": 1,
             "must": [{"code": 1, "param": 1, "info": info}],
             "cards": [{"code": 2, "param": 2, "info": info},
                       {"code": 3, "param": 3, "info": info}]}
        ss = select_sum_choices(p)
        self.assertEqual(len(ss), 1)
        self.assertEqual(ss[0]["value"], bytes([2, 0, 1]))
        tr = {"steps": [
            {"step": 1, "player": 0, "label": "select:c2971090@hand:0",
             "moves": [{"player": 0, "code": 2971090, "from": "hand", "to": "grave"}]},
            {"step": 2, "player": 0, "label": "chain:0:c36521307:d0:2:1",
             "moves": [{"player": 0, "code": 24842059, "from": "deck", "to": "hand"}]},
        ]}
        use = route_usage.usage_from_trace(tr, FILLERS)
        self.assertTrue(use["filler_participated"])
        self.assertTrue(use["filler_from_hand"])
        self.assertTrue(use["uses_deck"])
        self.assertEqual(use["normal_summons"], [])

    def test_real_search_and_windows(self):
        self.assertGreater(len(self.res["terminals"]), 0)
        self.assertEqual(self.res["stats"]["blocked_states"], 0)
        self.assertTrue(self.wi["ok"])
        self.assertGreater(len(self.wi["windows"]), 1)
        for w in self.wi["windows"]:
            self.assertTrue(w["active_choices"])
            self.assertTrue(w["pass_label"])
            self.assertTrue(w["snapshot_before"])
        self.assertTrue(any(w["prompt"] == "SELECT_CHAIN" for w in self.wi["windows"]))

    def test_status_criteria_and_classification(self):
        base = criteria.classify_search({}, [], "extension")
        self.assertEqual(base["primary"], criteria.EXHAUSTED)
        self.assertTrue(base["confirmed_failure"])
        bud = criteria.classify_search({"budget": ["nodes"]}, [], "extension")
        self.assertEqual(bud["primary"], criteria.BUDGET)
        self.assertFalse(bud["confirmed_failure"])
        uns = criteria.classify_search({"blocked_states": 1}, [], "extension")
        self.assertEqual(uns["primary"], criteria.UNSUPPORTED)
        err = criteria.classify_search({"error_states": 1}, [], "extension")
        self.assertEqual(err["primary"], criteria.ERROR)
        f = {"activation_count": 2, "search_count": 1, "field_monsters": 1}
        self.assertTrue(criteria.criteria_of(f)["extension"])
        self.assertFalse(criteria.criteria_of(f)["board"])
        art = {"activation_count": 2, "field_monsters": 2}
        c = criteria.criteria_of(art)
        self.assertTrue(c["extension"])
        self.assertFalse(c["resource_extension"])
        self.assertTrue(criteria.resource_extension_of_best(
            {"activation_count": 2, "distinct_cards_accessed": 1}))
        self.assertFalse(criteria.resource_extension_of_best(
            {"activation_count": 2, "field_codes": [1, 2]}))
        fake_base = {"criteria": {"extension": True, "touch": True},
                     "status": {"primary": "found"}, "usage": {"uses_deck": True}}
        fake_opp = {"criteria": {"extension": True, "touch": True}}
        self.assertEqual(starter_scan.classify_single(fake_base, fake_opp)["kind"],
                         "true_single")
        fake_base["usage"]["filler_participated"] = True
        self.assertEqual(starter_scan.classify_single(fake_base, fake_opp)["kind"],
                         "hand_cost_single")
        fake_base["criteria"]["extension"] = False
        fake_opp["criteria"]["extension"] = True
        self.assertEqual(starter_scan.classify_single(fake_base, fake_opp)["kind"],
                         "opponent_dependent")

    def test_hybrid_migration_and_pairs(self):
        fa = hybrid.fair_branch_search(self.spec, self.cfg, self.root, node_budget=6,
                                       time_budget=6.0)
        self.assertGreater(fa["stats"]["nodes_explored"], 0)
        hs = hybrid.hybrid_search(self.spec, self.cfg, root=self.root,
                                  parts=(("dfs", 0.5), ("branch", 0.5)))
        self.assertGreater(hs["stats"]["nodes_explored"], 0)
        self.assertIn("coverage", hs)
        tgt = specs.opening_spec(self.math, 8, opp_deck=self.ys, opp_seed=102)
        mig = hybrid.migrate_template(self.best["prefix"], [("t0", tgt)], self.cfg,
                                      root=self.root, replan_nodes=3, time_budget=4.0)
        self.assertEqual(len(mig["targets"]), 1)
        self.assertIn("ok", mig["targets"][0])
        a = specs.paired_specs(self.math, self.ys, [0])[0]
        b = specs.paired_specs(specs.load_deck("math_minus_3.ydk"), self.ys, [0])[0]
        self.assertEqual(a["seed"], b["seed"])
        self.assertEqual(a["opp_hand"], b["opp_hand"])
        self.assertEqual(len(a["hand"]), 5)

if __name__ == "__main__":
    unittest.main()
