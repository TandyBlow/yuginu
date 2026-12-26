"""Score-free counterfactual comparison for Δ_G and outcome classes."""
from experiments.circular_v2.r258 import capability_pred as CP


def _three_val(pass_val, branch_val, exhaustive=False):
    if pass_val is None or branch_val is None:
        return None, [None, None]
    fp = 1 if pass_val else 0
    if branch_val:
        fb = 1
    elif exhaustive:
        fb = 0
    else:
        return None, [fp - 1, fp]
    return fp - fb, [fp - fb, fp - fb]


def _side_view(state, player):
    pl = state["players"][str(player)]
    return {"hand": len(pl["hand"]), "gy": len(pl["grave"]),
            "removed": len(pl["banished"]), "mzone": len(pl["mzone"]),
            "szone": len(pl["szone"]), "extra": len(pl["extra"]),
            "extra_faceup": len(pl["extra_faceup"]),
            "overlays": sum(len(e.get("overlays") or ()) for e in pl["mzone"]),
            "deck_count": pl["deck_count"], "lp": pl["lp"]}


def mechanism_stats(branch, opp_player, our_player):
    ev = branch.get("events_summary") or {}
    events = branch.get("events") or []
    draws = ev.get("draws") or []
    draw_codes = []
    for d in draws:
        codes = d.get("codes") or d.get("code") or []
        if isinstance(codes, int):
            codes = [codes]
        if d.get("player") == our_player:
            draw_codes.extend(codes)
    sps = [e for e in events if e.get("kind") in
           ("spsummoning", "summoning")]
    sp_codes = [e.get("code") for e in sps]
    moves = ev.get("moves") or []
    destroyed = [m.get("code") for m in moves
                 if int((m.get("from") or {}).get("location") or 0) == 4 and
                 int((m.get("to") or {}).get("location") or 0) in (16, 32)]
    gy_to_removed = [m.get("code") for m in moves
                     if int((m.get("from") or {}).get("location") or 0) == 16
                     and int((m.get("to") or {}).get("location") or 0) == 32]
    neg = ev.get("negations") or {}
    return {
        "opponent_summon_events": len(sps), "opponent_summon_codes": sp_codes,
        "our_draw_count": len(draw_codes), "our_draw_codes": draw_codes,
        "destroyed_or_removed_codes": destroyed,
        "gy_to_removed_codes": gy_to_removed,
        "activation_negated": neg.get("activation_negated"),
        "effect_negated": neg.get("effect_negated"),
        "summon_negated": neg.get("summon_negated"),
        "negator_codes": neg.get("negator_codes"),
        "negated_codes": neg.get("negated_codes"),
    }


def compare(pass_state, branch, opp_player, our_player=None,
            pass_caps=None, branch_caps=None, starter_codes=None,
            exhaustive=False):
    our_player = opp_player ^ 1 if our_player is None else our_player
    pass_caps = pass_caps or CP.capability_set(
        pass_state, opp_player, starter_codes=starter_codes)
    branch_state = branch.get("final_state") or pass_state
    branch_caps = branch_caps or CP.capability_set(
        branch_state, opp_player, starter_codes=starter_codes)
    p_pred = pass_caps["predicates"]
    b_pred = branch_caps["predicates"]
    delta = {}
    for k in CP.PREDICATES:
        dv, interval = _three_val(p_pred.get(k), b_pred.get(k), exhaustive)
        delta[k] = {"pass": p_pred.get(k), "branch": b_pred.get(k),
                    "delta": dv, "interval": interval}
    observed_lost = sorted(k for k in CP.PREDICATES
                           if p_pred.get(k) is True and b_pred.get(k) is False)
    observed_gained = sorted(k for k in CP.PREDICATES
                             if p_pred.get(k) is False and b_pred.get(k) is True)
    retained = sorted(k for k in CP.PREDICATES
                      if p_pred.get(k) is True and b_pred.get(k) is True)
    unknown = sorted(k for k in CP.PREDICATES
                     if (p_pred.get(k) is None) != (b_pred.get(k) is None))
    same_sig = (pass_caps["field_codes"] == branch_caps["field_codes"] and
                pass_caps["szone_codes"] == branch_caps["szone_codes"] and
                pass_caps["hand_count"] == branch_caps["hand_count"] and
                pass_caps["gy_count"] == branch_caps["gy_count"] and
                pass_caps["lp"] == branch_caps["lp"])
    fixed_interrupted = branch.get("fixed_route_status") == "interrupted"
    has_output = bool(branch_caps["field_codes"] or
                      branch_caps["szone_codes"])
    if same_sig:
        outcome = "same_endboard"
    elif fixed_interrupted and has_output:
        outcome = ("interrupted_alternate_route" if observed_lost
                   else "interrupted_but_equivalent_output")
    elif observed_lost and has_output:
        outcome = "compromise_endboard"
    elif not has_output:
        outcome = "lost_output"
    elif observed_gained and not observed_lost:
        outcome = "unexpected_help"
    else:
        outcome = "partial_or_unknown"
    if branch.get("replan_status") == "budget_exhausted" and not has_output:
        outcome = "search_budget_exhausted"
    ps = _side_view(pass_state, opp_player)
    bs = _side_view(branch_state, opp_player)
    ours_p = _side_view(pass_state, our_player)
    ours_b = _side_view(branch_state, our_player)
    return {
        "outcome": outcome,
        "original_route_interrupted": fixed_interrupted,
        "fixed_route_status": branch.get("fixed_route_status"),
        "replan_status": branch.get("replan_status"),
        "same_endboard": same_sig,
        "pass_caps": pass_caps, "branch_caps": branch_caps,
        "delta_G": delta,
        "observed_lost": observed_lost, "observed_gained": observed_gained,
        "retained": retained, "unknown_predicates": unknown,
        "unknown_ratio": (len(unknown) / len(CP.PREDICATES)
                          if CP.PREDICATES else 0.0),
        "opponent_resources": {"pass": ps, "branch": bs,
                               "hand_delta": bs["hand"] - ps["hand"],
                               "gy_delta": bs["gy"] - ps["gy"],
                               "field_delta": bs["mzone"] - ps["mzone"],
                               "overlay_delta": bs["overlays"] - ps["overlays"],
                               "deck_delta": bs["deck_count"] - ps["deck_count"],
                               "lp_delta": bs["lp"] - ps["lp"]},
        "our_resources": {"pass": ours_p, "branch": ours_b},
        "mechanism": mechanism_stats(branch, opp_player, our_player),
        "endboard_shrunk": sorted(set(pass_caps["field_codes"]) -
                                  set(branch_caps["field_codes"])),
        "new_field_cards": sorted(set(branch_caps["field_codes"]) -
                                  set(pass_caps["field_codes"])),
    }
