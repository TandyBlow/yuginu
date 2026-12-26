"""Single branch-probe record builder shared by env probe and rerun."""
from experiments.circular_v2.r258 import branch as BR
from experiments.circular_v2.r258 import counterfactual as CF
from experiments.circular_v2.r258 import env_probe_util as U


def base_record(s, route, hits):
    return {"seed": s["seed"], "windows": route["window_count"],
            "offered": bool(hits), "route_final_field":
            route["final_public"]["opp_mzone"],
            "route_final_szone": route["final_public"]["opp_szone"],
            "route_final_hand": route["final_public"]["opp_hand_count"]}


def branch_fields(spec, cid, route, w, starter_codes=None):
    branch = BR.execute_branch(spec, route["actions"], w["prefix_len"],
                               card_cid=cid, starter_codes=starter_codes)
    if not branch.get("ok"):
        return {"branch_error": branch.get("reason")}
    cmp = CF.compare(route["final_state"], branch, 0,
                     starter_codes=starter_codes)
    ms = cmp["mechanism"]
    ns = branch.get("events_summary") or {}
    self_player = int(spec.get("self_player", 0))
    our_links = [l for l in (ns.get("links") or ())
                 if l.get("controller") == self_player]
    our_act_neg = any(l.get("classification") == "activation_negated"
                      for l in our_links)
    our_eff_neg = any(l.get("classification") == "effect_negated"
                      for l in our_links)
    our_resolved = any(str(l.get("classification") or "").startswith(
        "resolved") for l in our_links)
    mech = {
        "our_draw_count": ms["our_draw_count"],
        "our_draw_codes": ms["our_draw_codes"],
        "summon_events": ms["opponent_summon_events"],
        "negated": bool(ms["negator_codes"] and
                        cid in (ms["negator_codes"] or ())),
        "negator_codes": ms["negator_codes"],
        "negated_codes": ms["negated_codes"],
        "activation_negated": ms["activation_negated"],
        "effect_negated": ms["effect_negated"],
        "summon_negated": ms["summon_negated"],
        "our_activation_negated": our_act_neg,
        "our_effect_negated": our_eff_neg,
        "our_effect_resolved": (not our_act_neg and
                                not our_eff_neg and our_resolved),
        "gy_to_removed": ms["gy_to_removed_codes"],
        "destroyed": ms["destroyed_or_removed_codes"],
    }
    rec = {
        "chosen": branch.get("chosen"), "window_step": w["step"],
        "window_prompt": w.get("prompt"), "window_idx": w.get("window_idx"),
        "prefix_len": w.get("prefix_len"),
        "legal_labels": w.get("legal_labels"),
        "public_hand_count": w.get("public", {}).get("opp_hand_count"),
        "chain": w.get("public", {}).get("chain"),
        "final_route_field": route["final_public"]["opp_mzone"],
        "fixed_route_status": branch.get("fixed_route_status"),
        "replan_status": branch.get("replan_status"),
        "outcome": cmp["outcome"], "same_endboard": cmp["same_endboard"],
        "observed_lost": cmp["observed_lost"],
        "observed_gained": cmp["observed_gained"],
        "retained": cmp["retained"], "unknown_ratio": cmp["unknown_ratio"],
        "opponent_resources": cmp["opponent_resources"],
        "our_resources": cmp["our_resources"],
        "mechanism": mech, "branch_steps": branch.get("steps"),
    }
    rec["has_impact"] = U.has_impact(rec)
    return rec
