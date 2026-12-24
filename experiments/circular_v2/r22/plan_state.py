"""Planner state, resource matching helpers and goal predicates."""
import copy
from collections import Counter

from . import card_meta as CM
from . import resources as RS


def initial_state(spec, opp_lp=8000, viewer=1):
    main = list(spec.get("deck") or [])
    hand = list(spec.get("hand") or main[:6])
    rest = list(main)
    for c in hand:
        if c in rest:
            rest.remove(c)
    cards = {z: {} for z in RS.OWN_ZONES}
    for c in hand:
        cards["hand"][c] = cards["hand"].get(c, 0) + 1
    for c in spec.get("extra") or []:
        cards["extra"][c] = cards["extra"].get(c, 0) + 1
    lp = spec.get("lp")
    if isinstance(lp, list):
        lp = lp[viewer] if len(lp) > viewer else 8000
    return {
        "cards": cards,
        "deck": dict(Counter(rest)),
        "lp": int(lp if lp is not None else 8000),
        "opp_lp": int(opp_lp), "normal_summon": 1,
        "used_effects": [], "restrictions": [], "damage_dealt": 0,
        "random_used": False,
    }


def copy_state(st):
    return {
        "cards": {z: dict(v) for z, v in st["cards"].items()},
        "deck": dict(st["deck"]), "lp": st["lp"],
        "opp_lp": st["opp_lp"], "normal_summon": st["normal_summon"],
        "used_effects": list(st["used_effects"]),
        "restrictions": [dict(r) for r in st["restrictions"]],
        "damage_dealt": st["damage_dealt"],
        "random_used": st.get("random_used", False),
    }


def state_key(st):
    cards = tuple(sorted((z, tuple(sorted(c.items())))
                         for z, c in st["cards"].items() if c))
    restr = tuple(sorted(tuple(sorted((k, str(v)) for k, v in r.items()))
                         for r in st["restrictions"]))
    return (cards, tuple(sorted(st["deck"].items())), st["lp"],
            st["opp_lp"], st["normal_summon"],
            tuple(sorted(st["used_effects"])), restr,
            st["damage_dealt"])


def _add_count(d, code, n=1):
    if n > 0:
        d[code] = d.get(code, 0) + n


def _remove_count(d, code, n):
    if d.get(code, 0) < n:
        return False
    d[code] -= n
    if d[code] <= 0:
        d.pop(code, None)
    return True



from .plan_goals import (  # re-export for callers
    _patterns_match, field_attack, goal_met, grave_extra_type_count,
    profile_battle_atk, state_summary)
