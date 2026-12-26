"""Regression tests for R25.10.2 concrete-hand solver and helpers."""
import json

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import hand_state as HST
from experiments.circular_v2.r25102 import interrupt_rebuild as IR
from experiments.circular_v2.r25102 import paths as P
from experiments.circular_v2.r25102 import virtual_validation as VV


def test_deck_availability_and_hand_validation():
    deck = {"main": [1, 1, 2, 3, 4], "extra": []}
    assert DK.deck_availability(deck, [1, 4]) == {1: 1, 2: 1, 3: 1}
    assert DK.validate_hand(deck, [1, 4]).get("ok")
    assert not DK.validate_hand(deck, [2, 2]).get("ok")


def test_state_valid_extra_and_deck_limits():
    st = HST.from_snapshot({"hand": {}, "field": {}, "grave": {},
                            "banished": {}, "szone": {}},
                           deck_used={7: 1}, extra_used={8: 1})
    dav = {7: 1}
    eav = {8: 1}
    assert HST.state_valid(st, dav, eav)
    st["deck_req"][7] = 2
    assert not HST.state_valid(st, dav, eav)
    st["deck_req"][7] = 1
    st["extra_req"][8] = 2
    assert not HST.state_valid(st, dav, eav)


def test_virtual_validation_all_cases():
    res = VV.run()
    assert res["passed"] == res["n_cases"]
    assert res["n_cases"] >= 20


def test_interrupt_rebuild_helpers():
    assert IR.executed_indices({"self_idx": 2, "self_started": True}) == [0, 1, 2]
    assert IR.executed_indices({"self_idx": 2, "self_started": False}) == [0, 1]
    diff = IR.zone_diff({"0": {"hand": [1], "grave": []}},
                        {"0": {"hand": [2], "grave": [1]}})
    assert "hand" in diff and "grave" in diff


def test_solve_hand_smoke_and_prefix():
    pool = DK.fresh_pool()
    deck, fillers = __import__(
        "experiments.circular_v2.r25102.experiment_util",
        fromlist=["component_deck"]).component_deck(extra_copies=2, counts=3)
    f = [int(c) for c in fillers[:4]]
    hand = [98567237] + f
    res = HS.solve_hand(
        pool, deck, hand,
        opts={"inert_cids": f, "inert_mode": "strict"},
        max_depth=4, max_expansions=60, time_limit=8.0, max_states=200,
        route_cap=1, experiment="test")
    assert res["n_states"] >= 1
    assert res["status"] in ("EXHAUSTED_COMPLETE", "DEPTH_BOUNDED",
                             "BUDGET_EXHAUSTED")


def test_verified_route_engine_if_present():
    import pytest
    path = P.OUT / "interrupt_routes.json"
    if not path.exists():
        pytest.skip("interrupt_routes.json not generated")
    from experiments.circular_v2.r25102 import engine_hand as EH
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    v = (doc.get("routes") or {}).get("WL")
    if not v or not v.get("verified_route"):
        pytest.skip("no verified WL route")
    ev = EH.verify_route(doc["deck"], v["hand"], v["verified_route"])
    assert ev.get("ok")
