"""Compile R12 index provisions into E/L/T clauses."""
from .filter_parse import filter_from_spec
from .action_reqs import ZONE, MOVE_OPS, TO_ZONE, zones, _src, _op_target


def compile_provs(eff, caps):
    E, L, T, unmodeled, prov = [], [], [], [], []
    targets = [r for r in (eff.get("requirements") or ())
               if r.get("kind") == "exists_card"
               and r.get("role") in ("target", "target_select")]
    tzones = zones(targets[0].get("locations")) if targets else []
    tfilter = filter_from_spec(targets[0].get("filter")) if targets else None
    seen = set()
    for p in eff.get("provisions") or ():
        k = p.get("kind")
        prov.append({"field": "provision", "kind": k,
                     "name": p.get("op") or p.get("name") or p.get("event"),
                     **_src(p)})
        if k == "op":
            op = p.get("op")
            t = _op_target(p)
            f = filter_from_spec(t.get("filter")) if t.get("filter") else None
            from_z = zones(t.get("locations") or t.get("s_locs") or p.get("from"))
            if not from_z:
                from_z = list(tzones)
            if not f and tfilter:
                f = tfilter
            if op in MOVE_OPS:
                key = (op, tuple(from_z), str(f.get("setcards") if f else None))
                if op == "to_hand" and any(x[0] == "search" for x in seen):
                    continue
                if key in seen:
                    continue
                seen.add(key)
                cl = {"k": "move", "op": op, "from": from_z,
                      "to": TO_ZONE.get(op, ""), "filter": f or {},
                      "count": p.get("min_count") or 1,
                      "self": bool(t.get("self_card")),
                      "owner": t.get("owner") or p.get("owner") or "self",
                      "targeting": bool(t.get("call") in ("SelectTarget",
                                                          "SelectMatchingCard",
                                                          "target")),
                      "src": _src(p)}
                if op in ("to_hand", "destroy", "banish", "send_to_grave",
                          "to_deck"):
                    cl["target_owner"] = (t.get("owner")
                                          or t.get("player_role") or "self")
                E.append(cl)
        elif k == "event":
            if p.get("role") == "operation":
                T.append({"k": "produces_event", "event": p.get("event"),
                          "actor": p.get("actor") or "self", "src": _src(p)})
        elif k == "capability":
            nm = p.get("name")
            if nm in ("negate_activation", "negate_effect", "negate_summon",
                      "negate_related_chain", "disable_effect", "disable_card",
                      "disable_chain", "restrict_special_summon",
                      "restrict_activate", "restrict_summon",
                      "restrict_release", "restrict_flip_summon",
                      "extra_normal_summon", "trap_same_turn",
                      "trap_from_hand", "self_special_summon",
                      "negate_attack", "grant_effect", "level_change",
                      "attribute_change"):
                L.append({"k": "capability", "name": nm,
                          "actor": p.get("actor") or "self", "src": _src(p)})
        elif k == "restriction":
            L.append({"k": "restriction", "name": p.get("name"),
                      "scope": p.get("scope"), "src": _src(p)})
    for c in caps:
        eid = c.effect_id
        if eid and eid != eff.get("effect_id") and not eid.startswith(
                ("granted:", "generated:")):
            continue
        subs = tuple(c.subtypes or ())
        if c.kind == "resource":
            for s in subs:
                if s in ("hand_self_summon", "send_deck_or_extra_to_grave",
                         "extra_link_summon", "extra_xyz_summon",
                         "extra_synchro_summon", "extra_fusion_summon",
                         "extra_ritual_summon", "extra_normal_summon"):
                    E.append({"k": "resource", "subtype": s,
                              "effect_id": eid, "src": {"from": "r25_cap"}})
        elif c.kind == "recovery":
            for s in subs:
                if s in ("search_deck", "summon_deck", "revive_gy",
                         "place_from_deck"):
                    E.append({"k": "resource", "subtype": s,
                              "effect_id": eid, "src": {"from": "r25_cap"}})
        if c.kind in ("negate", "removal", "erase", "grave_banish",
                      "discard", "lock", "protection", "recovery",
                      "direct_win", "burn"):
            E.append({"k": "cap", "cap": c.kind, "effect_id": eid,
                      "mode": c.negate_mode, "scope": c.negate_scope,
                      "hardness": c.hardness, "subtype": c.removal_subtype,
                      "target_scope": c.target_scope,
                      "target_count": c.target_count,
                      "target_zone": c.target_zone,
                      "subtypes": list(subs), "state": c.state,
                      "uses": c.uses, "src": {"from": "r25_cap"}})
    return {"E": E, "L": L, "T": T, "unmodeled": unmodeled,
            "provenance": prov}
