from collections import Counter

from experiments.circular_v2.r255 import deckbuild as DB, incremental as INC
from experiments.circular_v2.r255 import pool_stages as ST, probability as PRB
from experiments.circular_v2.r255 import semantics as SM, synthesize_parts as SP


def test_r254_status_predicate_and_corrected_verification():
    bad = [
        {"statuses": []},
        {"statuses": ["engine_unverified"]},
        {"statuses": ["model_infeasible"]},
        {"statuses": ["witness_hand_missing"]},
        {"statuses": ["engine_verified", "pending"]},
        {"statuses": ["engine_verified"], "target_realized": True},
        {"statuses": ["engine_verified"], "target_realized": True,
         "full_sequence": True, "checks_all": False},
        {"statuses": ["engine_verified"], "target_realized": True,
         "full_sequence": True, "checks_all": True, "unclosed_steps": 1},
        {"statuses": ["engine_verified"], "error": "boom"},
        None,
    ]
    for ev in bad:
        assert SP.verified_evaluation(ev) is False
    assert SP.legacy_statuses_success({"statuses": ["engine_unverified"]})
    assert not SP.legacy_statuses_success({"statuses": []})
    ok = {"statuses": ["engine_verified"], "target_realized": True,
          "full_sequence": True, "checks_all": True, "unclosed_steps": 0}
    assert SP.verified_evaluation(ok) is True


def test_deck_validation_copy_limits_and_legal_40():
    legal = DB.build_deck({}, {})[0]["main"]
    v = DB.validate_counts(legal, [])
    assert v["ok"] is True and len(legal) == 40
    f = legal[0]
    bad = [f] * 4 + [c for c in legal if c != f][:36]
    assert DB.validate_counts(bad, [])["ok"] is False
    assert DB.validate_counts(legal[:-1], [], main_size=40)["ok"] is False


def test_semantics_foolish_filter_and_fighter_order():
    acts = SM.card_actions(81439173)
    assert acts and any(m["op"] == "send_to_grave" for a in acts
                        for m in a["moves"])
    ff = SM.card_actions(38339996)
    assert any(any(m["op"] == "summon_deck" for m in a["moves"])
               for a in ff)
    fighter = SM.card_actions(64612053)
    e3 = [a for a in fighter if a["eid"] == "e3"]
    assert e3 and [m["op"] for m in e3[0]["moves"]][:2] == [
        "draw", "discard_effect"]
    ofo = SM.card_actions(2295440)
    assert any(c.get("kind") for a in ofo for c in a.get("costs") or ())


def test_probability_exact_simple_deck():
    from math import comb
    dc = {100: 3, 200: 37}
    got = PRB.prob_has_any(dc, [100], 5)
    want = 1 - comb(37, 5) / comb(40, 5)
    assert abs(got["probability"] - want) < 1e-12
    r = PRB.prob_tactic(dc, {100: 1, 200: 1}, [100], {}, {}, 5)
    assert 0.0 < r["probability"] <= want + 1e-12


def test_incremental_slot_cost_and_swap():
    host = DB.build_deck({}, {})[0]
    inc = INC.incremental(host, {"81439173": 1, "30328508": 2}, {})
    assert inc["c_main"] == 3 and inc["c_extra"] == 0
    assert inc["must_remove_cards"] == 3
    plan = INC.add_remove_plan(host, {"81439173": 1, "30328508": 2}, {})
    assert plan["remove_needed"] == 3
    res = INC.mutate_host(host, add_main={"81439173": 1, "30328508": 2},
                          remove_main={str(x["cid"]): x["count"]
                                       for x in plan["suggested_remove"]})
    assert res["ok"] and len(res["deck"]["main"]) == 40
    assert Counter(res["deck"]["main"])[81439173] == 1


def test_frozen_pool_sources_and_order_deterministic():
    cands = [
        {"cards": [1, 2], "path": "A_hyperedge_materials"},
        {"cards": [3, 4], "path": "A_resource_chain",
         "relations": [{"provider": 3, "consumer": 4, "type": "pay_cost"}]},
        {"cards": [5, 6], "path": "A_relation", "relation": "target_demand",
         "provider": 5, "consumer": 6},
    ]
    assert [ST.source_of(c) for c in cands] == [
        "extra_material", "multi_step_resource_conversion",
        "triggered_effect_relation"]
    assert ST.order_candidates(cands, seed=255) == \
        ST.order_candidates(cands, seed=255)
    assert ST.semantic_compile(cands[0])["supported"] is False
