"""Scenario A-F probes for one search target."""
from experiments.circular_v2.r25101 import formal_apply as FA
from experiments.circular_v2.r25101 import formal_moves as FM
from experiments.circular_v2.r25101 import formal_search as FS
from experiments.circular_v2.r2510 import state as ST


def _e1_moves(st, pool, opts, cid, target=98567237):
    o = dict(opts)
    o["_allowed_cids"] = [int(cid)]
    out = []
    for mv in FM.expand_formal(st, pool, o):
        if mv[0] != "action" or mv[1] != int(target):
            continue
        if mv[2].get("eid") == "e1":
            out.append(mv)
    return out


def _scenario_a(pool, cid, opts, target=98567237):
    st0 = FS.make_initial(target)
    out = []
    for mv in _e1_moves(st0, pool, opts, cid, target):
        for ns in FM.apply_move_formal(st0, pool, mv, opts):
            if cid not in (ns["steps"][-1].get("search") or ()):
                continue
            pend = FM._legal_pending(ns, pool, opts)
            row = {"step": ns["steps"][-1], "pending": [
                {"cid": p["cid"], "eid": p["eid"],
                 "forced": bool(p.get("forced")),
                 "event": p["event"].get("kind")} for _, p, _, _ in pend]}
            # apply target's own trigger if present
            for idx, p, act, src in pend:
                if int(p["cid"]) != int(cid):
                    continue
                for ns2 in FA.apply_action_formal(
                        ns, pool, p["cid"], act, src, opts, pending_idx=idx,
                        trigger_event=p.get("event")):
                    row["after_trigger"] = {
                        "field": cid in ns2["field"],
                        "grave": cid in ns2["grave"],
                        "hand": cid in ns2["hand"],
                        "steps": len(ns2["steps"]),
                        "n_pending": len(ns2.get("pending") or ())}
                    row["_state"] = ns2
                    out.append(row)
            if not out or all("after_trigger" not in r for r in out):
                row["after_trigger"] = None
                row["_state"] = ns
                out.append(row)
    return out


def _scenario_b(pool, cid, opts, target=98567237):
    st0 = FS.make_initial(target, extra_slots=[{}])
    out = []
    for mv in _e1_moves(st0, pool, opts, cid, target):
        for ns in FM.apply_move_formal(st0, pool, mv, opts):
            s = ns["steps"][-1]
            if cid not in (s.get("search") or ()):
                continue
            disc = [x for x in (s.get("discard") or ()) if x is not None]
            if cid in disc:
                continue
            if ns["hand"].get(cid, 0) < 1:
                continue
            out.append({"discard": s.get("discard"),
                        "hand_has": ns["hand"].get(cid, 0),
                        "_state": ns})
    return out


def _scenario_c(pool, cid, opts, target=98567237):
    st0 = FS.make_initial(target, extra_cids=[cid])
    out = []
    for mv in _e1_moves(st0, pool, opts, cid, target):
        for ns in FM.apply_move_formal(st0, pool, mv, opts):
            if ns["hand"].get(cid, 0) >= 1:
                out.append({"hand_count": ns["hand"].get(cid, 0),
                            "_state": ns})
    return out


def _legal_actions(st, pool, opts, cid):
    out = []
    for mv in FM.expand_formal(st, pool, opts):
        if mv[0] == "action" and mv[1] == int(cid):
            out.append(mv[2].get("eid"))
        elif mv[0] == "trigger" and mv[2] == int(cid):
            out.append("trigger:" + str(mv[3].get("eid")))
    return sorted(set(out))


def _scenario_e(pool, cid, opts, target=98567237):
    st = FS.make_initial(target)
    st["grave"][int(cid)] += 1
    return {"legal": _legal_actions(st, pool, opts, cid),
            "tkind_grave": [a.get("eid") for a in pool.actions(cid)
                            if a.get("tkind") == "grave"]}


def _scenario_f(pool, cid, opts, target=98567237):
    st = FS.make_initial(target)
    st["field"][int(cid)] += 1
    extra = []
    moves = []
    for mv in FM.expand_formal(st, pool, opts):
        if mv[0] == "extra":
            extra.append([mv[1], int(mv[2])])
        elif mv[0] in ("action", "normal", "trigger") and (
                mv[1] == int(cid) or (len(mv) > 2 and mv[2] == int(cid))):
            moves.append(str(mv[0]))
    kinds = {}
    for k, t in extra:
        kinds.setdefault(k, []).append(t)
    return {"extra_counts": {k: len(v) for k, v in kinds.items()},
            "extra_targets": {k: sorted(set(v))[:12]
                              for k, v in kinds.items()},
            "field_actions": sorted(set(moves))}
