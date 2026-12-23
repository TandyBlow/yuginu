"""Card-existence provider and base presence options."""
from . import retrieve_base as B
from . import retrieve_ops as O
from . import retrieve_match as M

_EXISTS_OPS = {
    "HAND": ("search", "to_hand"),
    "MZONE": ("special_summon", "control_change", "normal_summon"),
    "SZONE": ("set_szone", "place_field"),
    "FZONE": ("place_field",),
    "GRAVE": ("send_to_grave", "destroy", "discard", "release"),
    "REMOVED": ("banish",),
    "DECK": ("to_deck",),
    "EXTRA": ("to_extra",),
}
_CTRL_MATTERS = {"HAND", "MZONE", "SZONE", "FZONE"}


def _presence_option(goal, owner, locs, filter_desc, abs_depth):
    m = B.empty_metrics()
    if owner == "self":
        if "HAND" in locs:
            m["hand_cards"] = ["match:" + filter_desc[:60]]
        if locs & {"MZONE", "SZONE", "ONFIELD", "FZONE"}:
            m["hand_cards"] = ["match:" + filter_desc[:60]]
            if locs & {"MZONE", "ONFIELD"}:
                m["normal_summons"] = 1
            else:
                m["notes"].append("requires a matching card on own field")
        if "GRAVE" in locs or "REMOVED" in locs:
            m["notes"].append("requires matching card already in "
                              + ",".join(sorted(locs)))
        if "DECK" in locs:
            m["notes"].append("requires matching card in deck")
    else:
        m["opponent_deck_dep"] = True
        m["opponent_specific_resource"] = True
        if "HAND" in locs or locs & {"MZONE", "SZONE", "ONFIELD"}:
            m["opponent_any_resource"] = True
        if "HAND" in locs:
            m["notes"].append("opponent hand contains matching card")
        if locs & {"MZONE", "SZONE", "ONFIELD"}:
            m["opponent_action"] = True
            m["requires_opponent_field"] = True
            m["notes"].append("opponent field contains matching card")
        if "DECK" in locs:
            m["notes"].append("opponent deck contains matching card")
        if "GRAVE" in locs or "REMOVED" in locs:
            m["opponent_action"] = True
            m["notes"].append("opponent zone contains matching card")
    return {"status": "base", "satisfied": True,
            "goal_key": B.goal_key(goal), "goal": B.goal_brief(goal),
            "assumption": "matching_card_exists", "metrics": m,
            "depth": abs_depth, "children": [], "subgoals": [],
            "provider": None, "providers": [], "unresolved": []}


def exists_presence_options(goal, side, abs_depth):
    owner = M.abs_owner(goal.get("owner"), side)
    if owner not in ("self", "opponent"):
        owner = side
    locs = set(M.loc_base(goal.get("locations") or ()))
    if "ONFIELD" in locs:
        locs |= {"MZONE", "SZONE"}
    if not locs:
        return []
    filt = goal.get("filter") or {}
    fdesc = B.F.describe_filter(filt) if filt else "any"
    return [_presence_option(goal, owner, locs, fdesc, abs_depth)]


def exists_options(ret, goal, side, depth_left, owner_card, abs_depth, stack,
                   root_goal):
    if goal.get("negated"):
        return []
    owner = M.abs_owner(goal.get("owner"), side)
    if owner not in ("self", "opponent"):
        owner = side
    locs = set(M.loc_base(goal.get("locations") or ()))
    if "ONFIELD" in locs:
        locs |= {"MZONE", "SZONE"}
    if not locs:
        return []
    filt = goal.get("filter") or {}
    if B.F.filter_is_empty(filt):
        return []
    out = []
    tried = set()
    for loc in sorted(locs):
        for op in _EXISTS_OPS.get(loc, ()):
            entries = ret.provs("op", op)
            matches = []
            for e in entries:
                prov = e.get("atom") or {}
                tgt = prov.get("target") or {}
                opf = tgt.get("filter") or {}
                if filt and opf and not M.filters_overlap(filt, opf):
                    continue
                key = (loc, op, e["card_id"], e["effect_id"])
                if key in tried:
                    continue
                selfflag = bool(tgt.get("self_card"))
                if selfflag and filt and not M.card_matches_filter(
                        ret.meta(e["card_id"]), filt):
                    continue
                for ps in ("self", "opponent"):
                    dest, ctrl = M.op_destination(prov, ps)
                    if loc not in dest:
                        continue
                    if loc in _CTRL_MATTERS and ctrl not in (owner, "swap"):
                        continue
                    if loc not in _CTRL_MATTERS:
                        t_owner = M.abs_owner(tgt.get("owner"), ps)
                        if t_owner in ("self", "opponent") and \
                                t_owner != owner:
                            continue
                    tier = 0 if selfflag else (1 if opf else 2)
                    matches.append((tier, key, e, ps, loc, op, opf,
                                    selfflag))
                    break
                tried.add(key)
            matches.sort(key=lambda x: (x[0], x[1][0], str(x[1][2]),
                                        x[3], x[1][3]))
            if len(matches) > ret.max_providers:
                ret.truncated["exists_providers"] += \
                    len(matches) - ret.max_providers
            for tier, key, e, ps, loc, op, opf, selfflag in \
                    matches[:ret.max_providers]:
                if not ret.budget_ok():
                    break
                opts = O.make_provider_option(
                    ret, e, ps, goal, depth_left, abs_depth + 1, stack,
                    root_goal)
                for o in opts:
                    o.setdefault("metrics", B.empty_metrics())
                    if selfflag:
                        o["metrics"]["notes"].append("self_card_provider")
                    elif filt and not opf:
                        o["metrics"]["notes"].append(
                            "filter_match_approximate")
                    out.append(o)
                if len(out) >= ret.max_options * 4:
                    break
            if len(out) >= ret.max_options * 4:
                break
        if len(out) >= ret.max_options * 4:
            break
    return out
