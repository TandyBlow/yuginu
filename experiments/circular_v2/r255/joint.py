"""Multi-tactic joint resource accounting and conflict checks."""
from collections import Counter

from . import incremental as INC, semantics as SM


def spec_from_tactic(tac):
    meta = tac.get("meta") or {}
    rm = meta.get("required_main") or {}
    re = meta.get("required_extra") or {}
    hr = Counter()
    for s in tac.get("H") or ():
        if s.get("cid") is not None:
            hr[int(s["cid"])] += 1
    steps = (tac.get("A") or {}).get("steps") or []
    step_cards, hopt, normal = [], [], False
    act_events = []
    for s in steps:
        c = s.get("card")
        if c is not None:
            step_cards.append(int(c))
        if s.get("op") == "normal_summon":
            normal = True
        if s.get("effect") is not None and c is not None:
            for a in SM.card_actions(int(c)):
                if a["eid"] == s.get("effect"):
                    k = str(a.get("hopt"))
                    if int(a.get("hopt_n") or 99) <= 1 and k not in hopt:
                        hopt.append(k)
    for x in tac.get("X") or ():
        if isinstance(x, dict):
            act_events.append(x.get("kind"))
        else:
            act_events.append(str(x))
    external = sorted(set(str(e) for e in act_events if e))
    consumed = []
    for c in set(step_cards):
        consumed.append(int(c))
    return {
        "id": tac.get("id"), "required_main": dict(rm),
        "required_extra": dict(re), "hand_req": dict(hr),
        "step_cards": sorted(set(step_cards)), "consumed": consumed,
        "hopt": sorted(set(hopt)), "normal_summon": normal,
        "external": external,
    }


def _union_req(specs, sum_consumed_shared=False):
    rm, re = Counter(), Counter()
    shared_consumed = set()
    if sum_consumed_shared and specs:
        used = Counter()
        for sp in specs:
            for c in sp.get("consumed") or ():
                used[int(c)] += 1
        shared_consumed = {c for c, n in used.items() if n > 1}
    for sp in specs:
        for k, n in (sp.get("required_main") or {}).items():
            k, n = int(k), int(n)
            if sum_consumed_shared and k in shared_consumed:
                rm[k] += n
            else:
                rm[k] = max(rm[k], n)
        for k, n in (sp.get("required_extra") or {}).items():
            k, n = int(k), int(n)
            re[k] = max(re[k], n)
    return rm, re


def joint_analysis(host, tac_a, tac_b):
    a = spec_from_tactic(tac_a)
    b = spec_from_tactic(tac_b)
    ca = INC.incremental(host, a["required_main"], a["required_extra"])
    cb = INC.incremental(host, b["required_main"], b["required_extra"])
    rm_u, re_u = _union_req([a, b])
    cu = INC.incremental(host, rm_u, re_u)
    rm_e, re_e = _union_req([a, b], sum_consumed_shared=True)
    ce = INC.incremental(host, rm_e, re_e)
    a_cards = set(int(k) for k in a["required_main"]) | \
        set(int(k) for k in a["required_extra"])
    b_cards = set(int(k) for k in b["required_main"]) | \
        set(int(k) for k in b["required_extra"])
    shared_cards = sorted(a_cards & b_cards)
    a_deck = set(int(k) for k in a["required_main"])
    b_deck = set(int(k) for k in b["required_main"])
    shared_deck_targets = sorted(a_deck & b_deck)
    shared_consumed = sorted(set(a["consumed"]) & set(b["consumed"]))
    hopt_conflict = sorted(set(a["hopt"]) & set(b["hopt"]))
    normal_conflict = bool(a["normal_summon"] and b["normal_summon"])
    timing_conflict = bool(a["external"] and b["external"] and
                           set(a["external"]) != set(b["external"]))
    flags = {
        "shared_physical_entity_consumed": shared_consumed,
        "hopt_competition": hopt_conflict,
        "normal_summon_competition": normal_conflict,
        "timing_or_external_conflict": timing_conflict,
        "shared_deck_targets": shared_deck_targets,
    }
    hard = bool(normal_conflict or hopt_conflict or timing_conflict)
    return {
        "a_id": a["id"], "b_id": b["id"],
        "c_a": ca, "c_b": cb, "c_union_build": cu, "c_union_exec": ce,
        "s_build": ca["c_total"] + cb["c_total"] - cu["c_total"],
        "s_exec_same_turn": ca["c_total"] + cb["c_total"] - ce["c_total"],
        "shared_cards": shared_cards,
        "shared_deck_targets": shared_deck_targets,
        "shared_consumed_cards": shared_consumed,
        "flags": flags,
        "joint_feasible_build": True,
        "joint_executable_same_turn": not hard and not shared_consumed,
        "replannable_joint_completion": cu["c_total"] <= 40,
    }


def pair_grid(host, tactics):
    out = []
    for i in range(len(tactics)):
        for j in range(i + 1, len(tactics)):
            out.append(joint_analysis(host, tactics[i], tactics[j]))
    return out
