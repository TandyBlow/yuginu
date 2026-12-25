"""Abstract plan state helpers for R25.5 generic synthesis."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from . import semantics as SM, support_index as SI

ZONES = ("hand", "deck", "grave", "field", "szone", "extra", "removed")


def init_state(universe, host_counts=None):
    deck, extra = Counter(), Counter()
    if host_counts:
        for cid, n in host_counts.items():
            cid, n = int(cid), int(n)
            if C.is_extra(cid):
                extra[cid] += n
            else:
                deck[cid] += n
    else:
        for cid in universe:
            cid = int(cid)
            if C.is_extra(cid):
                extra[cid] += 1
            else:
                deck[cid] += min(3, 3)
    return {
        "deck": deck, "hand": Counter(), "grave": Counter(),
        "field": Counter(), "szone": Counter(), "extra": extra, "removed": Counter(),
        "used": Counter(), "normal_used": False, "steps": [], "outcomes": [],
        "window": [], "prov": {}, "deps": [], "hand_init": [], "hand_used": 0,
        "support": {}, "support_log": [], "external": [], "payoffs": [],
        "draw_credit": 0, "depth": 0, "start": None, "prefer": list(universe),
        "hand_opened": set(),
    }


def universe_extra(universe):
    out = Counter()
    for c in universe:
        if C.is_extra(int(c)):
            out[int(c)] += 1
    return out


def clone(st):
    ns = dict(st)
    for k in ZONES + ("used", "support"):
        ns[k] = st[k].copy()
    for k in ("steps", "outcomes", "window", "deps", "hand_init",
              "support_log", "external", "payoffs", "prefer"):
        ns[k] = list(st[k])
    ns["prov"] = {k: set(v) for k, v in st["prov"].items()}
    ns["hand_opened"] = set(st["hand_opened"])
    return ns


def ensure_hand(st, cid, opts=None):
    cid = int(cid)
    if st["hand"].get(cid, 0) > 0:
        return True
    if st["hand_used"] >= 5:
        return False
    if st["deck"].get(cid, 0) <= 0:
        return False
    if cid not in st["hand_opened"]:
        st["hand_init"].append(cid)
        st["hand_opened"].add(cid)
    st["hand_used"] += 1
    st["deck"][cid] -= 1
    st["hand"][cid] += 1
    return True


def _event_matches(act, ev):
    tkind = act["tkind"]
    if tkind == "grave":
        if ev.get("kind") != "TO_GRAVE" or int(ev.get("cid")) != act["card"]:
            return False
        sc = act.get("send_cond") or {}
        if sc.get("from_zone") and ev.get("from_zone") != sc["from_zone"]:
            return False
        if sc.get("by_effect") and not ev.get("by_effect"):
            return False
        if sc.get("by_opponent") and ev.get("controller") != "opp":
            return False
        return True
    if tkind == "summon":
        if ev.get("kind") not in ("SUMMON_SUCCESS", "SPSUMMON_SUCCESS"):
            return False
        if act.get("self_trigger"):
            return int(ev.get("cid")) == act["card"]
        sc = act.get("send_cond") or {}
        if sc.get("other_same_setcode"):
            ec = int(ev.get("cid"))
            return ec != act["card"] and bool(
                set(C.setcodes(ec)) & set(C.setcodes(act["card"])))
        return True
    if tkind == "event":
        if act.get("external"):
            return True
        evs = set(act.get("events") or ())
        if ev.get("kind") in evs or ("TO_HAND" in evs and ev.get("kind") == "TO_HAND"):
            if act.get("self_trigger") and ev.get("cid") is not None and \
                    int(ev.get("cid")) != act["card"]:
                return False
            return True
        return False
    return False


def trigger_ready(st, cid, act):
    tkind = act["tkind"]
    if tkind == "unsupported_trigger":
        return None
    if act.get("external"):
        if act["external"] == "opponent_turn":
            return None
        if tkind in ("event", "summon", "grave"):
            return {"external": act["external"]}
        if tkind is None and st["field"].get(cid, 0) or st["hand"].get(cid, 0):
            return {"external": act["external"]}
        return {"external": act["external"]}
    if tkind is None:
        return {}
    if tkind == "summon" and act.get("field_event") and \
            act.get("source_zones_hint"):
        pass
    for ev in st["window"]:
        if _event_matches(act, ev):
            return {"event": ev}
    return None


def source_zone(st, cid, act):
    zones = [str(z).upper() for z in act.get("zones") or ()]
    mapping = (("HAND", "hand"), ("MZONE", "field"), ("SZONE", "szone"),
               ("GRAVE", "grave"), ("EXTRA", "extra"))
    for z, key in mapping:
        if z in zones and st[key].get(cid, 0) > 0:
            return key
    return None


def candidates(st, zones, flt, exclude=(), cap=4, prefer=(), allow_support=True,
               support_zone="DECK", add_zone="deck"):
    """Concrete matching cards from requested state zones (+ lazy support)."""
    exclude = set(int(x) for x in exclude or ())
    pref = [int(x) for x in prefer or ()]
    found = []
    for z in zones:
        key = {"DECK": "deck", "HAND": "hand", "GRAVE": "grave",
               "MZONE": "field", "ONFIELD": "field", "EXTRA": "extra",
               "SZONE": "szone"}.get(str(z).upper())
        if not key:
            continue
        for cid, n in st[key].items():
            if n > 0 and cid not in exclude and cid not in found and \
                    SM.matches(cid, flt):
                found.append(cid)
    # dedupe support candidates in deck; order preference
    if allow_support and ("DECK" in [str(x).upper() for x in zones] or
                          support_zone == "DECK" and not found):
        for cid in SI.first_support(flt, exclude=exclude + tuple(found),
                                    limit=cap + 2, zone=support_zone):
            if cid not in found and cid not in exclude:
                found.append(cid)
    def score(cid):
        if cid in pref:
            return (0, pref.index(cid))
        acts = SM.card_actions(cid)
        gy = any(a["tkind"] == "grave" or a["tkind"] == "summon" for a in acts)
        return (1 if gy else 2, cid)
    found.sort(key=score)
    return found[:cap] if cap else found


def add_support(st, cid, reason):
    cid = int(cid)
    if st["deck"].get(cid, 0) <= 0:
        st["deck"][cid] += 1
        st["support"][cid] = st["support"].get(cid, 0) + 1
        st["support_log"].append({"cid": cid, "filter": reason,
                                  "zone": "DECK", "via": "auto_completion"})
    return cid
