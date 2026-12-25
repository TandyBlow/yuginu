"""R25.6 action application: record DECK costs in steps for legal compile."""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r255 import plan_state as PS, semantics as SM
from experiments.circular_v2.r255 import support_index as SI
from experiments.circular_v2.r255.plan_costs import (ZKEY, _cost_options,
                                                     _move_zone, _pay_costs)
from experiments.circular_v2.r255.plan_moves import apply_moves


def _reqs_ok(st, cid, act, opts):
    for grp in act.get("reqs") or ():
        ok = False
        for cl in grp:
            owner = cl.get("owner") or "self"
            if owner == "opponent":
                ok = True
                continue
            if owner != "self":
                continue
            zones = [str(z).upper() for z in cl.get("zones") or ()]
            flt = cl.get("filter") or {}
            if any(st.get(ZKEY.get(z) or "", {}).get(c, 0) > 0 and
                   SM.matches(c, flt)
                   for z in zones for c in list(st.get(ZKEY.get(z) or "",
                                                         {}))):
                ok = True
                break
            if "DECK" in zones and opts.get("allow_support", True):
                ex = tuple([cid] + list(st.get("support", {})))
                sup = SI.first_support(flt, exclude=ex, limit=1, zone="DECK")
                if sup:
                    PS.add_support(st, sup[0], flt)
                    ok = True
                    break
            if "HAND" in zones and opts.get("allow_support", True) and \
                    st["hand_used"] < 5:
                ex = tuple([cid] + list(st.get("hand_init") or ()) +
                           list(st.get("support", {})))
                sup = SI.first_support(flt, exclude=ex, limit=1, zone="DECK")
                if sup:
                    if st["deck"].get(sup[0], 0) <= 0:
                        PS.add_support(st, sup[0], flt)
                    if PS.ensure_hand(st, sup[0]):
                        ok = True
                        break
            if "EXTRA" in zones and opts.get("allow_support", True):
                sup = SI.first_support(flt, exclude=(cid,), limit=1,
                                       zone="EXTRA")
                if sup:
                    PS.add_support(st, sup[0], flt)
                    ok = True
                    break
        if not ok:
            return False
    return True


def apply_action(st, cid, act, src_zone, trig, opts):
    st0 = PS.clone(st)
    deps = list(st0["deps"])
    for p in sorted(st0["prov"].get(cid, ())):
        if p != cid:
            deps.append({"from": p, "to": cid, "via": "source_used"})
    if (trig or {}).get("event"):
        ev = trig["event"]
        prod = ev.get("source_cid")
        if prod and prod != cid:
            deps.append({"from": prod, "to": cid, "via": "trigger_" +
                         str(ev.get("kind"))})
        elif ev.get("cid") is not None and int(ev["cid"]) != cid:
            deps.append({"from": int(ev["cid"]), "to": cid,
                         "via": "trigger_" + str(ev.get("kind"))})
    if (trig or {}).get("external"):
        ext = trig["external"]
        if not any(e.get("kind") == ext and e.get("card") == cid
                   for e in st0["external"]):
            st0["external"].append({"kind": ext, "card": cid,
                                    "eid": act["eid"]})
    results = []
    for costs in _cost_options(st0, cid, act, src_zone, opts):
        s = PS.clone(st0)
        evs = _pay_costs(s, costs)
        if evs is None:
            continue
        for spec in costs:
            for p in list(s["prov"].get(spec["cid"], ())):
                if p != cid:
                    deps.append({"from": p, "to": cid, "via": "cost_used"})
        if not _reqs_ok(s, cid, act, opts):
            continue
        s["deps"] = list(deps)
        step = {"op": "activate" if act["tkind"] is None else "trigger",
                "card": cid, "effect": act["eid"]}
        ecost = [{"cid": x["cid"], "zone": x["from_zone"]}
                 for x in costs if not x.get("self") and
                 x["from_zone"] in ("HAND", "GRAVE", "MZONE", "SZONE",
                                    "DECK")]
        if ecost:
            step["costs"] = ecost
        for s2, step2, outcome, evs2 in apply_moves(
                s, cid, act, src_zone, step, list(evs), opts):
            _finish(s2, cid, act, step2, outcome, evs2)
            results.append(s2)
    return results


def _finish(st, cid, act, step, outcome, evs):
    if act.get("kind") == "activate" and \
            (C.is_spell(cid) or C.is_trap(cid)) and \
            st["hand"].get(cid, 0) > 0:
        _move_zone(st, cid, "hand", "GRAVE")
    st["used"][act["hopt"]] += 1
    st["window"] = evs
    st["steps"].append(step)
    st["outcomes"].append(outcome)
    for tag in outcome.get("payoffs") or ():
        if tag not in st["payoffs"]:
            st["payoffs"].append(tag)
    for ext in outcome.get("external") or ():
        if not any(e.get("kind") == ext.get("kind") and
                   e.get("cid") == ext.get("cid") for e in st["external"]):
            st["external"].append(ext)
    st["depth"] += 1
