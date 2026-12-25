"""Normalize R25.1 compiled actions into real-card planning schemas."""
from functools import lru_cache

from experiments.circular_v2.r251 import actions as AC
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F

SUMMON_EVENTS = {"EVENT_SUMMON_SUCCESS", "EVENT_SPSUMMON_SUCCESS",
                 "EVENT_FLIP_SUMMON_SUCCESS"}


def _req_groups(action):
    """Group R clauses: same span and filter with different owners is OR."""
    clauses = []
    for r in action.get("R") or ():
        if r.get("k") != "exists":
            continue
        clauses.append(r)
    groups, used = [], set()
    for i, r in enumerate(clauses):
        if i in used:
            continue
        grp = [r]
        used.add(i)
        span = (r.get("src") or {}).get("span")
        for j, o in enumerate(clauses):
            if j in used or span is None:
                continue
            if (o.get("src") or {}).get("span") == span and \
                    o.get("owner") != r.get("owner") and \
                    (o.get("filter") or {}) == (r.get("filter") or {}):
                grp.append(o)
                used.add(j)
        groups.append(grp)
    return groups


def _trigger(action):
    evs = []
    for t in action.get("T") or ():
        if t.get("k") == "trigger_event" and t.get("event"):
            evs.append(t["event"])
    if not evs and not str(action.get("kind") or "").startswith("trigger"):
        return None
    field_event = bool(action.get("ranges"))
    same_setcode = None
    if field_event:
        raw = C.raw_lua(action["card"]) or ""
        if "IsSetCard" in raw and "IsFaceup" in raw:
            same_setcode = list(C.setcodes(action["card"]))
    return {"events": evs, "self_event": not field_event,
            "field_event": field_event, "same_setcode": same_setcode}


def source_zones(action):
    zs = [z for p in action.get("P") or ()
          if p.get("k") == "self_zone" for z in p.get("zones") or ()]
    if not zs:
        if C.is_spell(action["card"]) or C.is_trap(action["card"]):
            zs = ["SZONE"]
        else:
            zs = ["MZONE"]
    cid = int(action["card"])
    if action.get("kind") == "activate" and C.is_spell(cid) and "HAND" not in zs:
        zs = zs + ["HAND"]
    return zs


def move_filter(clause):
    f = clause.get("filter") or {}
    return f


def matches_filter(cid, filt):
    return F.match(C.meta(int(cid)), filt or {})


@lru_cache(maxsize=20000)
def schema_for(cid, eid):
    a = AC.action_by_id(int(cid), eid)
    if not a:
        return None
    moves = [e for e in a.get("E") or () if e.get("k") == "move"]
    self_special = next((m for m in moves
                         if m.get("op") == "special_summon" and m.get("self")), None)
    revive = next((m for m in moves
                   if m.get("op") == "special_summon" and not m.get("self")), None)
    search = next((m for m in moves if m.get("op") in ("search", "to_hand")
                   and "DECK" in (m.get("from") or ())), None)
    costs = list(a.get("C") or ())
    req_groups = _req_groups(a)
    return {
        "id": a.get("id"), "card": int(cid), "effect": a.get("effect"),
        "kind": a.get("kind"), "ranges": list(a.get("ranges") or ()),
        "source_zones": source_zones(a), "trigger": _trigger(a),
        "count_limit": next((p for p in a.get("P") or ()
                             if p.get("k") == "count_limit"), None),
        "trap_ready": any(p.get("k") == "trap_ready" for p in a.get("P") or ()),
        "unmodeled": list(a.get("unmodeled") or ()),
        "reqs": req_groups, "costs": costs, "moves": moves,
        "self_special": self_special, "revive": revive, "search": search,
        "caps": [e for e in a.get("E") or () if e.get("k") == "cap"],
        "action": a,
    }


@lru_cache(maxsize=20000)
def card_schemas(cid):
    return tuple(schema_for(int(cid), a.get("effect"))
                 for a in AC.card_actions(int(cid)))


def self_special_schemas(cid):
    return [s for s in card_schemas(cid)
            if s and s["self_special"] and
            set(s["source_zones"]) & {"HAND", "GRAVE"} and
            not (s["trigger"] and s["trigger"]["field_event"])]


def revive_schemas(cid):
    return [s for s in card_schemas(cid) if s and s["revive"]]


def search_schemas(cid):
    return [s for s in card_schemas(cid) if s and s["search"]]


def grant_source(cid):
    """Return True if card has an R25.1 granted capability from BE_MATERIAL."""
    try:
        from experiments.circular_v2.r25 import cap_cache as CC
        return any(str(c.effect_id or "").startswith("granted:")
                   and c.kind == "negate" for c in CC.caps_for(int(cid)))
    except Exception:
        return False


def desc(schema):
    return {"id": schema["id"], "kind": schema["kind"],
            "source_zones": schema["source_zones"],
            "trigger": schema["trigger"], "unmodeled": schema["unmodeled"]}
