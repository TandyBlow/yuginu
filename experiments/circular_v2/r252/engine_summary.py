"""Engine replay summaries and event extraction."""
from collections import Counter

def _summary(snap):
    if not snap:
        return None
    z0 = snap["zones"]["0"]
    return {
        "turn": snap.get("turn_count"), "phase": snap.get("phase"),
        "our_field": [{"code": e["code"], "seq": e["sequence"],
                       "overlays": [o["code"] for o in e.get("overlays", ())]}
                      for e in z0["mzone"]],
        "our_szone": [e["code"] for e in z0["szone"]],
        "our_hand": [e["code"] for e in z0["hand"]],
        "our_grave": [e["code"] for e in z0["grave"]],
        "our_removed": [e["code"] for e in z0["removed"]],
        "opp_field": [{"code": e["code"],
                       "overlays": [o["code"] for o in e.get("overlays", ())]}
                      for e in snap["zones"]["1"]["mzone"]],
    }

def _events(session, start=0):
    out = []
    for e in session.events[start:]:
        if e["kind"] in ("chain_activate", "chain_negated", "chain_disabled",
                         "chain_solved", "special_summon", "summon"):
            out.append({"kind": e["kind"], "code": e.get("code"),
                        "controller": e.get("controller"),
                        "desc_code": e.get("desc_code")})
    return out

def _plan_hand(plan):
    return list(Counter({int(k): int(v) for k, v in
                         (plan.get("hand_req") or {}).items()}).elements())

def _run_inspect(d, st, lua):
    if not lua or st.get("inspect_done"):
        return
    d.session.extras["r252_inspect.lua"] = lua.encode()
    before = len(d.session.core.logs)
    d.session.core.load("r252_inspect.lua")
    st["inspect_logs"] = [
        (e["message"] if isinstance(e, dict) else e)
        for e in d.session.core.logs[before:]]
    st["inspect_done"] = True

def _check_probe(d, st, probe_code):
    evs = [e for e in d.session.events if e["kind"] == "chain_negated"]
    for e in evs:
        if e.get("desc_code") == probe_code or e.get("code") == probe_code:
            st["probe"]["negated"] = True

def _result(d, st, ev0):
    snap = d.session.snapshot2()
    pe0 = st["probe"].get("ev0", len(d.session.events))
    raw_probe = [{k: e[k] for k in ("kind", "code", "controller",
                                     "desc_code", "player", "info")
                  if k in e} for e in d.session.events[pe0:]]
    ne0 = st["probe"].get("neg_ev0")
    if ne0 is not None:
        st["probe"]["negated"] = any(
            e["kind"] in ("chain_negated", "chain_disabled")
            for e in d.session.events[ne0:])
    return {"ok": st["mismatch"] is None, "mismatch": st["mismatch"],
            "trace": st["trace"], "warnings": st["warnings"],
            "probe": st["probe"], "probe_events": raw_probe,
            "probe_log": st.get("probe_log", []),
            "inspect_logs": st.get("inspect_logs", []),
            "pre_probe": st.get("pre_probe"),
            "final": _summary(snap),
            "events": _events(d.session, ev0),
            "core_errors": list(d.session.core.errors)}
