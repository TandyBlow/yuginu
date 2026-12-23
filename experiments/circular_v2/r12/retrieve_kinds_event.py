"""Event provider search."""
from . import retrieve_base as B
from . import retrieve_ops as O


def _prov_actor_abs(prov_actor, ps):
    if prov_actor in ("self", "opponent"):
        return B.abs_role(prov_actor, ps)
    return "any"


def event_options(ret, goal, side, depth_left, owner_card, abs_depth, stack,
                  root_goal):
    k = goal.get("kind")
    evs = [goal.get("event")] if k == "event" else list(
        goal.get("events") or ())
    desired = B.abs_role(goal.get("actor"), side)
    entries, seen = [], set()
    for ev in evs:
        if not isinstance(ev, str):
            continue
        for e in ret.provs("event", ev):
            atom = e.get("atom") or {}
            key = (e["card_id"], e["effect_id"], atom.get("event"),
                   atom.get("actor"))
            if key in seen:
                continue
            seen.add(key)
            entries.append(e)
    def _score(e):
        eff = ret.effect(e["card_id"], e["effect_id"]) or {}
        return (len(O.dedupe_requirements(eff.get("requirements"))),
                str(e["effect_id"] or ""), e["card_id"])
    entries.sort(key=_score)
    if len(entries) > ret.max_providers:
        ret.truncated["event_providers"] += len(entries) - ret.max_providers
    out = []
    budget_hit = False
    for idx, e in enumerate(entries):
        if idx >= ret.max_providers or not ret.budget_ok():
            budget_hit = idx < len(entries)
            ret.truncated["event_providers"] += len(entries) - idx
            break
        atom = e.get("atom") or {}
        prov_actor = atom.get("actor") or "self"
        if desired == "self":
            sides = ["self"]
        elif desired == "opponent":
            sides = ["opponent"]
        else:
            sides = ["self", "opponent"]
        for ps in sides:
            pabs = _prov_actor_abs(prov_actor, ps)
            if desired != "any" and pabs != "any" and pabs != desired:
                continue
            if ps == "opponent" and desired == "any":
                # any-actor requirement: opponent route duplicates self route
                continue
            out.extend(O.make_provider_option(
                ret, e, ps, goal, depth_left, abs_depth + 1, stack,
                root_goal))
        if desired == "opponent" and side == "self" and depth_left >= 2:
            out.extend(O.transform_options(
                ret, e, goal, side, depth_left, abs_depth, stack, root_goal,
                desired))
    return out
