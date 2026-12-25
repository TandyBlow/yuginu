"""State transitions with full per-step diffs (zones, counters, events)."""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import state as ST
from experiments.circular_v2.r23 import triggers as TRG
from experiments.circular_v2.r231 import patches

from .transition_diff import OPP_ZONES, ZONES, diff, zone_index

_CURRENT = []
_WRAPPED = False


def _ev_sig(ev):
    return {"type": ev.get("type"), "cid": ev.get("subject_cid"),
            "uid": ev.get("subject_uid"), "cause": ev.get("cause"),
            "count": ev.get("count")}


def install_event_hook():
    """Capture raw events before r23 _finalize clears them."""
    global _WRAPPED
    patches.install()
    if _WRAPPED:
        return
    orig = TRG.collect

    def _collect(state, events):
        out = orig(state, events)
        _CURRENT.append({
            "events": [_ev_sig(e) for e in (events or ())],
            "pending": [{"cid": p.get("cid"), "eid": p.get("eid"),
                         "event_type": p.get("event_type"),
                         "inst_uid": p.get("inst_uid")} for p in out]})
        return out
    TRG.collect = _collect
    _WRAPPED = True


def act_summary(act):
    t = act.get("type")
    out = {"type": t}
    if t in ("normal_summon", "tribute_summon", "set_trap",
             "activate_place"):
        out["cid"] = int(act.get("cid") or 0)
        out["uid"] = act.get("inst_uid")
        if t == "tribute_summon":
            out["tributes"] = list(act.get("uids") or ())
    elif t in ("activate", "trigger"):
        out["cid"] = int(act.get("cid") or 0)
        out["uid"] = act.get("inst_uid")
        out["eid"] = act.get("eid")
        out["zone"] = act.get("zone")
    elif t == "extra_summon":
        out["cid"] = int(act.get("cid") or 0)
        out["materials"] = list(act.get("uids") or ())
    elif t == "skip_pending":
        out["skipped"] = True
    eff = act.get("eff") or {}
    if eff.get("hopt_key"):
        out["hopt"] = eff.get("hopt_key")
    if eff.get("kind"):
        out["kind"] = eff.get("kind")
    return out


def dedup_key(state, act):
    """Same-cid interchangeable entities collapse to one successor state."""
    t = act.get("type")
    if t in ("extra_summon", "tribute_summon"):
        cids = []
        for uid in act.get("uids") or ():
            _, x = ST.find_inst(state, uid)
            cids.append(int(x["cid"]) if x else -1)
        return (t, int(act.get("cid") or 0), tuple(sorted(cids)))
    if t in ("activate", "trigger"):
        return (t, int(act.get("cid") or 0), str(act.get("eid") or ""),
                str(act.get("zone") or ""))
    return (t, int(act.get("cid") or 0))


def stochastic(act):
    eff = act.get("eff") or {}
    for s in eff.get("supplies") or ():
        if s.get("kind") == "draw":
            continue
        if s.get("random"):
            return True
    return False


def _apply(state, act, cap):
    if act.get("type") == "skip_pending":
        s2 = state.clone()
        s2.pending = []
        s2.events = []
        return [s2]
    return AC.apply_action(state, act, cap=cap)


def step(state, act, cap=2):
    """Apply one action; return [{state, diff, events, action}]."""
    install_event_hook()
    _CURRENT.clear()
    outs = _apply(state, act, cap)
    captured = list(_CURRENT)
    _CURRENT.clear()
    evs, seen = [], set()
    for c in captured:
        for e in c["events"]:
            k = (e.get("type"), e.get("cid"), e.get("uid"), e.get("cause"))
            if k not in seen:
                seen.add(k)
                evs.append(e)
    summary = act_summary(act)
    return [{"state": s2, "state_before": state, "diff": diff(state, s2),
             "events": evs, "action": summary, "act": act}
            for s2 in outs]
