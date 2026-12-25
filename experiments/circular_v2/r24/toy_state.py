"""Toy engine state, availability checks, event collection."""
from . import toy_cards as TC

DEFS = TC.build()
C = TC.C


class TState:
    __slots__ = ("hand", "field", "grave", "szone", "deck", "extra",
                 "normal_used", "extra_normal", "grants", "static_used",
                 "hopt", "locks", "terminal", "extra_used", "pending",
                 "next_uid", "opp_window")

    def copy(self, **kw):
        s = TState()
        for k in self.__slots__:
            setattr(s, k, kw.get(k, getattr(self, k)))
        return s


def start(main, hand, extra=(), opp_window=False):
    hand = [int(x) for x in hand]
    deck = [int(x) for x in main]
    for c in hand:
        deck.remove(c)
    st = TState()
    st.hand, st.field, st.grave, st.szone = (), (), (), ()
    st.deck = tuple(sorted(int(x) for x in deck))
    st.extra = tuple(sorted(int(x) for x in extra or ()))
    st.normal_used = st.extra_normal = 0
    st.grants = st.static_used = 0
    st.hopt, st.locks = frozenset(), frozenset()
    st.terminal = st.extra_used = 0
    st.pending = ()
    st.next_uid = 1
    st.opp_window = bool(opp_window)
    h = []
    for c in hand:
        h.append((st.next_uid, c))
        st.next_uid += 1
    st.hand = tuple(h)
    return st


def normal_slots(st):
    return max(0, 1 - st.normal_used) + st.extra_normal + st.grants - \
        st.static_used


def _card(cid):
    return DEFS[cid]


def _cond_ok(st, cond, src_uid=None):
    if cond.get("field_empty") and st.field:
        return False
    if "field_has_arch" in cond:
        a = cond["field_has_arch"]
        if not any(DEFS[c]["arch"] == a for _, c in st.field):
            return False
    if cond.get("opp_window") and not st.opp_window:
        return False
    hc = cond.get("hand_codes_min")
    if hc:
        pool = [c for u, c in st.hand
                if not (hc.get("exclude_self") and u == src_uid)]
        if sum(1 for c in pool if c in hc["codes"]) < hc["min_count"]:
            return False
    ha = cond.get("hand_attrs_min")
    if ha:
        pool = [c for u, c in st.hand
                if not (ha.get("exclude_self") and u == src_uid)]
        if sum(1 for c in pool
               if DEFS[c].get("attr") in ha["attrs"]) < ha["min_count"]:
            return False
    return True


def _op_ok(st, src_uid, src_cid, op):
    k = op[0]
    if k == "discard":
        spec = op[1]
        return any(u != src_uid and _card(c).get("kind") == "monster"
                   and c not in spec.get("not_codes", ())
                   for u, c in st.hand)
    if k == "self_ss":
        return len(st.field) < 5
    if k == "search":
        return op[1] in st.deck
    if k == "summon_deck":
        return op[1] in st.deck and len(st.field) < 5
    if k == "summon_hand":
        spec = op[1]
        return len(st.field) < 5 and any(
            u != src_uid and _card(c)["arch"] == spec["arch"]
            and c not in spec.get("not_codes", ()) for u, c in st.hand)
    if k == "return_to_deck":
        return any(c in op[1]["codes"] for _, c in st.hand)
    if k == "mill":
        return op[1] in st.deck
    if k == "mill_random":
        return len(st.deck) >= op[1]
    return True


def _move_uid(st, uid, to_zone):
    src = None
    for z in ("hand", "field", "grave", "szone"):
        lst = [x for x in getattr(st, z) if x[0] != uid]
        if len(lst) != len(getattr(st, z)):
            src = next(x for x in getattr(st, z) if x[0] == uid)
            setattr(st, z, tuple(lst))
    if src is None:
        return
    target = getattr(st, to_zone)
    setattr(st, to_zone, tuple(target) + (src,))


def _collect(st, events, base=()):
    pend = list(base)
    seen = set(pend)
    for ev in events:
        et, uid, cid = ev
        for zone in ("field", "hand", "grave"):
            for u, c in getattr(st, zone):
                for tr in DEFS[c].get("triggers", ()):
                    if zone not in tr["where"]:
                        continue
                    on = tr["on"]
                    ok = (on == "summon" and et == "SUMMON" and u == uid) or \
                        (on == "sp_summon" and et == "SPSUMMON" and u == uid) or \
                        (on == "discard" and et == "DISCARD" and u == uid)
                    if not ok:
                        continue
                    hk = tr.get("hopt")
                    if hk and hk in st.hopt:
                        continue
                    key = (u, c, tr["eid"])
                    if key not in seen:
                        seen.add(key)
                        pend.append(key)
    return tuple(sorted(pend))


def _spend_normal_after(st, was_used):
    if was_used == 0:
        return st.copy(normal_used=1)
    if st.extra_normal > 0:
        return st.copy(extra_normal=st.extra_normal - 1)
    return st.copy(static_used=st.static_used + 1)
