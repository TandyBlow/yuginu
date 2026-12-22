"""Abstract operators for activated and triggered card effects."""
from .core import TYPE_LINK, decode_level
from .effect_support import (can_use_effect, cost_states, effect_used,
                             finish_effect, short_locs)
from .state import (add_grave, clone, place_field, place_szone,
                    select_candidates, take)


def effect_ops(state, facts, code, e, forbidden=frozenset()):
    if code in forbidden:
        return
    if effect_used(state, code, e):
        return
    if not can_use_effect(state, facts, code, e):
        return
    actions = e.get("actions") or ()
    fact = facts.get(code) or {}
    db = fact.get("db")
    if e.get("self_return") and "to_hand" in actions:
        if state["grave"][code] > 0:
            ns = clone(state)
            ns["grave"][code] -= 1
            if ns["grave"][code] == 0:
                del ns["grave"][code]
            ns["hand"][code] += 1
            yield finish_effect(ns, e, {
                "op": "recover", "actor": code, "target": code,
                "effect_id": e.get("id")})
        return
    lc = e.get("level_change")
    if lc and lc.get("target_seq") == 2:
        if 2 not in state["field"]:
            return
        if lc.get("target_level_min") and \
                state["field"][2]["level"] < lc["target_level_min"]:
            return
        ns = clone(state)
        target = ns["field"][2]["code"]
        ns["field"][2]["level"] = max(1, ns["field"][2]["level"] +
                                      int(lc.get("delta", 0)))
        yield finish_effect(ns, e, {
            "op": "level_change", "actor": code, "target": target,
            "delta": int(lc.get("delta", 0)), "effect_id": e.get("id")})
        return
    if e.get("self_summon") and "special_summon" in actions:
        srcs = [l for l in short_locs(e.get("source_locations"))
                if l in ("hand", "grave", "removed")]
        if not srcs:
            return
        for ns0, cinfo in cost_states(state, facts, code, e):
            for src in srcs:
                ns = clone(ns0)
                if not take(ns, src, code):
                    continue
                pos = 4 if "faceup_defense" in (e.get("positions") or ()) else 1
                zone = place_field(
                    ns, code, decode_level(db),
                    need_center=bool(fact.get("center_required_effects")),
                    avoid_center=True, position=pos)
                if zone is None:
                    continue
                step = {"op": "self_summon", "actor": code, "target": code,
                        "zone": zone, "from": src, "position": pos,
                        "effect_id": e.get("id"),
                        "desc_idx": e.get("desc_idx")}
                if cinfo:
                    step.update(cinfo)
                yield finish_effect(ns, e, step)
        return
    if "place_zone" in actions and e.get("selection"):
        sel = e["selection"]
        for ns0, cinfo in cost_states(state, facts, code, e):
            for target in select_candidates(ns0, facts, sel, actor=code):
                if target in [v["code"] for v in ns0["szone"].values()]:
                    continue
                ns = clone(ns0)
                src = None
                for loc in sel.get("locations") or ():
                    if take(ns, loc, target):
                        src = loc
                        break
                if src is None:
                    continue
                zs = place_szone(ns, target, faceup=bool(e.get("faceup", True)))
                if zs is None:
                    continue
                step = {"op": "place_zone", "actor": code, "target": target,
                        "szone_seq": zs, "from": src,
                        "effect_id": e.get("id"),
                        "desc_idx": e.get("desc_idx"),
                        "faceup": bool(e.get("faceup", True))}
                if cinfo:
                    step.update(cinfo)
                yield finish_effect(ns, e, step)
        return
    if "special_summon" in actions and e.get("selection"):
        sel = e["selection"]
        filt = sel.get("filter") or {}
        for ns0, cinfo in cost_states(state, facts, code, e):
            if e.get("self_to_extra") and "to_extra" in actions:
                if not any(v["code"] == code for v in ns0["field"].values()):
                    continue
            for target in select_candidates(ns0, facts, sel, actor=code):
                if cinfo and target == cinfo.get("cost"):
                    continue
                if filt.get("attribute_diff") and cinfo:
                    cdb = (facts.get(cinfo.get("cost")) or {}).get("db") or {}
                    tdb = (facts.get(target) or {}).get("db") or {}
                    if int(cdb.get("attribute", 0)) == int(tdb.get("attribute", 0)):
                        continue
                ns = clone(ns0)
                moved = None
                for loc in sel.get("locations") or ():
                    if take(ns, loc, target):
                        moved = loc
                        break
                if moved is None:
                    continue
                if e.get("self_to_extra") and "to_extra" in actions:
                    take(ns, "field", code)
                    ns["extra"][code] += 1
                pos = 4 if "faceup_defense" in (e.get("positions") or ()) else 1
                tfact = facts.get(target) or {}
                tdb = tfact.get("db")
                if pos == 4 and int((tdb or {}).get("type", 0)) & TYPE_LINK:
                    continue
                need_center = bool(tfact.get("center_required_effects"))
                from_extra = "LOCATION_EXTRA" in (sel.get("locations") or ())
                zone = place_field(ns, target, decode_level(tdb),
                                   need_center=need_center,
                                   avoid_center=not need_center,
                                   allow_emz=from_extra, position=pos)
                if zone is None:
                    continue
                step = {"op": "special_summon", "actor": code,
                        "target": target, "zone": zone, "from": moved,
                        "position": pos, "effect_id": e.get("id"),
                        "desc_idx": e.get("desc_idx")}
                if cinfo:
                    step.update(cinfo)
                yield finish_effect(ns, e, step)
        return
    if "to_hand" in actions and e.get("selection"):
        sel = e["selection"]
        if "LOCATION_DECK" not in (sel.get("locations") or ()):
            return
        for ns0, cinfo in cost_states(state, facts, code, e):
            for target in select_candidates(ns0, facts, sel, actor=code):
                ns = clone(ns0)
                if not take(ns, "LOCATION_DECK", target):
                    continue
                ns["hand"][target] += 1
                step = {"op": "search", "actor": code, "target": target,
                        "effect_id": e.get("id"),
                        "desc_idx": e.get("desc_idx")}
                if cinfo:
                    step.update(cinfo)
                yield finish_effect(ns, e, step)
        return
    if "send_to_grave" in actions and e.get("selection") and \
            not any(a in actions for a in ("special_summon", "place_zone",
                                           "to_hand")):
        sel = e["selection"]
        for ns0, cinfo in cost_states(state, facts, code, e):
            for target in select_candidates(ns0, facts, sel, actor=code):
                ns = clone(ns0)
                moved = None
                for loc in sel.get("locations") or ():
                    if take(ns, loc, target):
                        moved = loc
                        break
                if moved is None:
                    continue
                add_grave(ns, target)
                step = {"op": "send_to_grave", "actor": code,
                        "target": target, "from": moved,
                        "effect_id": e.get("id"),
                        "desc_idx": e.get("desc_idx")}
                if cinfo:
                    step.update(cinfo)
                yield finish_effect(ns, e, step)
