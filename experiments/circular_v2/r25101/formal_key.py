"""Formal state capabilities, keys, resource vectors and dominance."""
import json

from experiments.circular_v2.r2510 import state as ST

VERIFIED = "VERIFIED"
PROVEN_IMPOSSIBLE = "PROVEN_IMPOSSIBLE"
BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
UNSUPPORTED = "UNSUPPORTED"
ENGINE_REJECTED = "ENGINE_REJECTED"
NOT_ATTEMPTED = "NOT_ATTEMPTED"
UNKNOWN = "UNKNOWN"

STATUSES = (VERIFIED, PROVEN_IMPOSSIBLE, BUDGET_EXHAUSTED, UNSUPPORTED,
            ENGINE_REJECTED, NOT_ATTEMPTED, UNKNOWN)


from experiments.circular_v2.r25101.formal_caps import (
    _act_roles, _card_roles, capabilities_formal, capability_predicates,
    resource_vector)



def _fkey(flt):
    return json.dumps(flt or {}, sort_keys=True, ensure_ascii=False)


def gameplay_key(st):
    parts = []
    for z in ST.ZONES:
        parts.append((z, tuple(sorted((int(k), int(v))
                                      for k, v in st[z].items())),
                      tuple(sorted((_fkey(e.get("filter")), e.get("slot"))
                                   for e in st["symbolic"][z]))))
    parts.append(tuple(sorted((str(k), int(v)) for k, v in st["hopt"].items())))
    parts.append(tuple(sorted((int(k), int(v)) for k, v in
                              (st.get("sp_used") or {}).items())))
    parts.append(bool(st["normal_used"]))
    parts.append(tuple(sorted((x.get("kind"), x.get("source"))
                              for x in st.get("locks") or ())))
    pend = []
    for p in st.get("pending") or ():
        e = p.get("event") or {}
        pend.append((p.get("cid"), str(p.get("eid")), bool(p.get("forced")),
                     e.get("kind"), e.get("cid"), e.get("from_zone"),
                     e.get("to_zone"), bool(e.get("discard")),
                     bool(e.get("by_effect")), bool(e.get("fusion")),
                     bool(e.get("normal")), e.get("source_cid")))
    parts.append(tuple(pend))
    fl = st.get("flags") or {}
    parts.append(tuple(sorted(fl.get("tokens") or [])))
    parts.append(tuple(sorted((int(k), int(v))
                              for k, v in (fl.get("overlay") or {}).items())))
    parts.append(tuple(sorted((str(k), tuple(int(x) for x in v))
                              for k, v in (fl.get("xyz_mats") or {}).items())))
    parts.append(int(fl.get("draws", 0)))
    parts.append(int(fl.get("lp_paid", 0)))
    return repr(parts)


def opening_key(st):
    return tuple((s.get("cid"), _fkey(s.get("filter")),
                  s.get("spent"), s.get("role")) for s in st["opening"])


def state_key(st):
    return repr((gameplay_key(st), opening_key(st),
                 tuple(sorted((int(k), int(v))
                              for k, v in st["deck_req"].items())),
                 tuple(sorted((int(k), int(v))
                              for k, v in st["extra_req"].items()))))


def route_state_key(st):
    return repr((state_key(st),
                 tuple((s.get("op"), s.get("card"), s.get("effect"),
                        tuple(s.get("search") or ()),
                        tuple(s.get("discard") or ()))
                       for s in st["steps"])))


def requirement_dominates(a, b):
    """Same gameplay state, a needs no more opening/deck/extra resources."""
    if gameplay_key(a) != gameplay_key(b):
        return False
    if len(a["opening"]) > len(b["opening"]):
        return False
    ta = sum(1 for s in a["opening"] if s.get("filter"))
    tb = sum(1 for s in b["opening"] if s.get("filter"))
    if ta > tb:
        return False
    da = {int(k): int(v) for k, v in a["deck_req"].items()}
    db = {int(k): int(v) for k, v in b["deck_req"].items()}
    if any(da.get(k, 0) > db.get(k, 0) for k in da):
        return False
    ea = {int(k): int(v) for k, v in a["extra_req"].items()}
    eb = {int(k): int(v) for k, v in b["extra_req"].items()}
    if any(ea.get(k, 0) > eb.get(k, 0) for k in ea):
        return False
    return state_key(a) != state_key(b)


def goal_check(st, goal):
    for g in goal or ():
        k = g.get("kind")
        if k == "field_has":
            if st["field"].get(int(g["cid"]), 0) < int(g.get("min", 1)):
                return False
        elif k == "hand_has":
            if st["hand"].get(int(g["cid"]), 0) < int(g.get("min", 1)):
                return False
        elif k == "grave_has":
            if st["grave"].get(int(g["cid"]), 0) < int(g.get("min", 1)):
                return False
        elif k == "banished_has":
            if st["banished"].get(int(g["cid"]), 0) < int(g.get("min", 1)):
                return False
        elif k == "extra_summoned":
            if not any(s.get("op", "").endswith("_summon") and
                       int(s.get("target") or -1) == int(g["cid"])
                       for s in st["steps"]):
                return False
        elif k == "effect_used":
            if not any(s.get("card") == int(g["card"]) and
                       s.get("effect") == g.get("eid") and
                       s.get("op") in ("activate", "trigger")
                       for s in st["steps"]):
                return False
        elif k == "search_has":
            if not any(int(c) == int(g["cid"])
                       for s in st["steps"] for c in (s.get("search") or ())
                       if c is not None):
                return False
        elif k == "normal_used":
            if bool(st["normal_used"]) != bool(g["value"]):
                return False
        elif k == "opening_le":
            if len(st["opening"]) > int(g["n"]):
                return False
        elif k == "typed_slots_le":
            if sum(1 for s in st["opening"] if s.get("filter")) > int(g["n"]):
                return False
        elif k == "hand_remaining_ge":
            if sum(st["hand"].values()) < int(g["n"]):
                return False
        elif k == "no_extra_card":
            if int(g["cid"]) in {int(k2) for k2 in st["extra_req"]}:
                return False
        elif k == "no_deck_card":
            if int(g["cid"]) in {int(k2) for k2 in st["deck_req"]}:
                return False
        elif k == "lock_absent":
            if any(x.get("kind") == g.get("lock") for x in st["locks"]):
                return False
        else:
            return False
    return True
