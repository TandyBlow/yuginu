"""Forward action availability, requirements and trigger matching rules."""
from collections import Counter

from . import semantics as SM, state as ST


SUMMON_KINDS = {"SUMMON_SUCCESS", "SPSUMMON_SUCCESS", "FLIP_SUMMON_SUCCESS",
                "NORMAL_SUMMONED"}
CONT_STAY = 0x20000 | 0x40000 | 0x80000


def _deck_has(pool, flt, opts, zone="DECK", st=None):
    if zone == "DECK":
        avail = opts.get("deck_avail")
        if avail is not None and st is not None:
            used = st.get("deck_req") or {}
            cands = [c for c in pool.query(flt or {}, zone="DECK")
                     if int(avail.get(c, avail.get(str(c), 0))) >
                     int(used.get(c, 0))]
            return bool(cands)
        return bool(pool.query(flt or {}, zone="DECK", cap=1))
    if opts.get("extra_pool"):
        avail = opts.get("extra_avail")
        if avail is not None and st is not None:
            used = st.get("extra_req") or {}
            return any(
                pool.matches(c, flt or {}) and
                int(avail.get(c, avail.get(str(c), 0))) > int(used.get(c, 0))
                for c in opts["extra_pool"])
        return any(pool.matches(c, flt or {}) for c in opts["extra_pool"])
    avail = opts.get("extra_avail")
    if avail is not None and st is not None:
        used = st.get("extra_req") or {}
        cands = [c for c in pool.query(flt or {}, zone="EXTRA")
                 if int(avail.get(c, avail.get(str(c), 0))) > int(used.get(c, 0))]
        return bool(cands)
    return bool(pool.query(flt or {}, zone="EXTRA", cap=1))


def clause_ok(st, pool, cid, act, cl, opts):
    if (cl.get("owner") or "self") == "opponent":
        return bool(opts.get("allow_external"))
    flt = cl.get("filter") or {}
    mn = int(cl.get("min") or 1)
    zones = [str(z).upper() for z in (cl.get("zones") or ())] or ["HAND", "MZONE"]
    cnt = 0
    for z in zones:
        if z == "DECK":
            if _deck_has(pool, flt, opts, "DECK", st=st):
                cnt = max(cnt, mn)
        elif z == "EXTRA":
            if _deck_has(pool, flt, opts, "EXTRA", st=st):
                cnt = max(cnt, mn)
        else:
            zn = ST.ZONE_NAMES.get(z)
            if zn is None:
                zn = "field" if z in ("FIELD", "ONFIELD") else z.lower()
            if zn in ST.ZONES:
                cnt += len(ST.matching_in(st, zn, flt))
    return cnt >= mn


def reqs_ok(st, pool, cid, act, opts):
    for grp in act.get("reqs") or ():
        if grp and not any(clause_ok(st, pool, cid, act, cl, opts)
                           for cl in grp):
            return False
    fo = act.get("field_only")
    if fo is not None:
        fld = list(st["field"].keys())
        if fld and not all(pool.matches(c, fo) for c in fld):
            return False
    return True


def _match_trigger(st, cid, act):
    """Return list of event positions that can trigger this action."""
    evs = set(act.get("events") or ())
    txt = act.get("text") or ""
    out = []
    for i, ev in enumerate(st["events"]):
        k = ev.get("kind")
        if k not in evs and not (k == "SPSUMMON_SUCCESS" and
                                 "SUMMON_SUCCESS" in evs):
            continue
        if k == "TO_GRAVE":
            if "丢弃" in txt and not ev.get("discard"):
                continue
            if "从卡组" in txt and ev.get("from_zone") != "DECK":
                continue
            if "从手卡" in txt and ev.get("from_zone") != "HAND":
                continue
        if k in ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS"):
            if "融合召唤" in txt and not ev.get("fusion"):
                continue
            if "通常召唤" in txt and not ev.get("normal"):
                continue
            if "特殊召唤" in txt and "召唤·特殊召唤" not in txt and \
                    "召唤·特殊召唤" not in txt and k != "SPSUMMON_SUCCESS" \
                    and not ev.get("token"):
                continue
        out.append(i)
    if act.get("self_trigger"):
        out = [i for i in out if st["events"][i].get("cid") == int(cid)]
    elif act.get("field_event"):
        out = [i for i in out if st["events"][i].get("cid") is not None]
    return out


def _hopt_ok(st, act):
    n = int(act.get("hopt_n") or 99)
    if n > 90:
        return True
    return int(st["hopt"].get(str(act.get("hopt") or ""), 0)) < n


def _src_zones(st, cid, act):
    out = []
    for z in act.get("zones") or ():
        z = str(z).upper()
        if z == "HAND" and st["hand"].get(cid, 0) > 0:
            out.append("HAND")
        elif z in ("MZONE", "ONFIELD", "FIELD") and st["field"].get(cid, 0) > 0:
            out.append("MZONE")
        elif z == "SZONE" and st["szone"].get(cid, 0) > 0:
            out.append("SZONE")
        elif z == "GRAVE" and st["grave"].get(cid, 0) > 0:
            out.append("GRAVE")
        elif z in ("REMOVED", "BANISHED") and st["banished"].get(cid, 0) > 0:
            out.append("REMOVED")
    if act.get("tkind") == "grave" and "GRAVE" not in out and \
            st["grave"].get(cid, 0) > 0:
        out.append("GRAVE")
    return out


def _action_available(st, pool, cid, act, src, opts):
    if act.get("tkind") == "unsupported_trigger":
        return False
    if not act.get("moves") and not act.get("fusion"):
        return False
    if "互相连接" in (act.get("text") or ""):
        return False
    for grp in act.get("reqs") or ():
        if any((cl.get("owner") or "self") == "unknown" for cl in grp):
            return False
    if act.get("external") and not opts.get("allow_external"):
        return False
    if not _hopt_ok(st, act):
        return False
    if not reqs_ok(st, pool, cid, act, opts):
        return False
    tkind = act.get("tkind")
    if tkind is None:
        return True
    if tkind == "summon":
        if "summon" not in act.get("events", []) and "SPSUMMON_SUCCESS" not in \
                (act.get("events") or []):
            pass
    positions = _match_trigger(st, cid, act)
    if not positions:
        return False
    fired = {tuple(x) for x in (st["flags"].get("fired_triggers") or ())}
    for p in positions:
        if (int(cid), act.get("eid"), p) not in fired:
            return True
    return False


def _snap(st, op, cid):
    return {"step": len(st["steps"]), "op": op, "card": int(cid),
            "hand": {str(k): int(v) for k, v in st["hand"].items()},
            "field": {str(k): int(v) for k, v in st["field"].items()},
            "grave": {str(k): int(v) for k, v in st["grave"].items()},
            "banished": {str(k): int(v) for k, v in st["banished"].items()},
            "szone": {str(k): int(v) for k, v in st["szone"].items()},
            "normal_used": bool(st["normal_used"]),
            "locks": [x.get("kind") for x in st["locks"]]}

