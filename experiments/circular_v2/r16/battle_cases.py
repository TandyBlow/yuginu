"""Scenario spec builders for directed real-engine battle tests."""
from ..card_data import FILLERS


def deck(n=20, start=0):
    return [FILLERS[(start + i) % len(FILLERS)] for i in range(n)]


def card(code, position=1, sequence=0):
    return {"code": code, "position": position, "sequence": sequence}


def make_spec(**kw):
    spec = {
        "seed": 7, "self_player": 1, "hand": [], "deck": deck(),
        "extra": [], "mzone": [], "szone": [],
        "opp_hand": [], "opp_deck": deck(), "opp_extra": [],
        "opp_mzone": [], "opp_szone": [],
        "lp": 8000, "opp_lp": 8000, "draw_count": 0, "opp_draw_count": 0,
    }
    spec.update(kw)
    return spec


def _first(choices, prefixes):
    for pref in prefixes:
        for c in choices:
            if c["label"] == pref or c["label"].startswith(pref):
                return c
    return None
