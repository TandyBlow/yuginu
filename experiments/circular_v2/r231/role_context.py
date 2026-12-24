"""Context runner, card-use predicate and capability comparison."""
from experiments.circular_v2.r23 import identity as ID

from . import contexts_v2 as CTX
from . import explore_v2 as EX2
from . import patches

ROLE_ORDER = (
    "starter_direct", "starter_indirect", "starter_pseudo",
    "starter_conditional", "starter_extender", "extender_pre",
    "extender_post", "extender_any", "search_access", "random_gain",
    "engine_piece", "material_for_extra", "support", "interaction",
    "terminal_resource", "revive_utility", "normal_summon_body",
    "hand_brick",
)


def _remove_card(st, cid, ctxname):
    zones = ("grave",) if ctxname == "S4_grave_self" else (
        ("szone", "fzone", "mzone") if ctxname == "S5_trap_set" else ("hand",))
    for z in zones:
        lst = getattr(st, z)
        for i, x in enumerate(lst):
            if x["cid"] == cid:
                del lst[i]
                return True
    if st.extra.get(int(cid), 0) > 0:
        st.extra[int(cid)] = 0
        return True
    return False


def _uses_card(rec, cid):
    """Card must contribute via its own effect/summon, not generic material."""
    try:
        cs = patches._semantics(cid)
    except Exception:
        cs = {}
    effs = cs.get("effects") or []
    for step in rec.get("trace") or ():
        if step.get("cid") != cid:
            continue
        t = step.get("type")
        if t in ("activate", "trigger"):
            from . import capability as CAP
            eff = next((e for e in effs
                        if e.get("eid") == step.get("eid")), None)
            if eff is None:
                continue
            kinds = {s.get("kind") for s in eff.get("supplies") or ()}
            if kinds & (CAP.EFFECTIVE_SUPPLY | CAP.TERMINAL_SUPPLY |
                        {"extra_normal_summon"}):
                return True
            continue
        if t == "extra_summon":
            return True
        if t in ("normal_summon", "tribute_summon"):
            for e in effs:
                if e.get("kind") in ("field", "continuous", "single",
                                     "passive"):
                    zs = e.get("zones") or []
                    kinds = {s.get("kind") for s in e.get("supplies") or ()}
                    meaningful = bool(kinds - {"interaction", "utility"}) or \
                        bool(e.get("locks"))
                    if (not zs or "mzone" in zs or "emz" in zs) and meaningful:
                        return True
    return False


def _cap_items(cap):
    items = set()
    for t in cap.get("terminal") or ():
        items.add(("term", t.get("cid"), t.get("eid"), t.get("zone"),
                   t.get("reason")))
    for x in cap.get("extra") or ():
        items.add(("extra", x.get("cid")))
    for a in cap.get("actions") or ():
        items.add(("act", a.get("type"), a.get("cid"), a.get("eid")))
    for f in cap.get("field_power") or ():
        items.add(("field", f.get("cid"), f.get("zone"), f.get("reason")))
    if cap.get("extra_normal"):
        items.add(("extra_normal",))
    return items


def _best(res, cid, baseline):
    b_recs = baseline.get("records") or []
    bcap = max((r["capability"]["cap_count"] for r in b_recs), default=0)
    b_eff = bool(baseline.get("effective"))
    b_items = set()
    for r in b_recs:
        b_items |= _cap_items(r["capability"])
    cand = []
    for r in res.get("records") or ():
        if not r.get("stochastic") and r["capability"]["effective"] and \
                _uses_card(r, cid):
            gain = r["capability"]["cap_count"] - bcap
            new = len(_cap_items(r["capability"]) - b_items)
            cand.append((new, gain, r["depth"], r))
    if not cand:
        return None
    cand.sort(key=lambda x: (-x[0], -x[1], x[2]))
    new, gain, _, r = cand[0]
    r["_gain"] = gain
    r["_new_items"] = new
    r["_improves"] = new > 0 or gain > 0 or (
        r["capability"]["effective"] and not b_eff)
    r["_baseline_eff"] = b_eff
    return r


def _trace_expands(trace, cid):
    cs = patches._semantics(cid)
    by_eid = {e.get("eid"): e for e in cs.get("effects") or ()}
    expand = {"self_summon", "summon", "search", "to_hand", "send_to_grave",
              "tokens", "extra_normal_summon", "place_field", "destroy",
              "banish", "steal"}
    for step in trace or ():
        if step.get("cid") != cid:
            continue
        eff = by_eid.get(step.get("eid"))
        if eff is None:
            continue
        if any(s.get("kind") in expand for s in eff.get("supplies") or ()):
            return True
    return False


def run_context(name, cid, deck, partner=None, depth=4, budget=200,
                choice_cap=2):
    patches.install()
    st = CTX.make_context(name, cid, deck, partner=partner)
    base = CTX.make_context(name, cid, deck, partner=partner)
    _remove_card(base, cid, name)
    res = EX2.explore(st, depth=depth, budget=budget,
                      choice_cap=choice_cap)
    bres = EX2.explore(base, depth=depth, budget=budget,
                       choice_cap=choice_cap)
    best = _best(res, cid, bres)
    return {
        "context": name, "partner": partner,
        "effective": bool(res.get("effective")),
        "baseline_effective": bool(bres.get("effective")),
        "improves": bool(best and best.get("_improves")),
        "gain": best.get("_gain") if best else 0,
        "new_items": best.get("_new_items") if best else 0,
        "nodes": res.get("nodes"), "states": res.get("states"),
        "budget_exhausted": res.get("budget_exhausted"),
        "depth_exhausted": res.get("depth_exhausted"),
        "trace": (best.get("trace") if best else None),
        "capability": (best.get("capability") if best else None),
        "stochastic": bool(best and best.get("stochastic")),
    }


def _hopt_conflict(res_starter, res_ext):
    if not res_starter or not res_ext:
        return False
    a = set(res_starter.get("capability", {}).get("hopt_used") or [])
    b = set(res_ext.get("capability", {}).get("hopt_used") or [])
    ca = {s.get("cid") for s in res_starter.get("trace") or ()}
    cb = {s.get("cid") for s in res_ext.get("trace") or ()}
    return bool(a & b) or (ca & cb and len(ca) == 1)
