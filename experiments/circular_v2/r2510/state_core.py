"""Explicit resource state S=(D,H,F,G,B,X,U,L,E,T,Q) for R25.10."""
import copy
from collections import Counter

ZONES = ("hand", "field", "grave", "banished", "szone")
ZONE_NAMES = {"HAND": "hand", "MZONE": "field", "ONFIELD": "field",
              "GRAVE": "grave", "REMOVED": "banished", "BANISHED": "banished",
              "SZONE": "szone", "EXTRA": "extra", "DECK": "deck"}
MAX_OPENING = 5


def new_state():
    return {
        "opening": [], "next_slot": 0,
        "hand": Counter(), "field": Counter(), "grave": Counter(),
        "banished": Counter(), "szone": Counter(),
        "symbolic": {z: [] for z in ZONES},
        "deck_req": Counter(), "extra_req": Counter(),
        "deck_roles": {}, "extra_roles": {},
        "normal_used": False, "hopt": Counter(), "sp_used": Counter(),
        "events": [],
        "steps": [], "reasons": [], "locks": [], "external": [],
        "notes": [], "depth": 0, "flags": {}, "trace": [],
    }


def clone(st):
    ns = dict(st)
    for z in ZONES:
        ns[z] = st[z].copy()
        ns["symbolic"] = {k: [dict(e) for e in v]
                          for k, v in st["symbolic"].items()}
    ns["opening"] = [dict(s) for s in st["opening"]]
    ns["deck_req"] = st["deck_req"].copy()
    ns["extra_req"] = st["extra_req"].copy()
    ns["hopt"] = st["hopt"].copy()
    ns["sp_used"] = st["sp_used"].copy()
    ns["deck_roles"] = {k: list(v) for k, v in st["deck_roles"].items()}
    ns["extra_roles"] = {k: list(v) for k, v in st["extra_roles"].items()}
    for k in ("events", "steps", "reasons", "locks", "external", "notes",
              "trace"):
        ns[k] = [dict(x) if isinstance(x, dict) else x for x in st[k]]
    ns["flags"] = copy.deepcopy(st["flags"])
    return ns


def opening_size(st):
    return len(st["opening"])


def add_slot(st, cid=None, flt=None, role="", reason="", bind_hand=True):
    """Add an opening-hand requirement slot; concrete cid becomes available."""
    if opening_size(st) >= MAX_OPENING:
        return None
    sid = st["next_slot"]
    st["next_slot"] += 1
    slot = {"id": sid, "cid": int(cid) if cid is not None else None,
            "filter": flt or {}, "role": role, "reason": reason,
            "spent": False, "symbolic": False}
    st["opening"].append(slot)
    if bind_hand and cid is not None:
        st["hand"][int(cid)] += 1
    elif bind_hand and cid is None:
        st["symbolic"]["hand"].append({"filter": flt or {}, "slot": sid,
                                       "origin": "opening"})
    st["trace"].append({"kind": "opening_slot", "slot": sid,
                        "cid": slot["cid"], "filter": slot["filter"],
                        "role": role, "reason": reason})
    return sid


def spend_generic_slot(st, flt, to_zone, role="", reason="", origin=""):
    """Create+spend a generic opening slot as a cost; returns slot or None."""
    cid = None
    sid = add_slot(st, cid=None, flt=flt or {}, role=role or "generic_cost",
                   reason=reason, bind_hand=False)
    if sid is None:
        return None
    slot = st["opening"][sid]
    slot["spent"] = True
    slot["symbolic"] = True
    ent = {"filter": flt or {}, "slot": sid, "origin": origin or role}
    st["symbolic"][to_zone].append(ent)
    st["trace"].append({"kind": "spend_generic", "slot": sid,
                        "filter": flt or {}, "to": to_zone, "origin": origin})
    return sid


def spend_existing_slot(st, slot_id, to_zone, origin=""):
    for s in st["opening"]:
        if s["id"] == slot_id and not s["spent"]:
            s["spent"] = True
            s["symbolic"] = True
            ent = {"filter": s.get("filter") or {}, "slot": slot_id,
                   "origin": origin or s.get("role")}
            st["symbolic"][to_zone].append(ent)
            st["trace"].append({"kind": "spend_existing", "slot": slot_id,
                                "to": to_zone, "origin": origin})
            return True
    return False


def add_deck_req(st, cid, role, reason, count=1, extra=False):
    cid = int(cid)
    if extra:
        st["extra_req"][cid] += count
        st["extra_roles"].setdefault(cid, []).append(
            {"role": role, "reason": reason})
    else:
        st["deck_req"][cid] += count
        st["deck_roles"].setdefault(cid, []).append(
            {"role": role, "reason": reason})
    return cid


def add_extra_req(st, cid, role, reason, count=1, extra=True):
    cid = int(cid)
    st["extra_req"][cid] += count
    st["extra_roles"].setdefault(cid, []).append(
        {"role": role, "reason": reason})
    return cid


def consume(st, zone, cid, n=1):
    cid = int(cid)
    if st[zone].get(cid, 0) < n:
        return False
    st[zone][cid] -= n
    if st[zone][cid] <= 0:
        del st[zone][cid]
    return True


def move_card(st, cid, src, dst, n=1):
    if not consume(st, src, cid, n):
        return False
    if dst in ZONES:
        st[dst][int(cid)] += n
    return True
