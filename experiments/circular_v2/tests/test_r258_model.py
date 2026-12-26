from math import comb

from experiments.circular_v2.r258 import events_ext as EV
from experiments.circular_v2.r258 import handtrap as HT, prob as PR
from experiments.circular_v2.r258 import public_policy as PP, state_model as SM
from experiments.circular_v2.r18 import info as INFO


def test_prob_exact_counts():
    deck = {14558127: 3, 23434538: 1, 89631139: 36}
    p = PR.p_at_least(deck, [14558127, 23434538], 1)
    den = comb(40, 5)
    assert p["denominator"] == den
    assert p["numerator"] == den - comb(36, 5)
    d = PR.p_two_distinct_names(deck, [14558127, 23434538])
    assert d["numerator"] == (3 * 1 * comb(36, 3) +
                              3 * 1 * comb(36, 2) + 1 * 1 * 36)


def test_state_model_extra_and_token():
    snap = {"turn_count": 1, "lp": [8000, 8000], "deck_counts": [30, 30],
            "zones": {"0": {"hand": [], "mzone": [
                {"code": 73915052, "fid": 1, "position": 2, "sequence": 0}],
                "szone": [], "grave": [], "removed": [], "extra": [],
                "fzone": []}, "1": {"hand": [], "mzone": [], "szone": [],
                "grave": [], "removed": [], "extra": [
                    {"code": 66150724, "fid": 2, "position": 4,
                     "sequence": 0}], "fzone": []}}}
    st = SM.from_snapshot(snap)
    assert st["players"]["0"]["mzone"][0]["token"] is True
    assert len(st["players"]["1"]["extra_faceup"]) == 1
    assert len(st["players"]["1"]["extra"]) == 0


def test_events_prior_chain_attribution():
    ctx = [{"kind": "chain_activate", "code": 13597785, "controller": 0}]
    events = [
        {"kind": "chain_activate", "code": 14558127, "controller": 1},
        {"kind": "chain_disabled", "payload": "01"},
        {"kind": "chain_solved", "payload": "02"},
        {"kind": "chain_solved", "payload": "01"},
        {"kind": "chain_end"}]
    ev = EV.classify(ctx + events)
    neg = ev["negations"]
    assert 14558127 in neg["negator_codes"]
    assert 13597785 in neg["negated_codes"]
    ash_link = [l for l in ev["links"] if l["code"] == 14558127][0]
    assert ash_link["classification"].startswith("resolved")


def test_handtrap_generic_categories():
    ash = HT.capability(14558127)
    maxx = HT.capability(23434538)
    neg = HT.capability(32807846)
    assert ash["handtrap_like"] and ash["interference_effect"]
    assert "hand_activation_effect_negate" in ash["categories"]
    assert not maxx["interference_effect"]
    assert "draw" in maxx["categories"]
    assert neg["handtrap_like"] is False


def _snap():
    return {"turn_player": 0, "turn_count": 1, "phase": 4,
            "lp": [8000, 8000], "deck_counts": [30, 30],
            "zones": {"0": {"hand": [{"code": 13597785, "sequence": 0}],
                            "mzone": [], "szone": [], "grave": [],
                            "removed": [], "extra": []},
                      "1": {"hand": [{"code": 14558127, "sequence": 0},
                                     {"code": 23434538, "sequence": 1}],
                            "mzone": [], "szone": [], "grave": [],
                            "removed": [], "extra": []}},
            "chain": [{"code": 13597785, "controller": 0}],
            "deck_order": [[], []], "dyn_effects": {}, "player_effects": {},
            "flags": {}, "blocked_effects": []}


def test_public_policy_hidden_invariance():
    snap = _snap()
    legal = [{"label": "chain:0:c14558127"}, {"label": "no_chain"}]
    ctl = PP.public_control(snap, 1, "SELECT_CHAIN", legal,
                            [99999999], {"recent_event_kinds":
                                         ["chain_activate"]})
    assert ctl["public_digest_equal"] is True
    assert ctl["p0_agree"] is True and ctl["p1_agree"] is True
    assert ctl["p0_choice_1"] == "chain:0:c14558127"
