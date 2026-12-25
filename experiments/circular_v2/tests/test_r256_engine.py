from collections import Counter

from experiments.circular_v2.r256 import paths as P, pools as PO
from experiments.circular_v2.r256 import replay as RP, verify as VF


def _tactics():
    return P.read_json(P.OUT / "tactics" / "small.json")["tactics"]


def _run_deck(name):
    rr = P.read_json(P.OUT / "runs" / ("%s.json" % name))
    main = [int(c) for c, n in sorted(rr["main_counts"].items())
            for _ in range(int(n))]
    extra = [int(c) for c, n in sorted(rr["extra_counts"].items())
             for _ in range(int(n))]
    return main, extra


def test_target_g3_tactic_engine_reverify():
    ts = _tactics()
    t = next(t for t in ts if t["source"] == "r253" and
             (t.get("goal") or {}).get("target") == 88021907)
    out = VF.verify_tactic(t)
    assert out["ok"], out.get("engine")
    eng = out["engine"]
    assert eng["ok"] and eng["g1_legal_xyz"] and eng["g2_material_condition"]
    assert eng["g3_granted_negate"] and eng["target_survived_probe"]


def test_r255_tactic_witness_engine_reverify():
    ts = _tactics()
    t = next(t for t in ts if t["source"] == "r255" and
             t.get("engine_verified"))
    out = VF.verify_tactic(t)
    assert out["ok"], out.get("engine")
    assert out["engine"]["checks_all"]


def test_natural_hand_replay_on_program_a_deck():
    main, extra = _run_deck("exp_A_target_laplace")
    ts = _tactics()
    val = P.read_json(P.OUT / "validation" / "program_A.json")
    rep = val["representative_hands"]["pseudo_one_start"]
    hand = rep["hand"]
    deck = RP.deck_dict(main, extra)
    mc, ec = Counter(main), Counter(extra)
    hits = RP.ordered_hits(ts, mc, ec, hand)
    assert hits, "natural hand should have at least one feasible tactic"
    t = next(t for t in ts if t["id"] == rep["tactic_id"])
    asg = RP.feasible_for_hand(t, mc, ec, hand)
    assert asg is not None
    ev = RP.replay_tactic(t, deck, hand, asg)
    assert ev["ok"], ev.get("error") or ev.get("mismatch")
    assert ev["final_zones"]["mzone"] is not None
