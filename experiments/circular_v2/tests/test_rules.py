"""Effect restrictions and empirical movement checks."""
import unittest

from experiments.circular_v2.card_data import (CIRC, DIA, FACT, HEAT, LAP,
                                                SIGMA, DDCROW)
from experiments.circular_v2.native_choices import choices
from experiments.circular_v2.native_duel import DuelSession
from experiments.circular_v2.replay import entry_to_choice
from .common import collected, traced


class RuleTests(unittest.TestCase):
    def test_sigma_material_detach_destination(self):
        ct = collected("primary")
        events = ct["steps"][-1]["events"]
        moves = [e for e in events if e["kind"] == "move" and e["code"] == SIGMA]
        self.assertTrue(any(e["to"]["location"] == 0x10 for e in moves))
        self.assertFalse(any(e["to"]["location"] == 0x20 for e in moves))
        tr = traced("primary")[2]
        lap = next(c for c in tr["final"]["field"] if c["code"] == LAP)
        self.assertIn(SIGMA, lap["overlays"])

    def test_set_trap_cannot_activate_same_turn(self):
        spec, res, tr = traced("primary")
        prefix = res["solution"]["prefix"]
        steps = tr["steps"]
        set_i = next(i for i, s in enumerate(steps)
                     if "sset:c87804365" in (s["choice"] or ""))
        target = None
        for j in range(set_i + 1, len(steps)):
            if steps[j]["delta"].get("turn"):
                break
            if steps[j]["prompt"] == "SELECT_IDLECMD":
                target = j
                break
        self.assertIsNotNone(target)
        session = DuelSession(spec, "v2")
        try:
            ev = session.advance()
            for ent in prefix[:target]:
                session.respond(entry_to_choice(ent))
                ev = session.advance()
            self.assertEqual(ev["kind"], "prompt")
            self.assertEqual(ev["prompt"]["name"], "SELECT_IDLECMD")
            labels = [c["label"] for c in choices(ev["prompt"])]
            self.assertIn("to_ep", labels)
            self.assertFalse(any(l.startswith("activate:c87804365")
                                 for l in labels))
            self.assertEqual(session.snapshot()[1], 1)
        finally:
            session.close()

    def test_once_per_turn_heat_and_granted_negate(self):
        events = collected("heatsoul_draw")["steps"][-1]["events"]
        turn, counts = 1, {}
        for e in events:
            if e["kind"] == "new_turn":
                turn += 1
                counts = {}
            elif (e["kind"] == "chain_activate" and e["code"] == HEAT
                  and e["desc_code"] == HEAT):
                counts[turn] = counts.get(turn, 0) + 1
        self.assertGreater(len(counts), 0)
        self.assertTrue(all(v == 1 for v in counts.values()))
        totals = []
        for e in events:
            if e["kind"] == "chain_activate" and e["code"] == HEAT:
                totals.append(e)
        self.assertEqual(len(totals), 2)
        ev2 = collected("opp_negate", "negate")["steps"][-1]["events"]
        granted = [e for e in ev2 if e["kind"] == "chain_activate"
                   and e["code"] == LAP and e["desc_code"] == DIA
                   and e["desc_index"] == 1]
        self.assertEqual(len(granted), 1)
        self.assertTrue(any(e["kind"] == "chain_activate"
                            and e["code"] == DDCROW for e in ev2))
        self.assertTrue(any(e["kind"] in ("chain_negated", "chain_disabled")
                            for e in ev2))

    def test_chain_prompt_parser_labels(self):
        tr = traced("heatsoul_draw")[2]
        labels = [s["choice"] or "" for s in tr["steps"]
                  if s["prompt"] == "SELECT_CHAIN"]
        self.assertTrue(any("c87804365" in l for l in labels))
        self.assertTrue(any("c61245672" in l for l in labels))
        self.assertFalse(any("c342985" in l for l in labels))
        self.assertTrue(any(e["code"] == CIRC for e in tr["activated"]))


if __name__ == "__main__":
    unittest.main()
