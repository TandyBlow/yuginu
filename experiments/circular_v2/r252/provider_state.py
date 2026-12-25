"""Entity-aware state helpers for backward expansion."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import schema as S

SUM_OK = ("EVENT_SUMMON_SUCCESS", "EVENT_SPSUMMON_SUCCESS")

def clone_state(st):
    ns = dict(st)
    for k in ("hand_req", "deck_used", "initial_field", "initial_grave",
              "planned_field", "planned_claimed", "grave_produced",
              "used_groups"):
        ns[k] = st[k].copy()
    ns["goals"] = list(st["goals"])
    ns["steps"] = list(st["steps"])
    ns["planned_events"] = list(st["planned_events"])
    ns["trace"] = list(st["trace"])
    return ns

def goal_key(g):
    return tuple(sorted((k, v) for k, v in g.items() if k != "deferred"))

def _can_hand(cid, st, cfg):
    if sum(st["hand_req"].values()) >= cfg["hand_limit"]:
        return False
    if cfg["infer"]:
        avail = cfg["deck_avail"].get(cid, 0) - st["deck_used"].get(cid, 0) \
            - st["hand_req"].get(cid, 0)
    else:
        avail = cfg["fixed_hand"].get(cid, 0) - st["hand_req"].get(cid, 0)
    return avail > 0

def _can_deck(cid, st, cfg, n=1):
    avail = cfg["deck_avail"].get(cid, 0) - st["deck_used"].get(cid, 0)
    if cfg["infer"]:
        avail -= st["hand_req"].get(cid, 0)
    return avail >= n

def _prio(cid, cfg):
    m = C.meta(cid)
    score = 0
    if S.grant_source(cid):
        score -= 4
    if (C.setcodes(cid) or []) == (cfg.get("target_setcodes") or []):
        score -= 2
    if C.is_monster(cid):
        score -= 1
    return (score, cid)

def _schema_limit(schema, st, cid):
    cl = schema.get("count_limit")
    if not cl:
        return None, True
    grp = cl.get("group") or str(cid)
    if st["used_groups"].get(grp, 0) >= int(cl.get("n") or 1):
        return grp, False
    return grp, True

def _req_possible(schema, st, cfg):
    for grp in schema["reqs"]:
        if len(grp) > 1 and all(not (c.get("filter") or {}) for c in grp):
            if not (sum(st["initial_field"].values()) or
                    sum(st["planned_field"].values()) or
                    any(g.get("k") == "on_field" for g in st["goals"])):
                return False
            continue
        c = grp[0]
        filt = c.get("filter") or {}
        unm = list(filt.get("unmodeled") or ())
        if unm:
            if unm == ["GetSequence"]:
                if cfg.get("emz"):
                    return False
                continue
            # Unknown predicates are not assumed true.
            return False
        zones = set(c.get("zones") or ())
        if c.get("owner") == "self" and zones & {"MZONE"}:
            pool = [cid for cid, n in list(cfg["field_all"].items()) +
                    list(st["planned_field"].items()) for _ in range(n)]
            if not any(S.matches_filter(x, filt) for x in pool):
                pending = [g.get("card") for g in st["goals"]
                           if g.get("k") == "on_field"]
                if not any(S.matches_filter(x, filt) for x in pending):
                    return False
            continue
        if c.get("owner") == "self" and zones & {"DECK"}:
            have = st["deck_used"]
            ok = any(S.matches_filter(x, filt) for x in cfg["deck_avail"])
            if not ok:
                return False
            continue
        if c.get("owner") == "self" and zones & {"GRAVE"}:
            continue
        return False
    return True

def _source_pool(cfg):
    cids = set(cfg["deck_avail"]) | set(cfg["fixed_hand"] or {}) | \
        set(cfg["field_all"])
    return sorted(cids)

def _event_match(st, goal):
    for ev, cid in st["planned_events"]:
        if goal["k"] == "event_self":
            if ev == goal["event"] and cid == goal["card"]:
                return True
        else:
            if ev != goal["event"] or cid == goal["source"]:
                continue
            sc = goal.get("same_setcode") or ()
            if sc and not set(C.setcodes(cid)) & set(sc):
                continue
            return True
    return False

def _pending_on_field(st, exclude=None):
    return any(g.get("k") == "on_field" and g.get("card") != exclude
               for g in st["goals"])
