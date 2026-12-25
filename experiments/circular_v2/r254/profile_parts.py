"""Profile builders: demand conversion, action costs, outputs."""
from . import model as M, profile_rules as R

def _zones(s):
    return [str(z).lower() for z in s or () if z]


def _demand_to_need(cid, eid, d, src):
    k = d.get("kind")
    own = d.get("owner") or "self"
    zones = _zones(d.get("zones"))
    filt = d.get("filter") or {}
    cond = d.get("condition") or ""
    if k == "consume_self":
        return []
    if k == "have_zone":
        if "reveal" in cond:
            kind = "reveal"
        elif d.get("consume"):
            kind = "consume"
        else:
            kind = "require"
        return [M.need(cid, eid, kind, zones, filt, d.get("min_count") or 1,
                       bool(d.get("consume")), not d.get("consume", False),
                       cond, src, own)]
    if k == "consume_zone":
        return [M.need(cid, eid, "pay_cost", zones, filt,
                       d.get("min_count") or 1, True, False, cond, src, own)]
    if k == "target_zone":
        return [M.need(cid, eid, "target", zones, filt,
                       d.get("min_count") or 1, False, True, cond, src, own)]
    if k == "free_mzone":
        return [M.need(cid, eid, "slot", ["mzone"], {}, 1, False, True,
                       "free_mzone", src, own)]
    if k == "free_szone":
        return [M.need(cid, eid, "slot", ["szone"], {}, 1, False, True,
                       "free_szone", src, own)]
    if k == "trap_ready":
        return [M.need(cid, eid, "set_ready", ["szone"], {}, 1, False, True,
                       "", src, own)]
    if k == "field_empty":
        return [M.need(cid, eid, "state", [], {}, 1, False, True,
                       "field_empty", src, own)]
    if k == "cost_any":
        out = []
        for a in d.get("alternatives") or ():
            if not R.filter_is_specific(a.get("filter") or {}):
                continue
            out.append(M.need(cid, eid, "pay_cost", _zones(a.get("zones")),
                              a.get("filter") or {}, d.get("min_count") or 1,
                              True, False, "cost_any", src + ":alt", own))
        return out
    if not (zones or R.filter_is_specific(filt)):
        return []
    return [M.need(cid, eid, str(k or "require"), zones, filt,
                   d.get("min_count") or 1, bool(d.get("consume")), False,
                   cond, src, own)]


def _has_need(needs, zones, filt):
    core = R.filter_core(filt)
    for n in needs:
        if not (set(n["zones"]) & set(zones)):
            continue
        nf = n["filter"]
        if not (nf or filt):
            continue
        if R.filter_core(nf) == core or (
                R.filter_sig(nf) == R.filter_sig(filt)):
            return True
    return False


def _add_action_costs(cid, needs_by_eid, actions, kind):
    for a in actions:
        eid = a.get("effect") or "?"
        if kind == "cost":
            items = R.cost_filters(a)
        else:
            items = R.action_requirements(a)
        for it in items:
            if not (it["zones"] or R.filter_is_specific(it["filter"])):
                continue
            if it["zones"] and not set(it["zones"]) & {
                    "hand", "mzone", "szone", "deck", "extra", "grave",
                    "removed"}:
                continue
            key = eid if eid in needs_by_eid else "?"
            bucket = needs_by_eid.setdefault(key, [])
            if _has_need(bucket, it["zones"], it["filter"]):
                continue
            nkind = "pay_cost" if kind == "cost" else "require_target"
            bucket.append(M.need(cid, eid, nkind, it["zones"], it["filter"],
                                 it["min"], kind == "cost", False,
                                 it.get("cost") or it.get("role") or "",
                                 "r251_action", "self"))


def _effect_outputs(cid, eff, eid, conds, exo, supply_items, cap_items):
    outs = []
    seen = set()
    for s, outputs, _exo in supply_items:
        for o in outputs:
            if (o, exo) in seen:
                continue
            seen.add((o, exo))
            outs.append({"cid": int(cid), "eid": eid, "tag": o,
                         "realized": not exo, "conditional": bool(exo),
                         "conditions": conds, "supply_kind": s.get("kind"),
                         "source": "r23_semantics"})
    primary = {o["tag"] for o in outs if o["tag"] not in ("utility",)}
    if not primary:
        for c in cap_items:
            o = R.cap_output(c["cap"])
            if o in seen:
                continue
            seen.add(o)
            outs.append({"cid": int(cid), "eid": eid, "tag": o,
                         "realized": not exo,
                         "conditional": bool(exo), "conditions": conds,
                         "supply_kind": c["cap"], "source": "r251_action"})
    return outs

def _normal_summonable(cid):
    try:
        from experiments.circular_v2.r253 import filters as FL
        return bool(FL.normal_summonable(int(cid)))
    except Exception:
        return False


def _is_hand_trap(sem, output_rows):
    tags = {o["tag"] for o in output_rows}
    if not (tags & {"negate", "hand_rip", "removal", "lock"}):
        return False
    for eff in sem.get("effects") or ():
        if eff.get("kind") == "quick" and "hand" in (eff.get("zones") or []):
            if any(d.get("kind") == "consume_self"
                   for d in eff.get("demands") or ()):
                return True
    return False


def _setcodes(sc):
    sc = int(sc or 0)
    out, shift = [], 0
    while sc and shift <= 48:
        v = (sc >> shift) & 0xFFFF
        if v:
            out.append(v)
        shift += 16
    return out
