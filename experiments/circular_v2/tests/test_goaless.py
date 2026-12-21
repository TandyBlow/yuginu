"""Regression tests for goal-less search, pruning, and resource accounting."""
import ast
import json
import unittest
from pathlib import Path

from experiments.circular_v2.card_data import CIRC, SIGMA, DIA, RIBO, NINE
from experiments.circular_v2.choice_filter import p0_legal_choices
from experiments.circular_v2.goaless_analysis import board_sig, pareto
from experiments.circular_v2.goaless_search import explore_goaless
from experiments.circular_v2.resource_flows import event_flows
from experiments.circular_v2.resource_model import realized_features, CardMeta
from experiments.circular_v2.scenarios import make_scenario
from experiments.circular_v2.state_key import state_key, tail_ctx
from experiments.circular_v2.native_duel import find_root

PKG = Path(__file__).resolve().parents[1]
SEARCH_FILES = ("goaless_engine.py", "goaless_search.py", "goaless_options.py",
                "goaless_records.py", "goaless_parallel.py", "state_key.py",
                "resource_model.py", "resource_flows.py", "resource_meta.py",
                "potential.py", "choice_filter.py")


def _tiny_spec(hand, deck, extra, turn_limit=1):
    spec = make_scenario()
    spec.update({"hand": hand, "deck": deck, "extra": extra, "turn_limit": turn_limit})
    return spec


class GoalessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = find_root()
        cls.t1 = _tiny_spec([CIRC], [SIGMA], [])
        cls.t3 = _tiny_spec([SIGMA], [DIA], [RIBO])

    def test_tail_context_distinguishes_hidden_pending_response(self):
        snap = {"x": 1}
        prompt = {"raw_payload_hex": "00", "name": "SELECT_POSITION", "type": 19}
        p1 = [{"pt": "SELECT_PLACE", "kind": "b", "value": "000400",
               "label": "place:0/4/0"}]
        p2 = [{"pt": "SELECT_PLACE", "kind": "b", "value": "000402",
               "label": "place:0/4/2"}]
        k1 = state_key(snap, prompt, [], [], (), 0, "conservative",
                       tail=tail_ctx(p1))
        k2 = state_key(snap, prompt, [], [], (), 0, "conservative",
                       tail=tail_ctx(p2))
        self.assertNotEqual(k1, k2)
        self.assertEqual(tail_ctx(p1), tail_ctx(list(p1)))

    def test_t3_dedup_matches_exhaustive_and_order(self):
        base = explore_goaless(self.t3, mode="conservative", dedup_states=False,
                               max_nodes=50000, timeout=60, root=self.root,
                               collect_snapshots=True, measure_memory=False)
        opt = explore_goaless(self.t3, mode="optimized", max_nodes=50000,
                              timeout=60, root=self.root, collect_snapshots=True,
                              measure_memory=False)
        nat = explore_goaless(self.t3, mode="optimized", max_nodes=50000,
                              timeout=60, root=self.root, order="natural",
                              collect_snapshots=True, measure_memory=False)
        s_base = {board_sig(t) for t in base["terminals"] if t.get("snapshot")}
        s_opt = {board_sig(t) for t in opt["terminals"] if t.get("snapshot")}
        s_nat = {board_sig(t) for t in nat["terminals"] if t.get("snapshot")}
        self.assertTrue(s_base)
        self.assertEqual(s_base, s_opt)
        self.assertEqual(s_base, s_nat)
        self.assertEqual(base["stats"]["budget"], [])
        self.assertEqual(opt["stats"]["budget"], [])

    def test_unselect_symmetry_pruning_keeps_only_ascending_repick(self):
        c0 = {"code": 27182739, "info": {"player": 0, "location": 4,
                                          "sequence": 0}}
        c1 = {"code": 27182739, "info": {"player": 0, "location": 4,
                                          "sequence": 1}}
        prompt = {"type": 26, "name": "SELECT_UNSELECT_CARD",
                  "select": [c1], "unselect": [c0],
                  "finishable": False, "cancelable": True}
        spec = {"forbidden": set(),
                "symmetry_prune": {"unselect": True, "position": False,
                                   "place": False}}
        kept, meta = p0_legal_choices(prompt, spec)
        labels = [c["label"] for c in kept]
        self.assertEqual(meta["symmetry_pruned"], 1)
        self.assertTrue(any(l.startswith("unselect_pick:") and l.endswith(":i0")
                            for l in labels))
        self.assertFalse(any(l.startswith("unselect_pick:") and l.endswith(":i1")
                             for l in labels))
        self.assertIn("cancel", labels)

    def test_resource_accounting_transfer_not_creation(self):
        res = explore_goaless(self.t1, mode="conservative", dedup_states=False,
                              max_nodes=1000, timeout=60, root=self.root,
                              collect_snapshots=True, measure_memory=False)
        meta = CardMeta(str(Path(self.root) / "cards.cdb"))
        try:
            moved = [t for t in res["terminals"]
                     if t.get("snapshot") and t["features"]["field_monsters"] > 0
                     and t["features"]["hand_count"] < 5]
            self.assertTrue(moved)
            t = moved[0]
            f = realized_features(res["initial"], t["snapshot"], [], meta)
            self.assertGreaterEqual(f["distinct_cards_accessed"], 1)
            self.assertEqual(t["features"]["field_monsters"],
                             len(t["snapshot"]["zones"]["0"]["mzone"]))
        finally:
            meta.close()

    def test_event_flows_classifies_moves(self):
        def mv(fr, to, reason):
            return {"kind": "move", "code": 1,
                    "from": {"location": fr, "player": 0},
                    "to": {"location": to, "player": 0}, "reason": reason}
        events = [{"kind": "draw", "player": 0, "count": 1},
                  mv(1, 2, 0), mv(1, 16, 0), mv(16, 4, 0),
                  mv(2, 4, 0x800),
                  {"kind": "chain_activate", "controller": 1, "code": 5,
                   "desc_code": 5, "desc_index": 0, "location": 2,
                   "sequence": 0}]
        flow = event_flows(events)
        self.assertEqual(flow["draw"][0], 1)
        self.assertEqual(flow["search"], 1)
        self.assertEqual(flow["mill"], 1)
        self.assertEqual(flow["revive"], 1)
        self.assertEqual(flow["hand_summon"], 1)
        self.assertEqual(flow["opponent_activations"], 1)

    def test_pareto_dominance(self):
        items = [
            {"features": {"hand_count": 1, "field_monsters": 1}},
            {"features": {"hand_count": 2, "field_monsters": 1}},
            {"features": {"hand_count": 2, "field_monsters": 2}},
        ]
        # Only use the first two coordinates through custom keys.
        p = pareto([{"features": {"hand_count": x["features"]["hand_count"],
                                  "field_monsters": x["features"]["field_monsters"]}}
                    for x in items], keys=("hand_count", "field_monsters"))
        self.assertEqual(p["frontier_size"], 1)
        self.assertEqual(p["dominated_indices"], [0, 1])

    def test_search_modules_have_no_goal_or_card_special_cases(self):
        forbidden_imports = {"goals", "solver", "experiment_cases"}
        for name in SEARCH_FILES:
            src = (PKG / name).read_text(encoding="utf-8")
            tree = ast.parse(src)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    mod = (node.module or "").split(".")[-1]
                    self.assertNotIn(mod, forbidden_imports, f"{name} imports {node.module}")
                if isinstance(node, ast.Constant) and isinstance(node.value, int):
                    self.assertNotIn(node.value, set(NINE), f"{name} hardcodes card {node.value}")
            self.assertNotIn("results.json", src)
            self.assertNotIn("goals.py", src)


if __name__ == "__main__":
    unittest.main()
