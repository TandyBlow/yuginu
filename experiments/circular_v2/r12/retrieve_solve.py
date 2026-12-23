"""Solve one target effect into conjunctive route options."""
from . import retrieve_base as B
from .retrieve_route import _pick_options, _choice_brief, _route_rank, _route_flags

_SKIP_REQ = {"event_reason"}
_MAX_ROUTES = 120


def effect_goals(eff):
    seen, goals = set(), []
    for r in eff.get("requirements") or ():
        if r.get("kind") in _SKIP_REQ:
            continue
        k = B.goal_key(r)
        if k in seen:
            continue
        seen.add(k)
        goals.append(r)
    return goals


def solve_effect(ret, card_id, eff, depth, max_routes=_MAX_ROUTES):
    goals = effect_goals(eff)
    eid = eff.get("effect_id")
    root = "target:%s:%s" % (card_id, eid)
    sols, goal_info = [], []
    for g in goals:
        res = ret.solve_goal(g, side="self", depth_left=depth,
                             owner_card=card_id, abs_depth=0, root_goal=root)
        opts = [o for o in res.get("options") or ()
                if o.get("satisfied", True)]
        goal_info.append({"goal_key": B.goal_key(g),
                          "goal": B.goal_brief(g),
                          "n_options": len(opts),
                          "reason": res.get("reason")})
        sols.append(opts)
    if not sols:
        return [], goal_info
    n = len(sols)
    per = 1
    while per < 4 and (per + 1) ** n <= max_routes:
        per += 1
    picked = [_pick_options(sol, per) for sol in sols]
    for pick, info in zip(picked, goal_info):
        info["per_goal"] = per
        info["kept"] = pick
    combos = [()]
    for keep in picked:
        if not keep:
            combos = []
            break
        nxt = []
        for prefix in combos:
            for o in keep:
                nxt.append(prefix + (o,))
                if len(nxt) >= max_routes:
                    break
            if len(nxt) >= max_routes:
                break
        combos = nxt
    routes = []
    for combo in combos:
        merged = B.merge_metrics(*[c.get("metrics") for c in combo])
        providers = sorted({p for c in combo
                            for p in (c.get("providers") or ())})
        depth_max = max([0] + [int(c.get("depth") or 0) for c in combo])
        reqs = []
        for info, c in zip(goal_info, combo):
            reqs.append({"goal_key": info["goal_key"],
                         "goal": info["goal"],
                         "n_options": info["n_options"],
                         "chosen": _choice_brief(c)})
        sat = all(c.get("satisfied", True) for c in combo)
        route = {
            "target_card_id": int(card_id),
            "target_card_name": ret.meta(card_id).get("name"),
            "effect_id": eid, "effect_kind": eff.get("kind"),
            "effect_mandatory": eff.get("mandatory"),
            "effect_span": eff.get("span"),
            "satisfied": sat, "metrics": merged,
            "providers": providers, "depth": depth_max,
            "requirements": reqs,
            "approximations": sorted({
                n for n in (merged.get("notes") or ())
                if "approximate" in str(n)}),
            "unverified_conditions": sorted({
                n for n in (merged.get("notes") or ())
                if str(n).startswith("unverified_predicate")}),
            "unresolved": list(merged.get("unresolved") or ()),
            "has_transform": any(
                bool(c.get("transform")) or c.get("status") == "transform"
                for c in combo),
        }
        routes.append(route)
    routes.sort(key=_route_rank)
    dedup, seen = [], set()
    for r in routes:
        sig = (r["effect_id"], tuple(r["providers"]),
               tuple(sorted(r["metrics"]["hand_cards"], key=str)),
               r["metrics"]["turns"],
               json_sig(r["requirements"]))
        if sig in seen:
            continue
        seen.add(sig)
        dedup.append(r)
    for r in dedup:
        r["flags"] = _route_flags(r, dedup)
    return dedup[:max_routes], goal_info


def json_sig(obj):
    import json
    return json.dumps(obj, sort_keys=True, default=str)[:2000]
