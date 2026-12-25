"""Toy action enumeration and application."""
from .toy_state import (DEFS, C, _collect, _cond_ok, _op_ok, normal_slots,
                        _spend_normal_after)
from .toy_ops import _apply_ops


def actions(st):
    out = []
    if st.pending:
        for p in st.pending:
            u, c, eid = p
            tr = next((t for t in DEFS[c]["triggers"] if t["eid"] == eid),
                      None)
            if tr and all(_op_ok(st, u, c, op) for op in tr["ops"]):
                hk = tr.get("hopt")
                if not (hk and hk in st.hopt):
                    out.append(("trigger", u, c, eid))
        out.append(("skip",))
        return out
    ns_ok = normal_slots(st) > 0 and len(st.field) < 5
    if ns_ok:
        for u, c in st.hand:
            card = DEFS[c]
            if card["kind"] != "monster":
                continue
            if card["level"] <= 4:
                out.append(("ns", u, c))
            elif st.field:
                need = 1 if card["level"] <= 6 else 2
                if len(st.field) >= need:
                    mats = tuple(x[0] for x in st.field[:need])
                    out.append(("tribute", u, c, mats))
    for u, c in st.hand:
        card = DEFS[c]
        if card["kind"] == "trap":
            if len(st.szone) < 5:
                out.append(("set", u, c))
            continue
        if card["kind"] == "spell":
            for eid, e in card["effects"].items():
                if "hand" in e["where"] and _cond_ok(st, e["cond"], u) and \
                        all(_op_ok(st, u, c, op) for op in e["ops"]):
                    hk = e.get("hopt")
                    if not (hk and hk in st.hopt):
                        out.append(("effect", u, c, eid, "hand"))
    for zone in ("hand", "field", "grave"):
        for u, c in getattr(st, zone):
            card = DEFS[c]
            if card["kind"] != "monster":
                continue
            for eid, e in card["effects"].items():
                if zone not in e["where"]:
                    continue
                if _cond_ok(st, e["cond"], u) and \
                        all(_op_ok(st, u, c, op) for op in e["ops"]):
                    hk = e.get("hopt")
                    if not (hk and hk in st.hopt):
                        out.append(("effect", u, c, eid, zone))
    if st.extra and st.field and "no_extra" not in st.locks:
        ex = st.extra[0]
        for u, c in st.field:
            out.append(("extra", ex, (u,)))
    return out


def _apply(st, act):
    k = act[0]
    if k == "skip":
        return [(st.copy(pending=()), [])]
    if k == "ns":
        _, u, c = act
        hand = tuple(x for x in st.hand if x[0] != u)
        s2 = st.copy(hand=hand, field=st.field + ((u, c),))
        s2 = _spend_normal_after(s2, st.normal_used)
        ev = [("SUMMON", u, c)]
        s2 = s2.copy(pending=_collect(s2, ev, st.pending))
        return [(s2, ev)]
    if k == "tribute":
        _, u, c, mats = act
        field = tuple(x for x in st.field if x[0] not in mats)
        grave = list(st.grave)
        ev = []
        for x in st.field:
            if x[0] in mats:
                grave.append(x)
                ev.append(("TO_GRAVE", x[0], x[1]))
        hand = tuple(x for x in st.hand if x[0] != u)
        s2 = st.copy(hand=hand, field=field + ((u, c),),
                     grave=tuple(grave))
        s2 = _spend_normal_after(s2, st.normal_used)
        ev.append(("SUMMON", u, c))
        s2 = s2.copy(pending=_collect(s2, ev, st.pending))
        return [(s2, ev)]
    if k == "set":
        _, u, c = act
        hand = tuple(x for x in st.hand if x[0] != u)
        s2 = st.copy(hand=hand, szone=st.szone + ((u, c),))
        return [(s2, [])]
    if k == "extra":
        ex, mats = act[1], act[2]
        s2 = st.copy(extra=st.extra[1:], next_uid=st.next_uid + 1)
        uid = st.next_uid
        field = tuple(x for x in st.field if x[0] not in mats)
        grave = list(st.grave)
        ev = []
        for x in st.field:
            if x[0] in mats:
                grave.append(x)
                ev.append(("TO_GRAVE", x[0], x[1]))
        s2.field = field + ((uid, ex),)
        s2.grave = tuple(grave)
        s2.extra_used = st.extra_used + 1
        ev.append(("SPSUMMON", uid, ex))
        s2.pending = _collect(s2, ev, st.pending)
        return [(s2, ev)]
    if k in ("effect", "trigger"):
        if k == "effect":
            _, u, c, eid, zone = act
            e = DEFS[c]["effects"][eid]
            base = st.pending
        else:
            _, u, c, eid = act
            tr = next(t for t in DEFS[c]["triggers"] if t["eid"] == eid)
            e = {"where": tr["where"], "cond": {}, "ops": tr["ops"],
                 "hopt": tr.get("hopt")}
            zone = next(z for z in ("field", "hand", "grave")
                        if any(x[0] == u for x in getattr(st, z)))
            base = tuple(p for p in st.pending if p != (u, c, eid))
        s2 = st.copy()
        if e.get("hopt"):
            s2.hopt = s2.hopt | {e["hopt"]}
        if zone == "hand" and DEFS[c]["kind"] == "spell":
            s2.hand = tuple(x for x in s2.hand if x[0] != u)
            s2.szone = s2.szone + ((u, c),)
            zone = "szone"
        res = _apply_ops(s2, u, c, e["ops"], [])
        out = []
        for s3, ev in res:
            if zone == "szone" and k == "effect":
                s3 = s3.copy(szone=tuple(x for x in s3.szone
                                         if x[0] != u),
                             grave=s3.grave + ((u, c),))
            s3 = s3.copy(pending=_collect(s3, ev, base))
            out.append((s3, ev))
        return out
    return []
