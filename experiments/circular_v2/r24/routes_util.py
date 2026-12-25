"""Helpers for causal route attribution."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import capability as CAP, patches

from . import model as MD
from . import solver as SV


_STARTER_SUPPLY = {"self_summon", "summon", "search", "to_hand",
                   "send_to_grave", "tokens", "extra_normal_summon",
                   "destroy", "banish", "steal", "interaction",
                   "place_field", "set"}


def _eff(step):
    return (step.get("act") or {}).get("eff") or {}


def _kinds(step):
    return {s.get("kind") for s in (_eff(step).get("supplies") or ())}


def _is_starter_step(step, uid):
    act = step.get("action") or {}
    if act.get("type") not in ("normal_summon", "tribute_summon", "activate",
                               "trigger"):
        return False
    if act.get("uid") != uid and act.get("inst_uid") != uid:
        return False
    if act.get("type") in ("normal_summon", "tribute_summon"):
        return True
    return bool(_kinds(step) & _STARTER_SUPPLY)


def _summon_meaningful(rec, cid):
    """A normal/tribute summon only counts as a starter if the card matters."""
    try:
        cs = patches._semantics(cid)
    except Exception:
        return False
    for e in cs.get("effects") or ():
        if e.get("kind") in ("field", "continuous", "single", "passive"):
            kinds = {s.get("kind") for s in (e.get("supplies") or ())}
            if (kinds - {"interaction", "utility"}) or e.get("locks"):
                return True
    for st in rec.get("trace") or ():
        a = st.get("action") or {}
        if a.get("cid") == cid and a.get("type") in ("trigger",
                                                      "activate"):
            return True
    cap = rec["capability"]
    if any(f.get("cid") == cid for f in cap.get("field_power") or ()):
        return True
    return any(t.get("cid") == cid for t in cap.get("terminal") or ())


def _uses_entity(step, uid):
    act = step.get("action") or {}
    if act.get("uid") == uid or act.get("inst_uid") == uid:
        return True
    if uid in (act.get("materials") or ()) or uid in (act.get("tributes") or ()):
        return True
    for m in ((step.get("diff") or {}).get("moved") or ()):
        if m.get("uid") == uid:
            return True
    return False


def _cap_items(cap):
    items = set()
    for t in cap.get("terminal") or ():
        items.add(("term", t.get("cid"), t.get("eid")))
    for x in cap.get("extra") or ():
        items.add(("extra", x.get("cid")))
    for a in cap.get("actions") or ():
        items.add(("act", a.get("type"), a.get("cid"), a.get("eid")))
    for f in cap.get("field_power") or ():
        items.add(("field", f.get("cid"), f.get("reason")))
    if cap.get("extra_normal"):
        items.add(("extra_normal",))
    return items


def _trace(rec):
    out = []
    for st in rec.get("trace") or ():
        a = st.get("action") or {}
        cid = a.get("cid")
        out.append({"type": a.get("type"), "cid": cid,
                    "name": ID.name(cid) if cid else None,
                    "eid": a.get("eid"), "uid": a.get("uid"),
                    "materials": a.get("materials"),
                    "tributes": a.get("tributes")})
    return out


def _baseline(deck, hand_cids, opts, solver, depth, budget, remove_cid,
              choice_cap):
    hb = list(hand_cids)
    hb.remove(int(remove_cid))
    base = MD.build_state(deck, hb, opts)
    bres = solver.bfs(base, depth=depth, budget=budget)
    b_items, b_max, b_eff = set(), 0, bool(bres.get("effective"))
    for r in bres.get("records") or ():
        b_items |= _cap_items(r["capability"])
        b_max = max(b_max, r["capability"]["cap_count"])
        b_eff = b_eff or (r["capability"]["effective"]
                          and not r["path_stochastic"])
    return {"items": b_items, "max": b_max, "effective": b_eff}


def _route_key(r):
    return tuple((s.get("type"), s.get("cid"), s.get("eid"))
                 for s in r["trace"])


def _dedup_routes(routes):
    seen, out = set(), []
    for r in sorted(routes, key=lambda x: (-x["new_items_vs_baseline"],
                                           -x["cap_count"], x["depth"])):
        k = _route_key(r)
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out[:6]


def _best_rec(res):
    return SV.best_record(res) if res else None


def _best_rec(res):
    return SV.best_record(res) if res else None


def find_start_routes(card, deck, state=None, **kw):
    a = analyze_routes(card, deck, state, **kw)
    return {"card": a["card"], "name": a["name"],
            "routes": [{"uid": x["uid"], "routes": x["start_routes"]}
                       for x in a["instances"] if x["start_routes"]],
            "route_count": sum(x["start_route_count"]
                               for x in a["instances"]),
            "attribution_rule": a["attribution_rule"]["start"],
            "no_global_top_trace": True}


def find_extension_routes(card, deck, state=None, **kw):
    a = analyze_routes(card, deck, state, **kw)
    return {"card": a["card"], "name": a["name"],
            "routes": [{"uid": x["uid"], "routes": x["extension_routes"]}
                       for x in a["instances"] if x["extension_routes"]],
            "route_count": sum(x["extension_route_count"]
                               for x in a["instances"]),
            "attribution_rule": a["attribution_rule"]["extension"],
            "no_global_top_trace": True}
