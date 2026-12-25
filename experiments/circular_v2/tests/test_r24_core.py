"""R24 unit tests: state model, virtual scenarios, conflicts, CF, pruning."""
import pytest

from experiments.circular_v2.r231 import decks as DK

from experiments.circular_v2.r24 import conflicts as CF
from experiments.circular_v2.r24 import counterfactual as CFT
from experiments.circular_v2.r24 import explain_zh as EZ
from experiments.circular_v2.r24 import model as MD
from experiments.circular_v2.r24 import model_checks as MC
from experiments.circular_v2.r24 import prune_validate as PV
from experiments.circular_v2.r24 import routes as RT
from experiments.circular_v2.r24 import semantic_status as SS
from experiments.circular_v2.r24 import solver as SV
from experiments.circular_v2.r24 import status as ST
from experiments.circular_v2.r24 import toy as T
from experiments.circular_v2.r24 import toy_state as TS
from experiments.circular_v2.r24 import transition as TR
from experiments.circular_v2.r24 import virtual_base as VB
from experiments.circular_v2.r24 import virtual_cards as VC
from experiments.circular_v2.r24 import virtual_scenarios as VS

C = VC.CIDS


@pytest.fixture(scope="module", autouse=True)
def _virtual():
    VC.register()
    yield
    VC.cleanup()


def _sc(sid):
    return next(s for s in VS.scenarios() if s["id"] == sid)


def _run(sc, depth=4, budget=100):
    deck = VC.deck(sc["deck_main"], sc["extra"])
    st = MD.build_state(deck, sc["hand"])
    res = SV.Solver(choice_cap=2).dfs(st, depth=depth, budget=budget)
    return deck, st, res


def _types(sc):
    _, st, _ = _run(sc)
    return set(CF.analyze(st)["by_type"])


def test_state_model_conservation_and_hand_validation():
    deck = VB.deck([C["S_NS_SEARCH"], C["BODY"], C["BODY"], C["BODY"],
                    C["TERM_TRAP"]])
    hand = [C["S_NS_SEARCH"], C["BODY"], C["BODY"], C["BODY"]]
    assert MC.validate_hand(deck, hand)["ok"]
    st = MD.build_state(deck, hand)
    assert MC.conservation(st)["ok"]
    assert MC.conservation(st)["total"] == 5
    assert st.deck.get(C["TERM_TRAP"]) == 1
    bad = MC.validate_hand(deck, hand + [C["HANDTRAP"]])
    assert not bad["ok"] and bad["missing_from_deck"] == {C["HANDTRAP"]: 1}
    with pytest.raises(ValueError):
        MD.build_state(deck, hand + [C["HANDTRAP"]])
    acts = SV.Solver(choice_cap=1)._expand(st)
    assert acts
    out = TR.step(st, acts[0])[0]["state"]
    assert MC.conservation(out)["ok"]


def test_same_name_entities_and_duplicate_consumption():
    deck = VB.deck([C["S_NS_SEARCH"], C["S_NS_SEARCH"], C["BODY"], C["BODY"]])
    st = MD.build_state(deck, [C["S_NS_SEARCH"], C["S_NS_SEARCH"],
                               C["BODY"], C["BODY"]])
    uids = [x["uid"] for x in st.hand]
    assert len(set(uids)) == len(uids) == 4
    assert len(SV.Solver(choice_cap=1)._expand(st)) == 2
    b3 = _sc("B3")
    deck = VC.deck(b3["deck_main"], b3["extra"])
    cf = CFT.analyze_hand(deck, b3["hand"], depth=3, budget=60,
                          choice_cap=1)
    assert [0, 1] in [sorted(x) for x in
                      cf["minimal_winning"]["terminal_interaction"]]
    assert cf["all_32_computed"] and len(cf["card_summary"]) == 5


def test_normal_summon_contention_and_extra_normal():
    assert "normal_summon_contention" in _types(_sc("A1"))
    a2 = _sc("A2")
    _, st, res = _run(a2)
    assert "normal_summon_contention" in set(CF.analyze(st)["by_type"])
    seen = any({C["S_NS_SEARCH"], C["S_NS_SUMMON"]} <=
               {a.get("cid") for a in (r.get("actions") or [])}
               for r in res["records"])
    assert seen


def test_hopt_contention_and_reveal_requirement():
    assert "hopt_contention" in _types(_sc("B2"))
    e2 = _sc("E2")
    _, st, res = _run(e2)
    kept = any(
        any(x["cid"] == C["E3_A"] for x in r["state"].mzone)
        and all(any(x["cid"] == k for x in r["state"].hand)
                for k in (C["E3_B"], C["E3_C"]))
        for r in res["records"])
    assert kept
    cf = CFT.analyze_hand(VC.deck(e2["deck_main"], e2["extra"]), e2["hand"],
                          depth=3, budget=60, choice_cap=1)
    assert [0, 1, 2] in [sorted(x) for x in
                         cf["minimal_winning"]["started"]]


def test_target_exhaustion_material_and_order():
    assert "deck_ss_target_exhaustion" not in _types(_sc("D1"))
    assert "deck_ss_target_exhaustion" in _types(_sc("D2"))
    f2 = _sc("F2")
    _, st, res = _run(f2)
    assert "extra_deck_restriction_conflict" in set(
        CF.analyze(st)["by_type"])
    assert any(any(x["cid"] == C["LINK1"] for x in r["state"].emz)
               for r in res["records"])
    f1 = _sc("F1")
    _, st, _ = _run(f1)
    conf = CF.analyze(st)
    assert "empty_field_condition_conflict" in conf["by_type"]
    assert any(c["avoidable_by_reorder"] for c in conf["conflicts"])


def test_cyclic_dependency_terminates(monkeypatch):
    a, b = 910002901, 910002902
    arch = VB.ARCH
    da = {"kind": "monster", "level": 4, "atk": 1500, "arch": arch,
          "attr": 1,
          "effects": {"e1": {"where": ("hand",), "cond": {},
                             "ops": [("self_ss",)], "hopt": "g:loopA",
                             "quick": False}},
          "triggers": [{"eid": "e2", "on": "summon", "where": ("field",),
                        "ops": [("summon_deck", b)], "hopt": None}]}
    db = {"kind": "monster", "level": 4, "atk": 1500, "arch": arch,
          "attr": 2,
          "effects": {"e1": {"where": ("hand",), "cond": {},
                             "ops": [("self_ss",)], "hopt": "g:loopB",
                             "quick": False}},
          "triggers": [{"eid": "e2", "on": "summon", "where": ("field",),
                        "ops": [("summon_deck", a)], "hopt": None}]}
    monkeypatch.setitem(TS.DEFS, a, da)
    monkeypatch.setitem(TS.DEFS, b, db)
    main = [a, b, a, b, a, b, C["BODY"]]
    t0 = T.start(main, [a, b], [])
    res = T.reach(t0, depth=3, budget=300)
    assert res["truncated"] is False
    assert len(res["states"]) >= 2


def test_random_resources_and_probability():
    from experiments.circular_v2.r24 import probability_base as PB
    v = PB.verify_small()
    assert v["ok"] and v["sum_prob"] == 1.0
    deck = VB.deck([C["RAND_MILL"]] + [C["BODY"]] * 4)
    st = MD.build_state(deck, [C["RAND_MILL"]] + [C["BODY"]] * 3)
    res = SV.Solver(choice_cap=1).dfs(st, depth=2, budget=40)
    assert any(r["path_stochastic"] for r in res["records"])
    h3 = _sc("H3")
    t0 = T.start(h3["deck_main"], h3["hand"], h3["extra"])
    assert len({T.signature(x) for x in T.reach(t0, depth=4, budget=100)
                ["states"]}) >= 2
    st2 = MD.build_state(VC.deck(h3["deck_main"], h3["extra"]), h3["hand"])
    res2 = SV.Solver(choice_cap=1).dfs(st2, depth=4, budget=100)
    assert any(r["state"].drawn > 0 for r in res2["records"])


def test_unknown_and_semantic_status():
    assert len(ST.STATUSES) == 9
    s = ST.from_search({"truncated": {"budget": True}}, abstract_positive=False)
    assert "budget_exhausted" in s["statuses"]
    for cid in (C["S_NS_SEARCH"], 36521307):
        cs = SS.card_semantic_status(cid)
        assert cs["name"] and cs["status"] in ("ok", "partial", "unsupported")
        assert isinstance(cs["effects_total"], int)


def test_search_pruning_validation():
    pv = PV.validate()
    assert pv["passed"] and pv["counterexamples"] == []
    assert pv["pairs_dominated"] > 0


def test_answer_isolation_and_routes():
    payload = {"hand_names": ["A", "B"], "best_steps": ["1. x"],
               "conflicts": [{"type": "normal_summon_contention",
                              "contested_resource": "ns",
                              "avoidable_by_reorder": False,
                              "genuine_incompatibility": True}],
               "usage": [{"name": "A", "uses": ["independent_starter"]}],
               "outcome_summary": "ok", "unknown": []}
    z1, z2 = EZ.hand_answer_zh(payload), EZ.hand_answer_zh(payload)
    assert z1 == z2 and "手牌：A、B" in z1 and "http" not in z1
    assert EZ.ACTION_ZH and EZ.CONFLICT_ZH["hopt_contention"]
    r = RT.analyze_routes(36521307, DK.load_deck("zhanji"),
                          {"hand": [36521307, 14558127]}, depth=2, budget=80)
    assert r["instances"] and r["instances"][0]["start_route_count"] >= 1
    assert "global_best_trace" in r
