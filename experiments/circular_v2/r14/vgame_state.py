"""Immutable state, count helpers and goal predicates for R14 virtual game."""
from collections import Counter
from dataclasses import dataclass, replace


def freeze(mapping):
    if not mapping:
        return ()
    items = [(str(k), int(v)) for k, v in dict(mapping).items() if int(v) > 0]
    return tuple(sorted(items))


def thaw(tp):
    return {str(k): int(v) for k, v in (tp or ())}


def total(tp):
    return sum(v for _, v in (tp or ()))


def count(tp, key):
    for k, v in tp or ():
        if k == key:
            return v
    return 0


def star(name):
    return name + "*" if not name.endswith("*") else name


def strip_star(key):
    return key[:-1] if key.endswith("*") else key


def is_starred(key):
    return isinstance(key, str) and key.endswith("*")


def add(d, key, n=1):
    if n:
        d[key] = d.get(key, 0) + n
        if d[key] <= 0:
            d.pop(key, None)
    return d


def move(counter, key, n=1):
    """Remove n copies from Counter-like dict; return False if impossible."""
    if counter.get(key, 0) < n:
        return False
    add(counter, key, -n)
    return True


@dataclass(frozen=True)
class VState:
    hand: tuple = ()
    deck: tuple = ()
    field: tuple = ()
    gy: tuple = ()
    banished: tuple = ()
    opp_field: tuple = ()
    opp_gy: tuple = ()
    opp_deck: tuple = ()
    hopt_used: frozenset = frozenset()
    normal_used: bool = False
    restrictions: frozenset = frozenset()
    flags: frozenset = frozenset()
    lp_opp: int = 8000
    turn: int = 1
    field_limit: int = 5


def initial_state(hand=None, deck=None, *, field=None, gy=None,
                  banished=None, opp_field=None, opp_gy=None, opp_deck=None,
                  lp_opp=8000, flags=(), restrictions=(), turn=1,
                  field_limit=5, normal_used=False):
    return VState(
        hand=freeze(hand), deck=freeze(deck), field=freeze(field),
        gy=freeze(gy), banished=freeze(banished),
        opp_field=freeze(opp_field), opp_gy=freeze(opp_gy),
        opp_deck=freeze(opp_deck), hopt_used=frozenset(),
        normal_used=normal_used,
        restrictions=frozenset(restrictions), flags=frozenset(flags),
        lp_opp=int(lp_opp), turn=int(turn), field_limit=int(field_limit))


def with_counts(state, hand=None, deck=None):
    return replace(state, hand=freeze(hand) if hand is not None else state.hand,
                   deck=freeze(deck) if deck is not None else state.deck)


def _has_min(tp, need):
    mapping = tp if isinstance(tp, dict) else dict(tp or ())
    for k, n in (need or {}).items():
        if mapping.get(k, 0) < int(n):
            return False
    return True


def goal_met(state, goal):
    if not goal:
        return False
    if "all" in goal:
        return all(goal_met(state, g) for g in goal["all"])
    if "any" in goal:
        return any(goal_met(state, g) for g in goal["any"])
    h = thaw(state.hand)
    if "field_has" in goal and not _has_min(state.field, goal["field_has"]):
        return False
    if "field_count_ge" in goal and total(state.field) < goal["field_count_ge"]:
        return False
    if "field_has_any" in goal:
        if not any(count(state.field, k) > 0 for k in goal["field_has_any"]):
            return False
    if "hand_has" in goal and not _has_min(h, goal["hand_has"]):
        return False
    if "hand_has_any" in goal:
        if not any(h.get(k, 0) > 0 for k in goal["hand_has_any"]):
            return False
    if "hand_size_eq" in goal and sum(h.values()) != goal["hand_size_eq"]:
        return False
    if "hand_size_le" in goal and sum(h.values()) > goal["hand_size_le"]:
        return False
    if "gy_has" in goal and not _has_min(state.gy, goal["gy_has"]):
        return False
    if "banished_has" in goal and not _has_min(state.banished,
                                               goal["banished_has"]):
        return False
    if "opp_field_has" in goal and not _has_min(state.opp_field,
                                                goal["opp_field_has"]):
        return False
    if "opp_field_empty" in goal:
        if bool(total(state.opp_field) == 0) != bool(goal["opp_field_empty"]):
            return False
    if "opp_gy_has" in goal and not _has_min(state.opp_gy, goal["opp_gy_has"]):
        return False
    if "lp_opp_le" in goal and state.lp_opp > int(goal["lp_opp_le"]):
        return False
    if "flags" in goal and not all(f in state.flags for f in goal["flags"]):
        return False
    if "flags_any" in goal and not any(f in state.flags
                                       for f in goal["flags_any"]):
        return False
    return True


def state_key(state):
    """Hashable key used for oracle caching."""
    return (state.hand, state.deck, state.field, state.gy, state.banished,
            state.opp_field, state.opp_gy, state.opp_deck,
            state.hopt_used, state.normal_used, state.restrictions,
            state.flags, state.lp_opp, state.turn)
