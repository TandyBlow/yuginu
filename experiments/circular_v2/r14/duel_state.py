"""State, public view and opening-hand distribution for MiniDuel."""
from dataclasses import dataclass, replace
from math import comb

from .hand_combos import enumerate_hand_multisets
from .vgame_state import count, freeze, thaw, total


@dataclass(frozen=True)
class DState:
    active: int = 0
    ply: int = 0
    horizon: int = 4
    phase: str = "act"
    pending: tuple = None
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
    winner: int = None  # None ongoing; 0 self; 1 opp; 2 draw


def make_state(deck0, deck1, hand0=None, hand1=None, *, horizon=4,
               lp=4000):
    hand0 = freeze(hand0 or {})
    hand1 = freeze(hand1 or {})
    d0 = dict(deck0) if isinstance(deck0, dict) else thaw(deck0)
    d1 = dict(deck1) if isinstance(deck1, dict) else thaw(deck1)
    for k, v in hand0:
        d0[k] = d0.get(k, 0) - v
        if d0[k] <= 0:
            d0.pop(k, None)
    for k, v in hand1:
        d1[k] = d1.get(k, 0) - v
        if d1[k] <= 0:
            d1.pop(k, None)
    return DState(horizon=int(horizon), lp=(int(lp), int(lp)),
                  hand=(hand0, hand1), deck=(freeze(d0), freeze(d1)))


def opening_states(deck0, deck1, *, hand_size=3, horizon=4, lp=4000):
    """All count-multiset opening hands with their exact probabilities."""
    from .hand_combos import clean_deck
    d0, d1 = clean_deck(deck0), clean_deck(deck1)
    n0, n1 = sum(d0.values()), sum(d1.values())
    den0, den1 = comb(n0, hand_size), comb(n1, hand_size)
    hands0 = list(enumerate_hand_multisets(d0, hand_size))
    hands1 = list(enumerate_hand_multisets(d1, hand_size))
    for h0, r0, w0 in hands0:
        for h1, r1, w1 in hands1:
            st = DState(horizon=int(horizon), lp=(int(lp), int(lp)),
                        hand=(freeze(h0), freeze(h1)),
                        deck=(freeze(r0), freeze(r1)))
            yield st, (w0 / den0) * (w1 / den1)


def public_view(state, player):
    """Information visible to `player`: no opponent hand or deck order."""
    me, op = player, 1 - player
    return {
        "player": player, "active": state.active, "ply": state.ply,
        "horizon": state.horizon, "phase": state.phase,
        "pending": state.pending, "winner": state.winner,
        "own_hand": thaw(state.hand[me]), "own_deck": thaw(state.deck[me]),
        "own_deck_size": total(state.deck[me]),
        "own_field": thaw(state.field[me]), "own_gy": thaw(state.gy[me]),
        "own_banished": thaw(state.banished[me]),
        "own_lp": state.lp[me],
        "own_normal_used": state.normal_used,
        "own_special_used": state.special_used,
        "own_attacked": state.attacked,
        "own_gy_used": state.gy_used,
        "opp_field": thaw(state.field[op]), "opp_gy": thaw(state.gy[op]),
        "opp_banished": thaw(state.banished[op]),
        "opp_lp": state.lp[op], "opp_hand_size": total(state.hand[op]),
        "opp_deck_size": total(state.deck[op]),
    }


def _replace_zone(state, player, zone, mapping):
    z = list(state.__getattribute__(zone))
    z[player] = freeze(mapping)
    return replace(state, **{zone: tuple(z)})


def set_player_hand(state, player, hand):
    return _replace_zone(state, player, "hand", hand)


def set_player_deck(state, player, deck):
    return _replace_zone(state, player, "deck", deck)


def set_player_field(state, player, field):
    return _replace_zone(state, player, "field", field)


def set_player_gy(state, player, gy):
    return _replace_zone(state, player, "gy", gy)


def set_player_banished(state, player, banished):
    return _replace_zone(state, player, "banished", banished)
