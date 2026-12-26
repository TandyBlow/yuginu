"""Demand extraction from one parsed action."""
from . import extra as EX


def _fusion_material_demands(pool, cid, act):
    out = []
    fus = act.get("fusion") or {}
    targets = EX.extra_targets_for_effect(pool, act)
    for t in targets[:16]:
        spec = __import__(
            "experiments.circular_v2.r251.procedures",
            fromlist=["procedure"]).procedure(t)
        kind = spec.get("kind")
        if kind == "fusion":
            parts = EX._enrich_fusion_parts(t, spec.get("parts") or [])
            for p in parts:
                out.append({"role": "fusion_material",
                            "for_extra": int(t),
                            "zones": list(fus.get("material_zones") or
                                          ["HAND", "FIELD"]),
                            "filter": p.get("filter") or {},
                            "count": int(p.get("count") or 1),
                            "codes": p.get("codes") or []})
        elif kind == "link":
            req = EX._desc_link_req(t) or spec.get("filter") or {}
            out.append({"role": "link_material", "for_extra": int(t),
                        "zones": ["FIELD"], "filter": req or {},
                        "count": int(spec.get("min") or 1)})
    return out


def action_demands(pool, cid, act):
    out = []
    eid = act.get("eid")
    for grp in act.get("reqs") or ():
        for cl in grp:
            if (cl.get("owner") or "self") != "self":
                continue
            out.append({"role": "requirement", "eid": eid,
                        "zones": list(cl.get("zones") or ()),
                        "filter": cl.get("filter") or {},
                        "count": int(cl.get("min") or 1)})
    for c in act.get("costs") or ():
        if c.get("self") and c.get("kind") in ("send_self_to_grave",
                                               "banish_self"):
            continue
        out.append({"role": "cost:" + str(c.get("kind")), "eid": eid,
                    "zones": list(c.get("zones") or ()),
                    "filter": c.get("filter") or {},
                    "count": int(c.get("count") or 1),
                    "self": bool(c.get("self"))})
    for m in act.get("moves") or ():
        if m.get("self"):
            continue
        op = m.get("op")
        frm = [str(z).upper() for z in (m.get("from") or ())]
        if op in ("search", "to_hand") and "DECK" in frm:
            role, zone = "search_target", "DECK"
        elif op == "send_to_grave" and "DECK" in frm:
            role, zone = "dump_target", "DECK"
        elif op == "summon_deck":
            role, zone = "summon_target", "DECK"
        elif op == "revive":
            role, zone = "revive_target", (frm[0] if frm else "GRAVE")
        elif op in ("discard", "discard_effect") and "HAND" in frm:
            role, zone = "discard_fodder", "HAND"
        else:
            role, zone = "move:" + str(op), (frm[0] if frm else "FIELD")
        out.append({"role": role, "eid": eid, "zones": frm or [zone],
                    "filter": m.get("filter") or {},
                    "count": int(m.get("count") or 1)})
    if act.get("fusion"):
        out.append({"role": "fusion_target", "eid": eid, "zones": ["EXTRA"],
                    "filter": (act.get("fusion") or {}).get("target_filter")
                    or {}, "count": 1})
        out.extend(_fusion_material_demands(pool, cid, act))
    return out
