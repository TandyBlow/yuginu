"""Provable future-equivalence canonicalization for exact state reuse."""
from dataclasses import replace

from ..r14.vgame_state import freeze, thaw, total

# Effects/policies that read GY names only inspect these card names.
GY_KEEP = frozenset({"gy_res", "big"})
# blank and brick are never referenced, never playable, have no effects:
# identical rule behavior in every reachable zone under our policies.
INERT_CARDS = frozenset({"blank", "brick"})
INERT_GY = "__inert_gy__"
INERT_BANISHED = "__inert_banished__"
INERT_CARD = "__inert_card__"


def _canon_counts(tp, *, gy=False):
    d = thaw(tp)
    if not d:
        return ()
    out = {}
    for k, v in d.items():
        if gy:
            nk = k if k in GY_KEEP else INERT_GY
        else:
            nk = INERT_CARD if k in INERT_CARDS else k
        out[nk] = out.get(nk, 0) + v
    return freeze(out)


def canonical_card(name):
    return INERT_CARD if name in INERT_CARDS else name


def canonical_state(state):
    """Canonicalize zones whose card identities cannot affect future play.

    Proof obligations (checked against R15 rules and defined policies):
    - GY names are read only for gy_res and big;
    - banished names are never read;
    - blank/brick are never referenced, never legal actions, no effects;
    - policies never branch on GY/banished identity or blank/brick labels.
    Counts are preserved conservatively except banished/inert GY totals.
    """
    gy, ban = [], []
    for p in (0, 1):
        gy.append(_canon_counts(state.gy[p], gy=True))
        bt = total(state.banished[p])
        ban.append(freeze({INERT_BANISHED: bt} if bt else {}))
    return replace(
        state,
        hand=tuple(_canon_counts(state.hand[p]) for p in (0, 1)),
        deck=tuple(_canon_counts(state.deck[p]) for p in (0, 1)),
        field=tuple(_canon_counts(state.field[p]) for p in (0, 1)),
        gy=tuple(gy), banished=tuple(ban))


def canonical_ordered(cards):
    return tuple(canonical_card(c) for c in cards)


def states_equivalent(s0, s1, orders0=None, orders1=None):
    if canonical_state(s0) != canonical_state(s1):
        return False
    if orders0 is not None or orders1 is not None:
        if orders0 is None or orders1 is None:
            return False
        if tuple(orders0) != tuple(orders1):
            return False
    return True
