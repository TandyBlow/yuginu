"""R25.1 unit tests: math oracle, probability, reached criterion, filters/materials, search."""
from experiments.circular_v2.r251 import actions as AC
from experiments.circular_v2.r251 import apply as AP
from experiments.circular_v2.r251 import bindings as B
from experiments.circular_v2.r251 import caps_state as CS
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F
from experiments.circular_v2.r251 import forward as FW
from experiments.circular_v2.r251 import materials as MT
from experiments.circular_v2.r251 import oracle as OR
from experiments.circular_v2.r251 import paths as P
from experiments.circular_v2.r251 import procedures as PR
from experiments.circular_v2.r251 import probability as PRB
from experiments.circular_v2.r251 import rule_summons as RS
from experiments.circular_v2.r251 import state as ST
from experiments.circular_v2.r251 import status as STAT


def test_math_oracle_a_to_z_matches_bruteforce():
    res = OR.run()
    bad = [r["name"] for r in res["results"] if not r["match"]]
    assert not bad, bad
    assert res["scenario_count"] == 27
    assert res["matches"] == 27


def test_reached_old_vs_new_counterexamples():
    rows = STAT.counterexamples()
    assert [r["old_reached"] for r in rows] == [True, True, True, True]
    assert [r["new_reached"] for r in rows] == [False, False, False, True]
    st = STAT.status_from_search({"terminals": [], "states_explored": 0},
                                 goal=None, mode="M3")
    assert set(STAT.STATUS_KEYS) <= set(st)
    assert st["goal_met"] is None


def test_probability_exact_and_exhaustive():
    small = {1: 2, 2: 3, 0: 5}
    cond = lambda c: c.get(1, 0) >= 1 and c.get(2, 0) >= 1
    a = PRB.condition_probability(small, cond, 3)
    b = PRB.exhaustive_probability(small, cond, 3)
    assert a["favorable_hands"] == b["favorable_hands"]
    p = PRB.condition_probability({1: 3, 0: 37},
                                  lambda c: c.get(1, 0) >= 1, 5)
    assert abs(p["probability"] - 0.3375506072874494) < 1e-12


def test_filter_setcode_and_thresholds():
    assert C.in_setcode(36521307, 0x132)
    assert not C.in_setcode(84192580, 0x132)
    f = {"setcards": [306]}
    assert F.match(C.meta(36521307), f)
    assert not F.match(C.meta(84192580), f)
    sp = PR.procedure(24842059)
    assert sp["filter"]["level_max"] == 4
    assert PR.procedure(39138610)["kind"] == "link"
    assert PR.procedure(92422871)["kind"] == "fusion"


def test_materials_against_engine_ground_truth():
    sp = PR.procedure(88021907)
    assert MT.check(88021907, [{"cid": 36521307}, {"cid": 27182739},
                               {"cid": 17946349}], spec=sp)["legal"]
    assert not MT.check(88021907, [{"cid": 36521307},
                                   {"cid": 27182739}], spec=sp)["legal"]
    assert not MT.check(88021907, [{"cid": 36521307}, {"cid": 27182739},
                                   {"cid": 13597785}], spec=sp)["legal"]
    link = PR.procedure(39138610)
    assert MT.check(39138610, [{"cid": c} for c in
                               (36521307, 27182739, 17946349, 16360142,
                                13597785)], spec=link)["legal"]
    assert not MT.check(39138610, [{"cid": c} for c in
                                   (36521307, 27182739, 17946349,
                                    16360142)], spec=link)["legal"]
    syn = PR.procedure(50954680)
    assert MT.check(50954680, [{"cid": 9742784}, {"cid": 16926971}],
                    spec=syn)["legal"]


def test_negated_exists_and_search_negation():
    a = next(x for x in AC.card_actions(27182739)
             if x["id"] == "27182739:e1")
    r = a["R"][0]
    assert r.get("negated") is True
    deck = P.read_ydk(P.R25_OUT / "decks/zhanji_r25_40_15.ydk")
    s = ST.new_state(deck, [36521307, 27182739, 17946349, 87804365,
                            14025912])
    bs, info = B.enumerate_bindings(s, a)
    assert bs, info


def test_rule_summon_apply_and_capability_profile():
    deck = P.read_ydk(P.R25_OUT / "decks/zhanji_r25_40_15.ydk")
    s = ST.new_state(deck, [])
    for cid in (36521307, 27182739, 17946349, 16360142):
        ST.remove_one(s, "DECK", cid)
        ST.add_to(s, "MZONE", cid)
    moves = RS.rule_summons(s, limit=64)
    xyz = [m for m in moves if m["target"] == 88021907]
    assert xyz
    ns = RS.apply_extra_summon(s, xyz[0])
    assert ns is not None and ns["mzone"][-1]["mats"]
    prof = CS.state_profile(ns)
    assert prof["impedance"] == 1 and prof["removal"] == 1
    st = STAT.status_from_search(
        {"terminals": [{"steps": [{"a": 1}], "profile": prof}],
         "states_explored": 1, "budget_exhausted": False,
         "frontier_remaining": 0, "goal_met": False, "goal": {"x": 1}},
        goal={"x": 1}, mode="M2")
    assert set(STAT.STATUS_KEYS) <= set(st)


def test_self_cost_release_removes_source():
    deck = P.read_ydk(P.R25_OUT / "decks/zhanji_r25_40_15.ydk")
    s = ST.new_state(deck, [])
    ST.add_to(s, "MZONE", 60303245)
    a = next(x for x in AC.card_actions(60303245)
             if x["id"] == "60303245:e1")
    assert any(c.get("self") for c in a["C"])
    bs, info = B.enumerate_bindings(s, a)
    assert bs, info
    ns, msg = AP.apply(s, a, bs[0])
    assert msg == "ok"
    assert not any(x["cid"] == 60303245 for x in ns["mzone"])


def test_forward_search_reaches_impedance_terminal():
    deck = P.read_ydk(P.R25_OUT / "decks/zhanji_r25_40_15.ydk")
    hand = [36521307, 27182739, 17946349, 87804365, 74652966]
    res = FW.search(deck, hand, budget_nodes=80, max_depth=10)
    assert res["states_explored"] > 0
    assert any(t["profile"]["impedance"] >= 1 for t in res["terminals"])
    st = STAT.status_from_search(res, goal={"impedance": 6, "discard": 1},
                                 mode="M2")
    assert st["budget_exhausted"] is True
    assert st["goal_met"] is False
