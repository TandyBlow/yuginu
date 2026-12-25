"""Toy effect operation application (branching)."""
from .toy_state import C, DEFS, _card, _move_uid


def _apply_ops(st, src_uid, src_cid, ops, events):
    if not ops:
        return [(st, events)]
    op, rest = ops[0], ops[1:]
    k = op[0]
    out = []
    if k == "discard":
        spec = op[1]
        for i, (u, c) in enumerate(st.hand):
            if u == src_uid or _card(c).get("kind") != "monster" or \
                    c in spec.get("not_codes", ()):
                continue
            s2 = st.copy(hand=st.hand[:i] + st.hand[i + 1:] +
                         ((u, c),))
            _move_uid(s2, u, "grave")
            out += _apply_ops(s2, src_uid, src_cid, rest,
                              events + [("DISCARD", u, c)])
    elif k == "self_ss":
        s2 = st.copy()
        _move_uid(s2, src_uid, "field")
        out += _apply_ops(s2, src_uid, src_cid, rest,
                          events + [("SPSUMMON", src_uid, src_cid)])
    elif k == "search":
        cid = op[1]
        idx = st.deck.index(cid)
        s2 = st.copy(deck=st.deck[:idx] + st.deck[idx + 1:],
                     next_uid=st.next_uid + 1)
        uid = st.next_uid
        s2.hand = st.hand + ((uid, cid),)
        out += _apply_ops(s2, src_uid, src_cid, rest,
                          events + [("SEARCH", uid, cid)])
    elif k == "summon_deck":
        cid = op[1]
        idx = st.deck.index(cid)
        s2 = st.copy(deck=st.deck[:idx] + st.deck[idx + 1:],
                     next_uid=st.next_uid + 1)
        uid = st.next_uid
        s2.field = st.field + ((uid, cid),)
        out += _apply_ops(s2, src_uid, src_cid, rest,
                          events + [("SPSUMMON", uid, cid)])
    elif k == "summon_hand":
        spec = op[1]
        for i, (u, c) in enumerate(st.hand):
            if u == src_uid or _card(c)["arch"] != spec["arch"] or \
                    c in spec.get("not_codes", ()):
                continue
            s2 = st.copy(hand=st.hand[:i] + st.hand[i + 1:],
                         field=st.field + ((u, c),))
            out += _apply_ops(s2, src_uid, src_cid, rest,
                              events + [("SPSUMMON", u, c)])
    elif k == "return_to_deck":
        for i, (u, c) in enumerate(st.hand):
            if c not in op[1]["codes"]:
                continue
            s2 = st.copy(hand=st.hand[:i] + st.hand[i + 1:],
                         deck=tuple(sorted(st.deck + (c,))))
            out += _apply_ops(s2, src_uid, src_cid, rest, events)
    elif k == "self_to_grave":
        s2 = st.copy()
        _move_uid(s2, src_uid, "grave")
        out += _apply_ops(s2, src_uid, src_cid, rest,
                          events + [("TO_GRAVE", src_uid, src_cid)])
    elif k == "extra_normal":
        s2 = st.copy(grants=st.grants + op[1])
        out += _apply_ops(s2, src_uid, src_cid, rest, events)
    elif k == "lock_extra":
        s2 = st.copy(locks=st.locks | {"no_extra"})
        out += _apply_ops(s2, src_uid, src_cid, rest, events)
    elif k == "terminal":
        s2 = st.copy(terminal=st.terminal + op[1])
        out += _apply_ops(s2, src_uid, src_cid, rest, events)
    elif k == "utility":
        out += _apply_ops(st.copy(), src_uid, src_cid, rest, events)
    elif k == "draw_random":
        out += _draw_branch(st, src_uid, src_cid, rest, events, op[1], False)
    elif k == "mill_random":
        out += _draw_branch(st, src_uid, src_cid, rest, events, op[1], True)
    elif k == "mill":
        cid = op[1]
        idx = st.deck.index(cid)
        s2 = st.copy(deck=st.deck[:idx] + st.deck[idx + 1:],
                     next_uid=st.next_uid + 1)
        uid = st.next_uid
        s2.grave = st.grave + ((uid, cid),)
        out += _apply_ops(s2, src_uid, src_cid, rest, events)
    else:
        out += _apply_ops(st.copy(), src_uid, src_cid, rest, events)
    return out


def _draw_branch(st, src_uid, src_cid, rest, events, n, to_grave):
    if n <= 0 or not st.deck:
        return _apply_ops(st.copy(), src_uid, src_cid, rest, events)
    out = []
    for cid in sorted(set(st.deck)):
        deck = list(st.deck)
        deck.remove(cid)
        s2 = st.copy(deck=tuple(deck), next_uid=st.next_uid + 1)
        uid = st.next_uid
        if to_grave:
            s2.grave = st.grave + ((uid, cid),)
        else:
            s2.hand = st.hand + ((uid, cid),)
        out += _draw_branch(s2, src_uid, src_cid, rest, events, n - 1,
                            to_grave)
    return out
