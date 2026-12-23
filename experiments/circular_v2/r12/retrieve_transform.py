"""Actor-side transform search for reverse retrieval."""
from . import retrieve_base as B, retrieve_match as M
from .retrieve_provider import _brief_prov, _brief_provider, make_provider_option
from .retrieve_transform_util import _effect_selflocs, _origin_locs

def transform_options(ret, entry, goal, side, depth_left, abs_depth, stack,
                      root_goal, desired_abs):
    """Find our cards that move the provider to desired_abs's side."""
    if depth_left < 2 or desired_abs != "opponent":
        return []
    p_cid, p_eid = int(entry["card_id"]), entry.get("effect_id")
    p_eff = ret.effect(p_cid, p_eid)
    p_meta = ret.meta(p_cid)
    p_card = ret.card_json(p_cid) or {}
    p_locs = _effect_selflocs(p_eff or {})
    pkey = f"{p_cid}:{p_eid}"
    if pkey in stack:
        return []
    out = []
    tried = set()
    for op in ("control_change", "control_swap", "special_summon", "to_hand",
               "place_field", "set_szone"):
        if len(tried) >= ret.max_transform:
            ret.truncated["transforms"] += 1
            break
        for te in ret.provs("op", op):
            t_key = (te["card_id"], te["effect_id"], op)
            if t_key in tried:
                continue
            tprov = te.get("atom") or {}
            tgt = tprov.get("target") or {}
            filt = tgt.get("filter") or {}
            selfflag = bool(tgt.get("self_card"))
            if selfflag and int(te["card_id"]) != p_cid:
                continue
            te_eff = ret.effect(te["card_id"], te["effect_id"])
            if not M.meta_matches_effect_targets(te_eff, p_meta):
                continue
            locs, ctrl = M.op_destination(tprov, "self")
            if op == "control_swap":
                if not B.is_monster(p_meta):
                    continue
                if not (not p_locs or "MZONE" in p_locs):
                    continue
                if filt and not M.card_matches_filter(p_meta, filt):
                    continue
                dest = ["MZONE"]
                placement = {"kind": "self_location",
                             "locations": ["LOCATION_MZONE"]}
                need_place = True
                supplied = ["MZONE"]
            else:
                if ctrl != desired_abs:
                    continue
                if filt and not M.card_matches_filter(p_meta, filt):
                    continue
                if op in ("control_change",):
                    if not B.is_monster(p_meta):
                        continue
                    if not (not p_locs or "MZONE" in p_locs):
                        continue
                    dest = ["MZONE"]
                    placement = {"kind": "self_location",
                                 "locations": ["LOCATION_MZONE"]}
                    need_place = True
                    supplied = ["MZONE"]
                elif op == "special_summon":
                    if not selfflag and not B.is_monster(p_meta):
                        continue
                    if M.has_restriction(p_card, "special_summon_block"):
                        continue
                    if not (not p_locs or "MZONE" in p_locs):
                        continue
                    dest = ["MZONE"]
                    origin = _origin_locs(tprov, op)
                    placement = {"kind": "self_location",
                                 "locations": ["LOCATION_" + origin[0]]}
                    need_place = False
                    supplied = ["MZONE"]
                elif op in ("to_hand", "search"):
                    if "HAND" not in p_locs:
                        continue
                    dest = ["HAND"]
                    origin = _origin_locs(tprov, op)
                    placement = {"kind": "self_location",
                                 "locations": ["LOCATION_" + origin[0]]}
                    need_place = False
                    supplied = ["HAND"]
                else:
                    if not (set(p_locs) & set(locs)):
                        continue
                    dest = list(locs)
                    placement = None
                    need_place = False
                    supplied = list(locs)
            tried.add(t_key)
            if len(tried) > ret.max_transform:
                ret.truncated["transforms"] += 1
                break
            t_stack = set(stack) | ({pkey} if int(te["card_id"]) != p_cid
                                    else set())
            covered = set()
            for rq in (te_eff or {}).get("requirements") or ():
                if rq.get("kind") != "exists_card" or rq.get("negated"):
                    continue
                if rq.get("owner") not in ("self", None, "unknown"):
                    continue
                rl = set(M.loc_base(rq.get("locations") or ()))
                if rl & {"MZONE", "SZONE", "ONFIELD"} and \
                        M.card_matches_filter(p_meta, rq.get("filter") or {}):
                    covered.add(B.goal_key(rq))
            t_opts = make_provider_option(
                ret, te, "self", goal, depth_left - 1, abs_depth + 2,
                t_stack, root_goal, covered=covered)
            if not t_opts:
                continue
            t_ok = [o for o in t_opts if o.get("satisfied")]
            if not t_ok:
                continue
            place_opts = [{"status": "base", "satisfied": True,
                           "metrics": B._m("placement_by_transform"),
                           "children": [], "subgoals": [], "provider": None,
                           "providers": [], "depth": abs_depth + 1,
                           "assumption": "placement_by_transform"}]
            if placement is not None:
                pres = ret.solve_goal(
                    placement, side="self", depth_left=depth_left - 1,
                    owner_card=p_cid, abs_depth=abs_depth + 1,
                    stack=set(stack) | {pkey}, root_goal=root_goal)
                place_opts = [o for o in pres.get("options") or ()
                              if o.get("satisfied")]
                if not place_opts:
                    continue
            p_opts = make_provider_option(
                ret, entry, desired_abs, goal, depth_left - 1, abs_depth + 1,
                set(stack), root_goal, supplied_by_us=True,
                supplied_locs=tuple(supplied),
                transform_info={"card_id": te["card_id"],
                                "effect_id": te["effect_id"], "op": op,
                                "dest": dest, "need_place": need_place})
            p_ok = [o for o in p_opts if o.get("satisfied")]
            for t_child in t_ok[:2]:
                for p_child in p_ok[:1]:
                    for pl in place_opts[:1]:
                        children = list(t_child.get("children") or []) + \
                            list(p_child.get("children") or []) + [pl]
                        base_m = B.empty_metrics()
                        base_m["notes"].append(
                            "transform:%s:%s" % (te["card_id"], te["effect_id"]))
                        st_len = len(t_child.get("subgoals") or [])
                        opt = {
                            "status": "transform", "satisfied": True,
                            "metrics": B.merge_metrics(
                                base_m, t_child.get("metrics"),
                                p_child.get("metrics"), pl.get("metrics")),
                            "children": children,
                            "subgoals": [{"goal": {"kind": "actor_transform",
                                                   "to": desired_abs},
                                          "options": [p_child],
                                          "n_options": len(p_opts)},
                                         {"goal": {"kind": "transform_card",
                                                   "op": op},
                                          "options": [t_child],
                                          "n_options": len(t_ok)},
                                         {"goal": {"kind": "placement"},
                                          "options": [pl],
                                          "n_options": len(place_opts)}],
                            "provider": _brief_provider(ret, p_cid, p_eid,
                                                        entry.get("atom") or {},
                                                        p_eff),
                            "transform": {"card_id": te["card_id"],
                                          "card_name": ret.meta(
                                              te["card_id"]).get("name"),
                                          "effect_id": te["effect_id"],
                                          "op": op, "dest": dest,
                                          "provision": _brief_prov(tprov)},
                            "providers": sorted(
                                set(t_child.get("providers") or ()) |
                                set(p_child.get("providers") or ()) |
                                set(pl.get("providers") or ()) | {pkey}),
                            "depth": max(int(t_child.get("depth") or 0),
                                         int(p_child.get("depth") or 0),
                                         int(pl.get("depth") or 0),
                                         abs_depth + 2),
                            "assumption": None,
                        }
                        out.append(opt)
                        ret.record_candidate(
                            "transform", te["card_id"], te["effect_id"],
                            goal, "self", abs_depth + 2, True,
                            {"transform": {"op": op, "dest": dest,
                                           "moves_card": p_cid,
                                           "moves_effect": p_eid},
                             "root_goal": root_goal, "metrics": opt["metrics"],
                             "rule": tprov.get("rule")})
            if len(out) >= ret.max_options:
                break
        if len(out) >= ret.max_options:
            break
    return out
