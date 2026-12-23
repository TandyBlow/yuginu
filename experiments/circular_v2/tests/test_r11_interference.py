"""R11 tests: legal-info policies, prefix replay, interference probing."""
import json

from experiments.circular_v2.r8 import core
from experiments.circular_v2.r9 import specs
from experiments.circular_v2.r11 import interference as IF, policies as POL
from experiments.circular_v2.r11 import prefix_runner as PR, semantics_r11
from experiments.circular_v2.r11 import suppression as SUP


def _snap(opp_hand, deck_order):
    return {
        "turn_player": 1, "turn_count": 2, "phase": 4, "lp": [8000, 8000],
        "deck_counts": [30, 30], "deck_order": [deck_order, deck_order],
        "zones": {
            "0": {"mzone": [{"code": 84815190, "sequence": 0,
                             "position": 1}],
                  "szone": [], "hand": [], "grave": [], "removed": [],
                  "extra": []},
            "1": {"mzone": [], "szone": [],
                  "hand": [{"code": c, "sequence": i, "position": 10}
                           for i, c in enumerate(opp_hand)],
                  "grave": [], "removed": [], "extra": []}},
        "chain": [],
    }


def test_public_state_hides_hidden_information():
    a = POL.public_state(_snap([111, 222], [333]))
    b = POL.public_state(_snap([444], [555, 666]))
    assert "opp_hand_codes" not in a and "deck_order" not in a
    assert a["opp_hand_count"] == 2 and b["opp_hand_count"] == 1
    assert a["my_field"] == [84815190]
    c = POL.public_state(_snap([444, 555], [666]))
    assert c == a


def test_public_policy_same_decision_across_hidden_states():
    raw = [{"kind": "i", "label": "chain:1:c24092792:d:8:1", "value": 1},
           {"kind": "i", "label": "no_chain", "value": -1}]
    prompt = {"name": "SELECT_CHAIN", "player": 0}
    logs = []
    for snap in (_snap([111, 222], [333]), _snap([444, 555], [666])):
        pol = POL.ResponsePolicy(mode="first_legal", budget=1)
        c = pol(prompt, raw, snap, None, None)
        logs.append((c["label"], POL.public_info_signature(pol.log)))
    assert logs[0][0] == logs[1][0] == "chain:1:c24092792:d:8:1"
    assert logs[0][1] == logs[1][1]


def test_response_options_exclude_decline():
    raw = [{"label": "no_chain"}, {"label": "chain:0:c1:d"},
           {"label": "no:c2"}]
    assert [c["label"] for c in POL.response_options("SELECT_CHAIN", raw)] \
        == ["chain:0:c1:d"]


def test_empty_field_prefix_replay_deterministic():
    semantics_r11.apply()
    sp = specs.natural_spec(core.ELF_CAND, 900000)
    sp = dict(sp)
    sp["opp_hand"] = [97556336, 97556336]
    sp["opp_deck"] = [59581480] * 30
    res = PR.build_opening_turn(sp, [], {"field": [0]}, {},
                                script_source="lua")
    assert res["end_status"] == "opponent_main"
    assert not res["snap"]["zones"]["0"]["mzone"]
    rp = PR.replay_prefix(sp, res["actions"], script_source="lua")
    try:
        assert rp["ok"], rp
        assert rp["snap"]["zones"] == res["snap"]["zones"]
    finally:
        session = rp.get("session")
        if session is not None:
            session.close()
        if rp.get("owns_corpus") and hasattr(rp.get("corpus"), "close"):
            rp["corpus"].close()


def test_suppression_summary_bounds_math():
    rows = [
        {"a_verified": True, "budgets": {
            "0": {"solved": True, "outcome": "verified",
                  "replanned_success": False, "policy_used": 0},
            "1": {"solved": False, "outcome": "interrupted",
                  "replanned_success": False, "policy_used": 1}}},
        {"a_verified": True, "budgets": {
            "0": {"solved": False, "outcome": "interrupted_by_board",
                  "replanned_success": False, "policy_used": 0},
            "1": {"solved": False, "outcome": "interrupted",
                  "replanned_success": False, "policy_used": 1}}},
        {"a_verified": False, "outcome_class": "search_incomplete"},
    ]
    s = SUP.summarize(rows)
    assert s["a_lower"] == round(2 / 3, 6)
    assert s["a_upper"] == 1.0
    assert s["budgets"]["0"]["rate"] == 0.5
    assert s["budgets"]["0"]["suppression_lower"] <= s["budgets"]["0"][
        "suppression_point"]
