"""Round-4 config, engine, reuse, interference, and benchmark-infrastructure tests."""
import copy
import unittest
from pathlib import Path

from experiments.circular_v2.card_data import CIRC, DDCROW, FILLERS, SIGMA
from experiments.circular_v2.extended_state import decode_snap2_logs
from experiments.circular_v2.goaless_engine import drive_prefix2
from experiments.circular_v2.native_duel import DuelSession, find_root
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.state_key import digest_key, state_key
from experiments.circular_v2.r4.config import SearchConfig
from experiments.circular_v2.r4.coverage import visible_board_key
from experiments.circular_v2.r4.exp_reuse import _pick_route
from experiments.circular_v2.r4.interference_api import (
    InterferenceBudget, collect_windows, probe_window, visible_state)
from experiments.circular_v2.r4.openings import (
    brute_force_distribution, probability, summarize_openings)
from experiments.circular_v2.r4.reuse import OpeningCache, replay_template, template_from_prefix
from experiments.circular_v2.r4.search import run_search
from experiments.circular_v2.r4.v2_probe import static_probe
from experiments.circular_v2.r4.ydk import build_scenario, load_ydk, validate_deck


class Round4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = find_root()
        cls.t1 = make_scenario()
        cls.t1.update({"hand": [CIRC], "deck": [SIGMA], "extra": [], "turn_limit": 1})
        cls.base = make_scenario()

    def test_config_separation_and_script_records(self):
        cfg = SearchConfig(script_source="lua", pruning_mode="optimized",
                           action_order="label")
        self.assertEqual(cfg.script_source, "lua")
        self.assertEqual(cfg.pruning_mode, "optimized")
        self.assertEqual(cfg.symmetry_prune(), {"unselect": True, "position": False,
                                               "place": False})
        res_lua = drive_prefix2(self.t1, "optimized", [], root=self.root,
                                script_source="lua", strict_scripts=True)
        res_v2 = drive_prefix2(self.t1, "optimized", [], root=self.root,
                               script_source="v2", strict_scripts=True)
        self.assertEqual(res_lua["script_source"], "lua")
        self.assertEqual(res_v2["script_source"], "v2")
        self.assertTrue(res_lua["script_records"])
        self.assertTrue(all(r["source"] == "lua" for r in res_lua["script_records"]
                            if r["source"] != "inline"))
        self.assertTrue(any(r["source"] == "v2" for r in res_v2["script_records"]))
        self.assertEqual([c["label"] for c in res_lua["choices"]],
                         [c["label"] for c in res_v2["choices"]])
        self.assertEqual(res_v2["fallback_scripts"], [])

    def test_strict_v2_rejects_missing_record_and_lua_missing_script(self):
        spec = make_scenario()
        spec["hand"] = [1186447] + spec["hand"][1:]
        with self.assertRaises(RuntimeError):
            DuelSession(spec, mode="optimized", root=self.root, extended=True,
                        script_source="v2", strict_scripts=True)
        with self.assertRaises(RuntimeError):
            DuelSession(spec, mode="lua", root=self.root, extended=True,
                        script_source="lua", allow_missing_scripts=False)
        s = DuelSession(spec, mode="lua", root=self.root, extended=True,
                        script_source="lua", allow_missing_scripts=True)
        try:
            self.assertTrue(any(r["source"] == "lua_missing" for r in s.script_records))
        finally:
            s.close()

    def test_lua_v2_small_search_equivalence(self):
        boards = {}
        for source in ("lua", "v2"):
            cfg = SearchConfig(script_source=source, node_budget=60,
                               time_budget=20.0, resource_eval="light")
            out = run_search(self.t1, cfg, root=self.root)
            self.assertEqual(out["summary"]["stats"]["nodes_explored"], 60)
            self.assertIn("nodes", out["summary"]["stats"]["budget"])
            boards[source] = {visible_board_key(t["snapshot"])
                              for t in out["result"]["terminals"] if t.get("snapshot")}
        self.assertEqual(boards["lua"], boards["v2"])

    def test_algorithms_run_and_report_budget(self):
        for alg in ("dfs", "bfs", "fair", "novelty"):
            cfg = SearchConfig(search_algorithm=alg, node_budget=40,
                               time_budget=20.0, resource_eval="light")
            out = run_search(self.t1, cfg, root=self.root)
            s = out["summary"]
            self.assertGreater(s["stats"]["nodes_explored"], 0, alg)
            self.assertGreater(s["coverage"]["distinct_visible_boards"], 0, alg)
            self.assertIn("nodes", s["stats"]["budget"], alg)

    def test_openings_hypergeometric_matches_bruteforce(self):
        deck = [1, 1, 2, 2, 3]
        brute = brute_force_distribution(deck, 2)
        self.assertAlmostEqual(sum(brute.values()), 1.0, places=12)
        for hand in ((1, 1), (1, 2), (1, 3), (2, 2), (2, 3)):
            self.assertAlmostEqual(probability(deck, hand), brute[hand], places=12)
        summary = summarize_openings([1, 1, 1, 2, 2, 3, 3, 4, 4, 5], 3)
        self.assertEqual(summary["normalized_sum"], 1.0)

    def test_ydk_reader_and_first_or_second_player(self):
        deck = load_ydk(Path(self.root) / "best_deck.ydk")
        report = validate_deck(deck, root=self.root)
        self.assertTrue(report["valid"])
        self.assertEqual(report["main"], 40)
        self.assertIn("warnings", report)
        spec = build_scenario(deck, seed=3, first_player=1)
        self.assertEqual(spec["self_player"], 1)
        res = drive_prefix2(spec, "optimized", [], root=self.root,
                            script_source="lua", strict_scripts=True)
        self.assertEqual(res["status"], "decision")
        self.assertEqual(res["prompt"]["player"], 1)

    def test_semantic_reuse_and_cache(self):
        cfg = SearchConfig(node_budget=40, time_budget=20.0, resource_eval="light")
        base = run_search(self.base, cfg, root=self.root)
        route = _pick_route(base["result"]["terminals"])
        self.assertIsNotNone(route)
        tmpl = template_from_prefix(route["prefix"])
        same = replay_template(self.base, tmpl, cfg, root=self.root)
        self.assertTrue(same["ok"])
        added = dict(self.base)
        added["hand"] = [CIRC, DDCROW] + FILLERS[:3]
        migrated = replay_template(added, tmpl, cfg, root=self.root)
        self.assertTrue(migrated["ok"], migrated.get("reason"))
        shifted = dict(added)
        shifted["hand"] = [DDCROW, CIRC] + FILLERS[:3]
        self.assertTrue(replay_template(shifted, tmpl, cfg, root=self.root)["ok"])
        removed = dict(self.base)
        removed["hand"] = [DDCROW] + FILLERS[:4]
        self.assertFalse(replay_template(removed, tmpl, cfg, root=self.root)["ok"])
        cache = OpeningCache()
        key = cache.key(self.base, cfg)
        cache.put(key, base["summary"])
        self.assertIsNotNone(cache.get(key))
        self.assertEqual(cache.hits, 1)

    def test_interference_windows_and_hidden_state(self):
        cfg = SearchConfig(node_budget=40, time_budget=20.0, resource_eval="light")
        base = run_search(self.base, cfg, root=self.root)
        route = _pick_route(base["result"]["terminals"])
        windows = collect_windows(self.base, route["prefix"], cfg, root=self.root)
        self.assertTrue(windows["windows"])
        w = windows["windows"][0]
        label = (w["reject_labels"] or w["choices"])[0]
        probe = probe_window(self.base, route["prefix"][:w["prefix_index"]],
                             0, label, cfg, root=self.root)
        self.assertTrue(probe["ok"], probe.get("reason"))
        vis = visible_state(probe["snapshot_before"], 0)
        self.assertEqual(vis["zones"]["1"]["hand"], [])
        self.assertNotIn("deck_order", vis)
        b = InterferenceBudget(1)
        self.assertTrue(b.allow())
        self.assertEqual(b.use(), 0)
        self.assertFalse(b.allow())
        with self.assertRaises(RuntimeError):
            b.use()

    def test_v2_static_probe_and_raw_snapshot_decode(self):
        r = static_probe(self.root)
        self.assertEqual(r["summary"]["found"], 9)
        self.assertGreater(r["summary"]["effects"], 0)
        self.assertEqual(r["summary"]["with_static_limits"], 9)
        logs = [{"message": "SNAP_RAW 1:1:2:[1,2,"},
                {"message": "SNAP_RAW 1:2:2:3]"}]
        self.assertEqual(decode_snap2_logs(logs), [1, 2, 3])

    def test_state_key_distinguishes_deck_order_and_opponent_hand(self):
        spec = make_scenario()
        spec.update({"hand": [CIRC], "deck": [SIGMA, FILLERS[0], FILLERS[1]],
                     "extra": [], "turn_limit": 1})
        res = drive_prefix2(spec, "optimized", [], root=self.root,
                            script_source="lua", strict_scripts=True)
        snap = res["snapshot"]
        p = res["prompt"]
        c = res["choices"]
        k0 = digest_key(state_key(snap, p, c, res["events"], (), 0, "optimized",
                                  tail=((),)))
        s1 = copy.deepcopy(snap)
        s1["deck_order"][0].reverse()
        k1 = digest_key(state_key(s1, p, c, res["events"], (), 0, "optimized",
                                  tail=((),)))
        self.assertNotEqual(k0, k1)
        s2 = copy.deepcopy(snap)
        s2["zones"]["1"]["hand"].append({"code": 123, "sequence": 0,
                                         "position": 2, "disabled": False,
                                         "fid": 999999})
        k2 = digest_key(state_key(s2, p, c, res["events"], (), 0, "optimized",
                                  tail=((),)))
        self.assertNotEqual(k0, k2)


if __name__ == "__main__":
    unittest.main()
