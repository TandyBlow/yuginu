"""Cost payment entity helpers (split from forward_costs)."""
from . import semantics as SM, state as ST


def _excl_self(act, cid, flt):
    if cid is None:
        return ()
    txt = act.get("text") or ""
    if ("其他" in txt or "这张卡以外" in txt or "自身以外" in txt) and \
            SM.filter_match(cid, flt or {}):
        return (int(cid),)
    return ()


def _pick_from_zone(st, pool, flt, zone, cid, act, opts, limit=4):
    z = ST.ZONE_NAMES.get(str(zone).upper(), str(zone).lower())
    if z not in ST.ZONES:
        return []
    excl = _excl_self(act, cid, flt)
    got = ST.matching_in(st, z, flt or {}, exclude=excl)
    cids = [v for k, v in got if k == "cid"]
    syms = [st["symbolic"][z][v] for k, v in got if k == "sym"]
    out = []
    for c in sorted(cids, key=lambda x: (0 if pool.feat(x)["gy_actions"] else 1, x)):
        out.append({"cid": c, "zone": z, "sym": False, "filter": flt or {}})
        if len(out) >= limit:
            break
    for e in syms:
        if len(out) >= limit + 2:
            break
        ef = e.get("filter") or {}
        out.append({"cid": None, "zone": z, "sym": True, "entity": e,
                    "filter": ef,
                    "bind": flt if (not ef and flt) else None})
    return out


def _move_entity(st, ent, dst):
    z = ent["zone"]
    if ent["sym"]:
        try:
            st["symbolic"][z].remove(ent["entity"])
        except ValueError:
            return False
        slot = ent["entity"].get("slot")
        if slot is not None and ent["entity"].get("origin") == "opening":
            ST.mark_slot_spent(st, slot)
        if ent.get("bind") and slot is not None:
            ST.bind_slot(st, slot, ent["bind"])
        return True
    return ST.consume(st, z, ent["cid"], 1)


def _add_ent(st, ent, dst):
    if ent["sym"]:
        e = dict(ent["entity"])
        if ent.get("bind"):
            e["filter"] = dict(ent["bind"])
        st["symbolic"][dst].append(e)
    else:
        st[dst][int(ent["cid"])] += 1

