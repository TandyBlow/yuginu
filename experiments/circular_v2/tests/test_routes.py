"""Primary route, branch goals, determinism and resource summaries."""
import unittest

from experiments.circular_v2.card_data import CIRC, SIGMA, DIA, FACT, LAP, RIBO
from experiments.circular_v2.replay import drive_prefix, entry_to_choice, make_entry
from experiments.circular_v2.solver import solve
from experiments.circular_v2.scenarios import make_scenario
from .common import solved, traced


class RouteTests(unittest.TestCase):
    def test_primary_route_and_resources(self):
        spec, res, tr = traced("primary")
        self.assertEqual(res["status"], "found")
        self.assertEqual(tr["goal"]["overlays"], sorted([CIRC, SIGMA, DIA]))
        final = tr["final"]
        self.assertEqual(final["turn_player"], 1)
        self.assertGreaterEqual(final["turn_count"], 2)
        self.assertEqual(final["hand_net"], -1)
        self.assertEqual(final["normal_summon_activity"], 0)
        self.assertIn(RIBO, [c["code"] for c in final["field"]])
        lap = next(c for c in final["field"] if c["code"] == LAP)
        self.assertEqual(set(lap["overlays"]), {CIRC, SIGMA, DIA})
        self.assertTrue(any(e["code"] == FACT for e in tr["activated"]))
        self.assertIn("remaining", tr)
        self.assertIn("engine_choices", tr["remaining"])
        self.assertIn("interference", tr)

    def test_branch_goals(self):
        spec, res, tr = traced("keep_normal_summon")
        self.assertEqual(res["status"], "found")
        self.assertEqual(tr["final"]["normal_summon_activity"], 0)
        spec, res, tr = traced("ringribo")
        self.assertEqual(res["status"], "found")
        self.assertIn(RIBO, [c["code"] for c in tr["final"]["field"]])
        spec, res, tr = traced("heatsoul_draw")
        self.assertEqual(res["status"], "found")
        self.assertEqual(tr["final"]["lp"][0], 6000)
        self.assertEqual(tr["final"]["hand_net"], 1)
        self.assertIn(LAP, [c["code"] for c in tr["final"]["field"]])
        self.assertTrue(tr["goal"]["goal"] == "heatsoul_draw")

    def test_replay_determinism(self):
        spec, res = solved("primary")
        prefix = res["solution"]["prefix"]
        a = drive_prefix(spec, "v2", prefix, goal="primary")
        b = drive_prefix(spec, "v2", prefix, goal="primary")
        self.assertEqual(a["status"], "goal")
        self.assertEqual(a["snapshot"], b["snapshot"])
        self.assertEqual([s["step"] for s in traced("primary")[2]["steps"]],
                         [s["step"] for s in traced("primary")[2]["steps"]])
        res2 = solve(make_scenario(), "primary", max_nodes=1000,
                     max_depth=180, timeout=20)
        labels = lambda r: [e["label"] for e in r["solution"]["prefix"]]
        self.assertEqual(labels(res), labels(res2))


if __name__ == "__main__":
    unittest.main()
