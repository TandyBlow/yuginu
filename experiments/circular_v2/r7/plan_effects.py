"""Abstract planner operators for activated/triggered effects."""
from .plan_state import (_add_grave, _attr, _can_use_effect, _center_required,
                         _free_sseq, _level, _mark_used, _place_field,
                         _sel_candidates, _take, clone)


def _effect_ops(state, facts, code, e):
    actions = e.get("actions") or []
    used = e.get("count_limit") is not None
    key = (code, e.get("desc_idx") if e.get("desc_idx") is not None
           else e.get("id"))
    if used and key in state["used"]:
        return
    if not _can_use_effect(state, code, e):
        return
    if e.get("self_return") and "to_hand" in actions:
        if state["grave"][code] <= 0:
            return
        ns = clone(state)
        ns["grave"][code] -= 1
        if ns["grave"][code] == 0:
            del ns["grave"][code]
        ns["hand"][code] += 1
        _mark_used(ns, code, e)
        yield ns, {"op": "recover", "actor": code, "target": code,
                   "effect_id": e["id"]}
        return
    lc = e.get("level_change")
    if lc and lc.get("target_seq") == 2:
        if 2 not in state["field"] or lc.get("target_level_min") and \
                state["field"][2]["level"] < lc["target_level_min"]:
            return
        ns = clone(state)
        target = ns["field"][2]["code"]
        ns["field"][2]["level"] = max(1, ns["field"][2]["level"] +
                                      int(lc["delta"]))
        _mark_used(ns, code, e)
        yield ns, {"op": "level_change", "actor": code, "target": target,
                   "delta": int(lc["delta"]), "effect_id": e["id"]}
        return
    if e.get("self_summon") and "special_summon" in actions:
        if state["hand"][code] <= 0:
            return
        sel = e.get("cost")
        cost_opts = _sel_candidates(state, facts, sel, code)
        for cost in cost_opts:
            if cost == code:
                continue
            ns = clone(state)
            if sel and "LOCATION_HAND" in (sel.get("locations") or ()):
                if ns["hand"][cost] <= 0:
                    continue
                ns["hand"][cost] -= 1
                if ns["hand"][cost] == 0:
                    del ns["hand"][cost]
            elif cost in [v["code"] for v in ns["field"].values()]:
                seq = next(s for s, v in ns["field"].items()
                           if v["code"] == cost)
                del ns["field"][seq]
            else:
                continue
            _add_grave(ns, cost)
            ns["hand"][code] -= 1
            if ns["hand"][code] == 0:
                del ns["hand"][code]
            seq = _place_field(ns, code, _level(facts, code),
                               need_center=_center_required(facts.get(code, {})),
                               avoid_center=True)
            if seq is None:
                continue
            _mark_used(ns, code, e)
            yield ns, {"op": "self_summon", "actor": code, "target": code,
                       "cost": cost, "zone": seq, "effect_id": e["id"]}
        return
    if "place_zone" in actions and e.get("selection"):
        sel = e["selection"]
        for target in _sel_candidates(state, facts, sel, code):
            if target in state["szone"].values():
                continue
            ns = clone(state)
            src = None
            for loc in sel.get("locations") or ():
                if loc in ("LOCATION_DECK", "LOCATION_HAND"):
                    if _take(ns, loc, target):
                        src = loc
                        break
            if src is None:
                continue
            zseq = _free_sseq(ns)
            if zseq is None:
                continue
            ns["szone"][zseq] = target
            _mark_used(ns, code, e)
            yield ns, {"op": "place_zone", "actor": code, "target": target,
                       "szone_seq": zseq, "effect_id": e["id"],
                       "desc_idx": e.get("desc_idx")}
        return
    if "special_summon" in actions and e.get("selection"):
        sel = e["selection"]
        cost_sel = e.get("cost")
        cost_opts = _sel_candidates(state, facts, cost_sel, code) \
            if cost_sel else [None]
        for cost in cost_opts:
            for target in _sel_candidates(state, facts, sel, code):
                if cost is not None and target == cost:
                    continue
                filt = sel.get("filter") or {}
                if filt.get("attribute_diff") and cost is not None:
                    if _attr(facts, cost) == _attr(facts, target):
                        continue
                ns = clone(state)
                if cost is not None:
                    moved = None
                    for loc in cost_sel.get("locations") or ():
                        if _take(ns, loc, cost):
                            moved = loc
                            break
                    if moved is None and cost in [
                            v["code"] for v in ns["field"].values()]:
                        seq = next(s for s, v in ns["field"].items()
                                   if v["code"] == cost)
                        del ns["field"][seq]
                        moved = "field"
                    if moved is None:
                        continue
                    _add_grave(ns, cost)
                moved = None
                for loc in sel.get("locations") or ():
                    if _take(ns, loc, target):
                        moved = loc
                        break
                if moved is None:
                    continue
                need_center = _center_required(facts.get(target, {}))
                seq = _place_field(ns, target, _level(facts, target),
                                   need_center=need_center, avoid_center=True)
                if seq is None:
                    continue
                _mark_used(ns, code, e)
                yield ns, {"op": "special_summon", "actor": code,
                           "target": target, "cost": cost, "zone": seq,
                           "from": moved, "effect_id": e["id"],
                           "desc_idx": e.get("desc_idx")}
        return
    if "to_hand" in actions and e.get("selection"):
        sel = e["selection"]
        if "LOCATION_DECK" not in (sel.get("locations") or ()):
            return
        for target in _sel_candidates(state, facts, sel, code):
            ns = clone(state)
            if not _take(ns, "LOCATION_DECK", target):
                continue
            ns["hand"][target] += 1
            _mark_used(ns, code, e)
            yield ns, {"op": "search", "actor": code, "target": target,
                       "effect_id": e["id"], "desc_idx": e.get("desc_idx")}
        return
