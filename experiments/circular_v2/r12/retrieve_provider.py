"""Provider option construction for reverse retrieval."""
import json

from . import retrieve_base as B
from . import retrieve_match as M

_SKIP_REQ = {"event_reason", "event_actor"}

def dedupe_requirements(reqs):
    seen, out = set(), []
    for r in reqs or ():
        k = B.goal_key(r)
        if k in seen or r.get("kind") in _SKIP_REQ:
            continue
        seen.add(k)
        out.append(r)
    return out

def _brief_prov(atom):
    return {k: atom.get(k) for k in
            ("kind", "event", "events", "actor", "name", "mode", "op",
             "controller", "scope", "mandatory", "rule", "span")
            if atom.get(k) not in (None, [], {})}

def _brief_provider(ret, cid, eid, atom, eff):
    return {"card_id": cid, "card_name": ret.meta(cid).get("name"),
            "effect_id": eid, "kind": (eff or {}).get("kind"),
            "mandatory": (eff or {}).get("mandatory"),
            "provision": _brief_prov(atom)}

def _option_from_children(ret, base_m, children, subgoal_info, provider,
                          transform, abs_depth, pkey, status="provider"):
    merged = B.merge_metrics(base_m, *[c.get("metrics") for c in children])
    providers = {pkey} | {p for c in children
                          for p in (c.get("providers") or ())}
    depth = max([abs_depth] + [int(c.get("depth") or 0) for c in children])
    return {
        "status": status, "satisfied": True,
        "metrics": merged, "children": children,
        "subgoals": subgoal_info, "provider": provider,
        "transform": transform, "providers": sorted(providers),
        "depth": depth, "assumption": None,
    }

def make_provider_option(ret, entry, provider_side, goal, depth_left,
                         abs_depth, stack, root_goal, supplied_by_us=False,
                         supplied_locs=(), transform_info=None, covered=None):
    cid, eid = int(entry["card_id"]), entry.get("effect_id")
    pkey = f"{cid}:{eid}"
    if pkey in stack:
        ret.pruned_cycles += 1
        return []
    eff = ret.effect(cid, eid)
    if not eff:
        return []
    reqs = dedupe_requirements(eff.get("requirements"))
    child_stack = set(stack) | {pkey}
    subgoal_info, all_children, unsat = [], [], []
    covered = set(covered or ())
    for r in reqs:
        rk = B.goal_key(r)
        if rk in covered:
            cov = {"status": "base", "satisfied": True,
                   "assumption": "covered_by_moved_card",
                   "goal_key": rk, "goal": B.goal_brief(r),
                   "metrics": B._m("covered_by_moved_card"),
                   "children": [], "subgoals": [], "provider": None,
                   "providers": [], "depth": abs_depth, "unresolved": []}
            subgoal_info.append({"goal_key": rk, "goal": B.goal_brief(r),
                                 "options": [cov], "n_options": 1,
                                 "reason": None})
            all_children.append([cov])
            continue
        res = ret.solve_goal(r, side=provider_side, depth_left=depth_left - 1,
                             owner_card=cid, abs_depth=abs_depth,
                             stack=child_stack, supplied_by_us=supplied_by_us,
                             supplied_locs=supplied_locs, root_goal=root_goal)
        full = [o for o in res.get("options") or ()
                if o.get("satisfied", True)]
        keep = full[:ret.keep_child_options]
        subgoal_info.append({"goal_key": B.goal_key(r),
                             "goal": B.goal_brief(r),
                             "options": keep, "n_options": len(full),
                             "reason": res.get("reason")})
        if keep:
            all_children.append(keep)
        else:
            unsat.append({"goal_key": B.goal_key(r),
                          "goal": B.goal_brief(r),
                          "reason": res.get("reason") or "no_option"})
    base_m = B.empty_metrics()
    if provider_side == "opponent" and not supplied_by_us:
        base_m.update(opponent_deck_dep=True, opponent_specific_resource=True,
                      opponent_any_resource=True)
    if (eff.get("mandatory") is not True and
            (provider_side == "opponent" or supplied_by_us)):
        base_m["opponent_choice"] = True
    if supplied_by_us:
        base_m["notes"].append("card supplied to opponent side by our effect")
    if transform_info:
        base_m["notes"].append("actor side changed by %s:%s" % (
            transform_info.get("card_id"), transform_info.get("effect_id")))
    provider = _brief_provider(ret, cid, eid, entry.get("atom") or {}, eff)
    opts = []
    if unsat or not reqs:
        unresolved = ["unresolved_requirement:" + u["goal_key"]
                      for u in unsat]
        m = B.merge_metrics(base_m, *[B._m(unresolved=unresolved)] if
                            unresolved else [])
        opt = {"status": "partial", "satisfied": False, "metrics": m,
               "children": [], "subgoals": subgoal_info,
               "provider": provider, "transform": transform_info,
               "providers": [pkey], "depth": abs_depth,
               "unresolved": unresolved, "unsat": unsat}
        if reqs:
            opts.append(opt)
        ret.record_candidate("provider" if not transform_info else
                             "transformed_provider", cid, eid, goal,
                             provider_side, abs_depth, False,
                             {"provider": provider,
                              "transform": transform_info,
                              "root_goal": root_goal,
                              "requirements": [B.goal_brief(r) for r in reqs],
                              "unsat": unsat, "metrics": m,
                              "rule": (entry.get("atom") or {}).get("rule"),
                              "span": (entry.get("atom") or {}).get("span")})
    if reqs and unsat:
        return opts
    if all_children:
        base_combo = tuple(keep[0] for keep in all_children)
        combo_iter = [base_combo]
        stop = False
        for j, keep in enumerate(all_children):
            for k in range(1, len(keep)):
                c = list(base_combo)
                c[j] = keep[k]
                combo_iter.append(tuple(c))
                if len(combo_iter) >= ret.max_combo:
                    stop = True
                    break
            if stop:
                break
    else:
        combo_iter = [()]
    for combo in combo_iter:
        opt = _option_from_children(
            ret, base_m, list(combo), subgoal_info, provider,
            transform_info, abs_depth, pkey)
        opts.append(opt)
        ret.record_candidate(
            "provider" if not transform_info else "transformed_provider",
            cid, eid, goal, provider_side, abs_depth, True,
            {"provider": provider, "transform": transform_info,
             "root_goal": root_goal,
             "requirements": [B.goal_brief(r) for r in reqs],
             "unsat": [], "metrics": opt["metrics"],
             "rule": (entry.get("atom") or {}).get("rule"),
             "span": (entry.get("atom") or {}).get("span")})
    return opts

