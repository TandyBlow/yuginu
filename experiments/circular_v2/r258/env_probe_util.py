"""Shared route/summary helpers for environment probes."""
from collections import Counter

from experiments.circular_v2.r258 import opp_samples as OS, routes as RT

NORMAL_FILLER = 89631139
RESCUE_TARGET = 37617348


def our_deck(include_rescue=False):
    deck = [NORMAL_FILLER] * 35
    if include_rescue:
        deck[0] = RESCUE_TARGET
    return deck


def our_extra(env):
    return [OS.load_env(env)["extra"][0]]


def summary_route(route, watch):
    offered = Counter()
    for w in route["windows"]:
        for lab in w.get("watch_hit_labels") or ():
            for cid in watch:
                if f"c{int(cid)}" in lab:
                    offered[str(cid)] += 1
    return {
        "steps": route["steps"], "stop_reason": route["stop_reason"],
        "truncated": route["truncated"], "windows": route["window_count"],
        "offered": dict(offered), "action_sig": route["action_sig"],
        "final_opp_field": route["final_public"]["opp_mzone"],
        "final_opp_szone": route["final_public"]["opp_szone"],
        "final_opp_hand_count": route["final_public"]["opp_hand_count"],
        "final_opp_gy": route["final_public"]["opp_grave"],
        "final_opp_extra_faceup": route["final_public"]["opp_extra_faceup"],
        "final_lp": route["final_public"]["lp"],
        "summons": len(route["events_summary"]["summons"]),
        "negations": route["events_summary"].get("negations", {}),
        "window_prompt_types": dict(Counter(w.get("prompt")
                                            for w in route["windows"])),
        "window_records": route["windows"] if route["window_count"] <= 30
        else route["windows"][:30],
    }


def route_group(env, group, samples, include_rescue=False):
    out = []
    hand_base = list(group)
    while len(hand_base) < 5:
        hand_base.append(NORMAL_FILLER)
    for s in samples:
        spec = OS.spec_for(s, hand_base, our_deck(include_rescue),
                           our_extra(env))
        route = RT.drive_route(spec, watch_cids=group, record_all_windows=True,
                               collect_actions=False)
        rec = summary_route(route, group)
        rec["seed"] = s["seed"]
        rec["our_hand"] = hand_base
        rec["opponent_hand"] = list(s["hand"])
        out.append(rec)
    return out


def has_impact(rec):
    opp = rec.get("opponent_resources") or {}
    ours = rec.get("our_resources") or {}
    ms = rec.get("mechanism") or {}
    op, ob = opp.get("pass") or {}, opp.get("branch") or {}
    mp, mb = ours.get("pass") or {}, ours.get("branch") or {}
    opp_changed = any(op.get(k) != ob.get(k) for k in
                      ("hand", "gy", "removed", "mzone", "szone", "extra",
                       "extra_faceup", "overlays", "deck_count", "lp"))
    our_gain = any(mb.get(k, 0) > mp.get(k, 0) for k in
                   ("mzone", "szone", "extra", "extra_faceup", "lp"))
    return bool(rec.get("outcome") != "same_endboard" or
                (ms.get("our_draw_count") or 0) > 0 or opp_changed or
                our_gain or rec.get("observed_gained"))


def aggregate_card(rec):
    samples = rec["samples"]
    n = len(samples)
    off = sum(1 for x in samples if x.get("offered"))
    br = [x for x in samples if x.get("outcome")]
    resolved = sum(1 for x in br if (x.get("mechanism") or {}).get(
        "our_effect_resolved", not (x.get("mechanism") or {}).get("negated")))
    act_ok = sum(1 for x in br if not (x.get("mechanism") or {}).get(
        "our_activation_negated"))
    zero = sum(1 for x in br if (x.get("mechanism") or {}).get(
        "our_effect_resolved", not (x.get("mechanism") or {}).get("negated"))
        and not x.get("has_impact"))
    same = sum(1 for x in br if x.get("same_endboard"))
    inter = sum(1 for x in br if x.get("fixed_route_status") == "interrupted")
    lost = sum(1 for x in br if x.get("observed_lost"))
    gained = sum(1 for x in br if x.get("observed_gained"))
    impact = sum(1 for x in br if x.get("has_impact"))
    draws = sum((x.get("mechanism") or {}).get("our_draw_count", 0)
                for x in br)
    unk = sum(x.get("unknown_ratio", 0.0) for x in br)
    return {
        "cid": rec["cid"], "n_samples": n, "offered_samples": off,
        "branch_samples": len(br),
        "P_legal_route": off / n if n else None,
        "activation_success_rate": act_ok / len(br) if br else None,
        "resolve_rate": resolved / len(br) if br else None,
        "zero_benefit_rate": zero / len(br) if br else None,
        "same_endboard_rate": same / len(br) if br else None,
        "interrupt_rate": inter / len(br) if br else None,
        "loss_rate": lost / len(br) if br else None,
        "gain_rate": gained / len(br) if br else None,
        "impact_rate": impact / len(br) if br else None,
        "draw_total": draws, "mean_unknown_ratio": unk / len(br) if br else None,
    }
