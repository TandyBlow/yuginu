"""Immutable R15 extended-MiniDuel state, public view and opening distribution."""
from dataclasses import dataclass, replace
from math import comb

from ..r14.hand_combos import clean_deck, enumerate_hand_multisets
from ..r14.vgame_state import add, count, freeze, move, thaw, total


@dataclass(frozen=True)
class RefState:
    active: int = 0
    ply: int = 0
    horizon: int = 4
    phase: str = "act"  # act | respond
    pending: tuple = None  # (caster, spell, target)
    lp: tuple = (4000, 4000)
    hand: tuple = ((), ())
    deck: tuple = ((), ())
    field: tuple = ((), ())
    gy: tuple = ((), ())
    banished: tuple = ((), ())
    normal_used: bool = False
    special_used: bool = False
    attacked: bool = False
    gy_used: bool = False
    hopt_used: frozenset = frozenset()  # (player, card_name)
    restrictions: frozenset = frozenset()  # (player, tag)
    delayed: tuple = ()  # ((owner, kind, due_ply), ...)
    resolved: bool = False  # target card resolved at least once
    winner: int = None  # None; 0 self; 1 opp; 2 rule draw; 3 horizon unresolved


def make_state(deck0, deck1, hand0=None, hand1=None, *, horizon=4, lp=4000,
               ply=0, active=0):
    h0 = freeze(hand0 or {})
    h1 = freeze(hand1 or {})
    d0 = dict(clean_deck(deck0))
    d1 = dict(clean_deck(deck1))
    for k, v in h0:
        d0[k] = d0.get(k, 0) - v
        if d0[k] <= 0:
            d0.pop(k, None)
    for k, v in h1:
        d1[k] = d1.get(k, 0) - v
        if d1[k] <= 0:
            d1.pop(k, None)
    return RefState(horizon=int(horizon), lp=(int(lp), int(lp)),
                    ply=int(ply), active=int(active),
                    hand=(h0, h1), deck=(freeze(d0), freeze(d1)))


def opening_states(deck0, deck1, *, hand_size=3, hand1_size=None, horizon=4,
                   lp=4000, active=0):
    """Yield (state, exact float prob) over all opening-hand multisets."""
    d0, d1 = clean_deck(deck0), clean_deck(deck1)
    h1s = hand_size if hand1_size is None else hand1_size
    n0, n1 = sum(d0.values()), sum(d1.values())
    den0 = comb(n0, hand_size) if 0 <= hand_size <= n0 else 0
    den1 = comb(n1, h1s) if 0 <= h1s <= n1 else 0
    if den0 == 0 or den1 == 0:
        return
    hands0 = list(enumerate_hand_multisets(d0, hand_size))
    hands1 = list(enumerate_hand_multisets(d1, h1s))
    for h0, r0, w0 in hands0:
        p0 = w0 / den0
        for h1, r1, w1 in hands1:
            st = RefState(horizon=int(horizon), lp=(int(lp), int(lp)),
                          ply=0, active=int(active),
                          hand=(freeze(h0), freeze(h1)),
                          deck=(freeze(r0), freeze(r1)))
            yield st, p0 * (w1 / den1)


def public_view(state, player):
    me, op = player, 1 - player
    return {
        "player": player, "active": state.active, "ply": state.ply,
        "horizon": state.horizon, "phase": state.phase,
        "pending": state.pending, "winner": state.winner,
        "resolved": state.resolved,
        "own_hand": thaw(state.hand[me]), "own_deck": thaw(state.deck[me]),
        "own_deck_size": total(state.deck[me]),
        "own_field": thaw(state.field[me]), "own_gy": thaw(state.gy[me]),
        "own_banished": thaw(state.banished[me]),
        "own_lp": state.lp[me],
        "own_normal_used": state.normal_used,
        "own_special_used": state.special_used,
        "own_attacked": state.attacked,
        "own_gy_used": state.gy_used,
        "own_restrictions": sorted(t for p, t in state.restrictions
                                   if p == me),
        "opp_field": thaw(state.field[op]), "opp_gy": thaw(state.gy[op]),
        "opp_banished": thaw(state.banished[op]),
        "opp_lp": state.lp[op], "opp_hand_size": total(state.hand[op]),
        "opp_deck_size": total(state.deck[op]),
        "delayed": state.delayed,
    }


def _zone_set(state, player, zone, mapping):
    z = list(getattr(state, zone))
    z[player] = freeze(mapping)
    return replace(state, **{zone: tuple(z)})


def set_hand(state, p, mapping):
    return _zone_set(state, p, "hand", mapping)


def set_deck(state, p, mapping):
    return _zone_set(state, p, "deck", mapping)


def set_field(state, p, mapping):
    return _zone_set(state, p, "field", mapping)


def set_gy(state, p, mapping):
    return _zone_set(state, p, "gy", mapping)


def set_banished(state, p, mapping):
    return _zone_set(state, p, "banished", mapping)
