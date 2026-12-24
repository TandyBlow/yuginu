"""Context execution, trace compaction and resource vectors for roles."""
from . import explore as EX
from . import identity as ID
from . import state as ST
from . import contexts as CTX


def compact_trace(trace):
    out = []
    for a in trace or ():
        item = {"type": a.get("type")}
        if a.get("cid") is not None:
            item["cid"] = a.get("cid")
            item["name"] = ID.name(a.get("cid"))
        if a.get("eid") is not None:
            item["eid"] = a.get("eid")
        if a.get("materials"):
            item["materials"] = a.get("materials")
        if a.get("added"):
            item["added"] = a["added"]
            item["added_names"] = {k: [ID.name(c) for c in v]
                                   for k, v in a["added"].items()}
        out.append(item)
    return out


def _trace_uses(trace, cid):
    if cid is None:
        return True
    for a in trace or ():
        if a.get("cid") == cid:
            return True
    return False


def summarize(res, cid=None):
    recs = res.get("records") or []
    effs = [r for r in recs if r.get("effective")]
    effs_c = effs
    if cid is not None:
        effs_c = [r for r in effs if _trace_uses(r["trace"], cid)]
    chosen = effs_c[0] if effs_c else None
    if chosen is None and recs:
        chosen = recs[-1]
    out = {
        "effective": bool(effs_c),
        "effective_any": bool(res.get("effective")),
        "effective_using_card": bool(effs_c),
        "nodes": res.get("nodes", 0),
        "states": res.get("states", 0),
        "truncated": res.get("truncated") or {},
        "budget_exhausted": bool(res.get("budget_exhausted")),
        "depth_exhausted": bool(res.get("depth_exhausted")),
        "stopped_early": bool(res.get("stopped_early")),
        "evidence": chosen.get("effective") if chosen else [],
        "trace": compact_trace(chosen["trace"]) if chosen else [],
        "metrics": chosen.get("metrics") if chosen else {},
        "effective_records": len(effs),
        "effective_records_with_card": len(effs_c),
    }
    return out


def vec_resource(res):
    recs = res.get("records") or []
    return {
        "max_extra": max((len(r["metrics"].get("extra_summoned") or ())
                          for r in recs), default=0),
        "max_fetched_sent": max(
            (r["metrics"].get("fetched", 0) +
             r["metrics"].get("deck_sent", 0) for r in recs), default=0),
        "max_board": max((r["metrics"].get("board", 0) for r in recs),
                         default=0),
        "effective_records": sum(1 for r in recs if r.get("effective")),
    }


def vec_better(a, b):
    return (a["max_extra"], a["max_fetched_sent"], a["effective_records"]) > \
        (b["max_extra"], b["max_fetched_sent"], b["effective_records"])


def run(name, cid, deck, depth=5, budget=350, choice_cap=4, partner=None):
    st = CTX.make_context(name, cid, deck, partner=partner)
    res = EX.explore(st, depth=depth, budget=budget, choice_cap=choice_cap,
                     stop_on_effective=True)
    return res


def summarize_state(name, state, cid, depth=5, budget=350, choice_cap=4):
    res = EX.explore(state, depth=depth, budget=budget,
                     choice_cap=choice_cap, stop_on_effective=True)
    return summarize(res, cid), res


def baseline_s2(cid, deck, depth=5, budget=350, choice_cap=4):
    st = CTX.make_context("S2_field_body", cid, deck)
    st.hand = [x for x in st.hand if x["cid"] != cid]
    res = EX.explore(st, depth=depth, budget=budget, choice_cap=choice_cap,
                     stop_on_effective=True)
    return summarize(res), res


def needs_grave_context(cs):
    for eff in cs.get("effects") or ():
        for d in eff.get("demands") or ():
            if "grave" in (d.get("zones") or []) or \
                    any("grave" in (a.get("zones") or [])
                        for a in d.get("alternatives") or ()):
                return True
        for s in eff.get("supplies") or ():
            if "grave" in (s.get("zones") or []):
                return True
    return False


def has_grave_effect(cs):
    for eff in cs.get("effects") or ():
        if eff.get("trigger_like") and eff.get("trigger_subject_self") and \
                "TO_GRAVE" in (eff.get("trigger_events") or []):
            return True
        if eff.get("active") and set(eff.get("zones") or []) & \
                {"grave", "removed"}:
            return True
    return False
