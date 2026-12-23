"""Trap-readiness and cost provider options."""
from . import retrieve_base as B
from . import retrieve_ops as O


def _trap_ready_option(ret, goal, entry, ps, abs_depth, stack, root_goal,
                       depth_left, note=None):
    opts = O.make_provider_option(
        ret, entry, ps, goal, depth_left, abs_depth + 1, stack, root_goal)
    for o in opts:
        if note:
            o.setdefault("metrics", B.empty_metrics())
            o["metrics"]["notes"].append(note)
    return opts


def trap_options(ret, goal, side, depth_left, owner_card, abs_depth, stack,
                 root_goal):
    out = []
    for cap in ("trap_same_turn", "trap_from_hand"):
        entries = ret.provs("capability", cap)
        n_checked = 0
        for e in entries:
            if n_checked >= ret.max_providers:
                ret.truncated["trap_providers"] += len(entries) - n_checked
                break
            if not ret.budget_ok():
                break
            atom = e.get("atom") or {}
            scope = atom.get("scope") or "player"
            if scope == "self_card" and (
                    owner_card is None or
                    int(e["card_id"]) != int(owner_card)):
                continue
            ps = side if scope == "self_card" else side
            n_checked += 1
            out.extend(_trap_ready_option(
                ret, goal, e, ps, abs_depth, stack, root_goal, depth_left,
                note=cap))
    if owner_card is not None:
        for e in ret.provs("property", "set_available"):
            if int(e["card_id"]) == int(owner_card):
                pkey = f"{owner_card}:{e['effect_id']}"
                if pkey in stack:
                    continue
                out.append({
                    "status": "provider", "satisfied": True,
                    "goal_key": B.goal_key(goal), "goal": B.goal_brief(goal),
                    "assumption": None, "metrics": B._m(
                        "set_available_same_turn"),
                    "depth": abs_depth + 1, "children": [], "subgoals": [],
                    "provider": {"card_id": int(owner_card),
                                 "card_name": ret.meta(owner_card).get("name"),
                                 "effect_id": e["effect_id"],
                                 "kind": "property",
                                 "provision": {"name": "set_available"}},
                    "providers": [pkey], "unresolved": []})
                ret.record_candidate(
                    "provider", owner_card, e["effect_id"], goal, "self",
                    abs_depth + 1, True,
                    {"root_goal": root_goal,
                     "provision": {"name": "set_available"}})
    return out


def cost_options(ret, goal, side, depth_left, owner_card, abs_depth, stack,
                 root_goal):
    targets = [c for c in (goal.get("target") or ()) if isinstance(c, dict)]
    goals = []
    for c in targets:
        if c.get("self_card"):
            continue
        locs = c.get("locations") or []
        filt = c.get("filter") or {}
        if not locs and B.F.filter_is_empty(filt):
            continue
        goals.append({
            "kind": "exists_card", "owner": c.get("owner") or "unknown",
            "locations": locs, "filter": filt,
            "negated": bool(c.get("negated")), "self_card": False,
            "from_cost": True})
    if not goals:
        return []
    solved = []
    subgoal_info = []
    for g in goals:
        res = ret.solve_goal(
            g, side=side, depth_left=max(0, depth_left - 1),
            owner_card=owner_card, abs_depth=abs_depth, stack=stack,
            root_goal=root_goal)
        keep = [o for o in res.get("options") or ()
                if o.get("satisfied", True)][:ret.keep_child_options]
        subgoal_info.append({"goal_key": B.goal_key(g),
                             "goal": B.goal_brief(g),
                             "options": keep, "n_options": len(keep),
                             "reason": res.get("reason")})
        if not keep:
            unresolved = ["unresolved_cost:" + B.goal_key(g)]
            opt = {"status": "partial", "satisfied": False,
                   "goal_key": B.goal_key(goal),
                   "goal": B.goal_brief(goal),
                   "metrics": B._m(unresolved=unresolved),
                   "children": [], "subgoals": subgoal_info,
                   "provider": None, "providers": [],
                   "depth": abs_depth, "unresolved": unresolved}
            ret.record_candidate(
                "provider", owner_card, None, goal, side, abs_depth, False,
                {"root_goal": root_goal, "cost": goal.get("cost"),
                 "unsat": subgoal_info[-1]})
            return [opt]
        solved.append(keep)
    combos = [()]
    for keep in solved:
        nxt = []
        for prefix in combos:
            for o in keep:
                nxt.append(prefix + (o,))
                if len(nxt) >= ret.max_combo:
                    break
            if len(nxt) >= ret.max_combo:
                break
        combos = nxt
    out = []
    for combo in combos:
        merged = B.merge_metrics(*[c.get("metrics") for c in combo])
        merged["notes"].append("cost:" + str(goal.get("cost")))
        out.append({
            "status": "cost", "satisfied": True,
            "goal_key": B.goal_key(goal), "goal": B.goal_brief(goal),
            "assumption": None, "metrics": merged,
            "children": list(combo), "subgoals": subgoal_info,
            "provider": None,
            "providers": sorted({p for c in combo
                                 for p in (c.get("providers") or ())}),
            "depth": max([abs_depth] + [int(c.get("depth") or 0)
                                        for c in combo]),
            "unresolved": []})
    return out
