"""Heuristic, quick-check and provenance helpers for planner."""
from .graph import build_resource_graph
from . import card_meta as CM
from .plan_state import (field_attack, _patterns_match, grave_extra_type_count)


def _quick_ok(edge, st):
    for r in list(edge.get("inputs_detail") or []) + \
            list(edge.get("consumes_detail") or []):
        k = r.get("kind")
        cnt = int(r.get("count") or 1)
        if k == "card":
            if (st["cards"].get(r.get("zone")) or {}).get(r.get("code"),
                                                          0) < cnt:
                return False
        elif k == "generic_card":
            if r.get("unmodeled"):
                return False
            zone = r.get("zone") or "mzone"
            pats = r.get("patterns") or []
            total = sum(n for code, n in
                        (st["cards"].get(zone) or {}).items()
                        if _patterns_match(code, pats))
            if r.get("absent"):
                if total > 0:
                    return False
            elif total < cnt:
                return False
        elif k == "deck_card":
            if st["deck"].get(r.get("code"), 0) < cnt:
                return False
        elif k == "deck_count":
            if sum(st["deck"].values()) < cnt:
                return False
        elif k == "normal_summon":
            if int(st.get("normal_summon", 0)) < cnt:
                return False
        elif k == "lp":
            if st["lp"] < int(r.get("amount") or r.get("count") or 0):
                return False
        elif k == "effect_use":
            if r.get("key") in (st.get("used_effects") or []):
                return False
    return True


def _grave_req(attack_profile):
    req = 0
    for code, obs in (attack_profile or {}).items():
        if not isinstance(obs, dict):
            continue
        base = int(CM.meta(code).get("atk") or 0)
        for ck, atk in (obs.get("battle_atk_by_grave_types") or {}).items():
            try:
                cnt = int(ck)
            except Exception:
                continue
            if cnt > 0 and int(atk or 0) > base:
                req = max(req, cnt)
    return req


def _potential_atk(st, attack_profile):
    if not attack_profile:
        return 0
    pot = {}
    for code, obs in attack_profile.items():
        if not isinstance(obs, dict):
            continue
        vals = [int(obs.get("max_battle_atk") or 0)]
        vals.extend(int(x or 0) for x in
                    (obs.get("battle_atk_by_grave_types") or {}).values())
        pot[code] = {"max_battle_atk": max(vals),
                     "battle_atk_by_grave_types": {}}
    return field_attack(st, pot)


def _progress(st, goal, attack_profile=None):
    k = (goal or {}).get("kind")
    score = 0.01 * sum((st["cards"].get("mzone") or {}).values())
    score += 0.002 * sum((st["cards"].get("hand") or {}).values())
    grave_codes = list((st["cards"].get("grave") or {}).keys())
    if k in ("lethal", "field_atk_min"):
        atk = field_attack(st, attack_profile)
        pot = _potential_atk(st, attack_profile)
        sl = float(goal.get("opp_lp", 8000)) if k == "lethal" else \
            float(goal.get("amount", 1))
        score += atk / 100.0 + st.get("damage_dealt", 0) / 100.0
        if pot > atk:
            score += 0.3 * (pot - atk) / 100.0
        req = _grave_req(attack_profile)
        if req > 0:
            gc = grave_extra_type_count(grave_codes)
            score += 15.0 * min(gc, req)
        if k == "lethal" and atk < sl and pot >= sl:
            score += 5.0
    elif k == "damage_min":
        score += st.get("damage_dealt", 0)
    elif k == "has_card":
        zone = goal.get("zone") or "mzone"
        score += 100 * (st["cards"].get(zone) or {}).get(goal.get("code"), 0)
    elif k == "resource":
        zone = goal.get("zone") or "mzone"
        pats = goal.get("patterns") or []
        for code, n in (st["cards"].get(zone) or {}).items():
            if _patterns_match(code, pats):
                score += n
    elif k == "grave_extra_types_min":
        gc = grave_extra_type_count(grave_codes)
        score += 10 * min(gc, int(goal.get("count", 1)))
    elif k == "extra_deck_summoned":
        score += 10 * sum(1 for c in (st["cards"].get("mzone") or {})
                          if CM.is_extra_deck(c))
    elif k == "negate_available":
        for code in (st["cards"].get("mzone") or {}):
            f = __import__(
                "experiments.circular_v2.r22.resources",
                fromlist=["feature"]).feature(code)
            if f.get("negate") or f.get("chain_negate"):
                score += 10
    elif k == "all_of":
        subs = goal.get("goals") or []
        score += sum(_progress(st, g, attack_profile) for g in subs)
    return score


def _edges_from(graph):
    if isinstance(graph, dict) and graph.get("edges") is not None:
        return graph["edges"]
    return build_resource_graph(graph or [])["edges"]


def _plan_provenance(steps):
    tags = []
    for s in steps:
        t = set()
        for sup in s.get("support") or []:
            if sup.get("tag"):
                t.add(sup.get("tag"))
        tags.append(t)
    common = set.intersection(*tags) if tags else set()
    pairs_common = []
    for i in range(len(tags)):
        for j in range(i + 1, len(tags)):
            pairs_common.append({
                "steps": [i, j],
                "common_tags": sorted(tags[i] & tags[j]),
            })
    return {
        "support_tags_by_step": [sorted(t) for t in tags],
        "common_support_tags": sorted(common),
        "pair_common_tags": pairs_common,
        "must_be_cross_trajectory": bool(tags) and len(common) == 0,
        "uses_failure_only_tactic": any(
            (s.get("n_fail_sources") or 0) > 0 and
            (s.get("n_win_sources") or 0) == 0 for s in steps),
    }
