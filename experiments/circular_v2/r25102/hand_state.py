"""Concrete five-card hand state, availability checks and state keys."""
from collections import Counter

from experiments.circular_v2.r2510 import state as ST
from experiments.circular_v2.r25101 import formal_key as FK

from experiments.circular_v2.r25102 import decks as DK


def init_state(deck, hand):
    st = ST.new_state()
    st["turn"] = 1
    st["phase"] = "MAIN1"
    st["pending"] = []
    for cid in hand:
        st["hand"][int(cid)] += 1
    return st


def avail_counters(deck, hand):
    return (Counter(DK.deck_availability(deck, hand)),
            Counter(DK.extra_availability(deck)))


def state_valid(st, deck_avail, extra_avail, field_cap=6):
    """Deck/extra copy limits, field capacity and non-negative zones."""
    if st.get("symbolic") and any(st["symbolic"].values()):
        return False
    for z in ST.ZONES:
        for v in st[z].values():
            if int(v) < 0:
                return False
    if sum(int(v) for v in st["field"].values()) > int(field_cap):
        return False
    for cid, n in (st.get("deck_req") or {}).items():
        if int(n) > int(deck_avail.get(int(cid), deck_avail.get(str(cid), 0))):
            return False
    for cid, n in (st.get("extra_req") or {}).items():
        if int(n) > int(extra_avail.get(int(cid), extra_avail.get(str(cid), 0))):
            return False
    return True


def state_key(st):
    return FK.state_key(st)


def gameplay_key(st):
    return FK.gameplay_key(st)


def dominates(a, b):
    return FK.requirement_dominates(a, b)


def zone_summary(st):
    return {z: {str(int(k)): int(v) for k, v in sorted(st[z].items())
                if int(v) > 0} for z in ST.ZONES}


def zone_counts(zones):
    out = {}
    for z, m in (zones or {}).items():
        out[z] = Counter({int(k): int(v) for k, v in (m or {}).items()
                          if int(v) > 0})
    return out


def ledger(st):
    steps = st.get("steps") or []
    return {
        "hand": {str(int(k)): int(v) for k, v in sorted(st["hand"].items())
                 if int(v) > 0},
        "field": {str(int(k)): int(v) for k, v in sorted(st["field"].items())
                  if int(v) > 0},
        "grave": {str(int(k)): int(v) for k, v in sorted(st["grave"].items())
                  if int(v) > 0},
        "banished": {str(int(k)): int(v) for k, v in
                     sorted(st["banished"].items()) if int(v) > 0},
        "szone": {str(int(k)): int(v) for k, v in sorted(st["szone"].items())
                  if int(v) > 0},
        "normal_used": bool(st["normal_used"]),
        "normal_unused": not bool(st["normal_used"]),
        "deck_used": {str(int(k)): int(v) for k, v in
                      sorted(st["deck_req"].items()) if int(v) > 0},
        "extra_used": {str(int(k)): int(v) for k, v in
                       sorted(st["extra_req"].items()) if int(v) > 0},
        "hopt_used": {str(k): int(v) for k, v in sorted(st["hopt"].items())
                      if int(v) > 0},
        "sp_used": {str(k): int(v) for k, v in
                    sorted((st.get("sp_used") or {}).items()) if int(v) > 0},
        "locks": [x.get("kind") for x in st.get("locks") or ()],
        "depth": len(steps),
    }


def from_snapshot(zones, hopt=None, normal_used=False, locks=None,
                  deck_used=None, extra_used=None, hand_override=None,
                  sp_used=None, equips=None, xyz_mats=None):
    """Build abstract state from an engine zone snapshot."""
    st = ST.new_state()
    st["turn"] = 1
    st["phase"] = "MAIN1"
    st["pending"] = []
    zc = zone_counts(zones)
    for z in ("hand", "field", "grave", "banished", "szone"):
        for cid, n in (zc.get(z) or {}).items():
            st[z][int(cid)] += int(n)
    if hand_override is not None:
        st["hand"] = Counter(int(c) for c in hand_override)
    st["normal_used"] = bool(normal_used)
    for k, v in (hopt or {}).items():
        st["hopt"][str(k)] = int(v)
    for k, v in (sp_used or {}).items():
        st["sp_used"][int(k)] = int(v)
    if equips:
        st["flags"]["equips"] = [dict(e) for e in equips]
    if xyz_mats:
        st["flags"]["xyz_mats"] = {str(k): [int(x) for x in v]
                                   for k, v in xyz_mats.items()}
    for lk in locks or ():
        st["locks"].append(dict(lk) if isinstance(lk, dict)
                           else {"kind": str(lk), "source": None})
    for k, v in (deck_used or {}).items():
        st["deck_req"][int(k)] = int(v)
    for k, v in (extra_used or {}).items():
        st["extra_req"][int(k)] = int(v)
    st["flags"]["snapshot"] = True
    return st
