"""Tests for R7 route stepwise replay, action completeness, and dedup."""
import unittest

from experiments.circular_v2.r7.core import ELF_CAND, ELF_ORIG, lucina_spec
from experiments.circular_v2.r7.route_checkpoints import (
    collect_route_checkpoints)
from experiments.circular_v2.r7.route_replay import replay_route
from experiments.circular_v2.state_key import board_key, canon_snap


def _min_snap(chain_id=1, chain_code=123):
    empty = {name: [] for name in
             ("hand", "mzone", "szone", "grave", "removed", "extra")}
    zones = {"0": {k: list(v) for k, v in empty.items()},
             "1": {k: list(v) for k, v in empty.items()}}
    return {
        "zones": zones, "deck_order": [[], []], "dyn_effects": {},
        "player_effects": {}, "flags": {}, "restrictions": {},
        "chain": [{"chain_id": chain_id, "code": chain_code,
                   "controller": 0, "location": 4, "sequence": 0,
                   "position": 1, "targets": [], "target_player": 0,
                   "target_param": 0}],
        "turn_player": 0, "turn_count": 1, "phase": 4, "lp": [8000, 8000],
        "deck_counts": [0, 0], "normal_summon_activity": [0, 0],
        "activity": [],
    }


class TestR7Route(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = lucina_spec(ELF_CAND)
        cls.rep = replay_route(ELF_CAND, write=False)
        cls.rep_orig = replay_route(ELF_ORIG, write=False)
        cls.cps = collect_route_checkpoints(deck_name=ELF_CAND)

    def test_route_stepwise_replay_candidate(self):
        self.assertTrue(self.rep["legal"])
        self.assertEqual(self.rep["steps_completed"], 16)
        self.assertGreaterEqual(self.rep["prompt_records"], 100)
        self.assertTrue(all(self.rep["checks"].values()))
        final = self.rep["final"]
        field = {x["code"] for x in final["self"]["mzone"]}
        sz = {x["code"] for x in final["self"]["szone"]
              if (x.get("position", 0) & 8) == 0}
        hand = {x["code"] for x in final["self"]["hand"]}
        self.assertTrue({50954680, 84815190} <= field)
        self.assertTrue({64491754, 24092792} <= sz)
        self.assertIn(56651978, hand)

    def test_original_deck_route_legal(self):
        self.assertTrue(self.rep_orig["legal"])
        self.assertEqual(self.rep_orig["steps_completed"], 16)
        self.assertTrue(all(self.rep_orig["checks"].values()))

    def test_action_completeness_and_pruning(self):
        cps = self.cps["checkpoints"]
        decisions = [c for c in cps if c["state_hash"]]
        self.assertEqual(len(decisions), 59)
        for cp in decisions:
            self.assertTrue(cp["present_raw"], cp["id"])
            self.assertTrue(cp["present_filtered"], cp["id"])
            self.assertIsNone(cp["pruned_reason"], cp["id"])
        hashes = {c["state_hash"] for c in decisions}
        self.assertEqual(len(hashes), 59)
        boards = {c["board_hash"] for c in decisions}
        self.assertEqual(len(boards), 35)
        self.assertTrue(any(
            c["rank_ordered"] and c["rank_ordered"] > 1 for c in decisions))
        self.assertFalse(self.cps["failures"])

    def test_state_dedup_ignores_engine_chain_id(self):
        a = _min_snap(chain_id=1)
        b = _min_snap(chain_id=999)
        c = _min_snap(chain_id=1, chain_code=456)
        self.assertEqual(canon_snap(a), canon_snap(b))
        self.assertNotEqual(canon_snap(a), canon_snap(c))
        self.assertEqual(board_key(a, [], (), 0), board_key(b, [], (), 0))

    def test_snapshot_has_expected_zone_owner(self):
        # sanity: state identity keeps player-specific zones
        a = _min_snap()
        b = _min_snap()
        b["zones"]["1"]["mzone"].append(
            {"code": 13597785, "sequence": 2, "position": 1,
             "disabled": 0, "overlays": []})
        self.assertNotEqual(canon_snap(a), canon_snap(b))


if __name__ == "__main__":
    unittest.main()
