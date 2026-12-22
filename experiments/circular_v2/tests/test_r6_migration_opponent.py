import unittest

from experiments.circular_v2.r5 import defaults
from experiments.circular_v2.r6.card_overlay import make_overlay_corpus
from experiments.circular_v2.r6.continuation import Driver, make_controlled_spec
from experiments.circular_v2.r6.core import (MATH_CAND, R6_RESULTS, load_r6_deck,
                                             read_json, root_path)
from experiments.circular_v2.r6.opponent_walls import (WALLS, load_opp_baseline,
                                                       pair_replay)
from experiments.circular_v2.r6.route_ops import op_from_step
from experiments.circular_v2.r6.route_runtime import migrate_one


class R6MigrationOpponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = root_path()
        cls.corpus = make_overlay_corpus(root=cls.root)
        cls.cfg = defaults.make_cfg(node_budget=8, time_budget=6.0)

    @classmethod
    def tearDownClass(cls):
        cls.corpus.close()

    def test_semantic_migration_real_engine_success_and_failure(self):
        deck = load_r6_deck(MATH_CAND, self.root)
        src = make_controlled_spec(
            deck, [55144522, 89631139, 89631139, 89631139, 89631139],
            opp_hand=[89631139] * 5)
        drv = Driver(src, self.root, self.corpus, cfg=self.cfg)
        try:
            raw, err = drv.raw()
            self.assertIsNone(err)
            choice = next(c for c in raw
                          if c["label"].startswith("activate:c55144522"))
            drv.respond(choice, "source_prefix")
            ent = drv.entries[-1]
        finally:
            drv.close()
        op = op_from_step("SELECT_IDLECMD", ent["label"], 0, 0)
        tgt = make_controlled_spec(
            deck, [89631139, 55144522, 89631139, 89631139, 89631139],
            opp_hand=[89631139] * 5)
        rec = migrate_one("index_shift_target", tgt, [op], self.cfg,
                          self.root, self.corpus)
        self.assertTrue(rec["success"], rec)
        self.assertEqual(rec["category"], "legal_migration_success")
        self.assertTrue(rec["index_shifts"])
        self.assertEqual(rec["core_errors"], [])
        self.assertTrue(any("c55144522" in x["label"] and
                            x["prompt"] == "SELECT_IDLECMD"
                            for x in rec["trace"]))
        bad = make_controlled_spec(deck, [89631139] * 5,
                                   opp_hand=[89631139] * 5)
        rec2 = migrate_one("missing_card_target", bad, [op], self.cfg,
                           self.root, self.corpus)
        self.assertFalse(rec2["success"])
        self.assertEqual(rec2["category"], "deck_missing_object")

    def test_opponent_wall_pair_replay_and_artifact(self):
        base = load_opp_baseline(self.root)
        self.assertEqual(len(base["prefix"]), 146)
        self.assertEqual(set(WALLS), {
            "empty", "math_core", "math_dragon_no_accord", "elf_base",
            "elf_unprotected", "elf_fuushi"})
        empty = pair_replay(base, "empty", self.root, self.corpus)
        self.assertTrue(empty["pair_replay_equal"])
        math = pair_replay(base, "math_core", self.root, self.corpus)
        self.assertTrue(math["pair_replay_equal"])
        blocked = pair_replay(base, "elf_unprotected", self.root, self.corpus)
        self.assertFalse(blocked["pair_replay_equal"])
        self.assertEqual(blocked["replay"]["step"], 0)
        d = read_json(R6_RESULTS / "opponent_impact.json")
        rows = {r["wall"]: r for r in d["rows"]}
        self.assertEqual(rows["empty"]["classification"],
                         "control_no_interference")
        self.assertGreaterEqual(rows["math_core"]["interference"]
                                ["chain_negated"], 1)
        self.assertIn("not_proven_prevented",
                      rows["math_core"]["classification"])
        self.assertEqual(rows["elf_unprotected"]["pair_failure"]["step"], 0)
        self.assertIn("budget", d["notes"])
        self.assertTrue(d["baseline_route"]["prefix_sha256"])


if __name__ == "__main__":
    unittest.main()
