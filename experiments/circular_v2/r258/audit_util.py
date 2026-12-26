"""Shared helpers for R25.8 real-engine state audit cases."""
from experiments.circular_v2.r258 import engine as E, state_ext as SE
from experiments.circular_v2.r5 import specs as SP

FILL = [73915051] * 10
OPP_DECK = {"main": [53129443] * 10, "extra": [], "side": []}


def spec(hand, deck=FILL, extra=(), mzone=(), szone=(), opp_hand=(),
         opp_mzone=(), opp_szone=()):
    sp = SP.make_spec(list(hand), list(deck), list(extra), opp_deck=OPP_DECK,
                      seed=7, opp_hand=list(opp_hand), first_player=0)
    sp["mzone"] = [dict(e) for e in mzone]
    sp["szone"] = [dict(e) for e in szone]
    sp["opp_mzone"] = [dict(e) for e in opp_mzone]
    sp["opp_szone"] = [dict(e) for e in opp_szone]
    return sp


def stop_main(nm, p, r, s, player=0):
    return nm == "SELECT_IDLECMD" and p.get("player") == player and \
        s["pending"] == 0


def drive(sp, script=(), max_steps=80, stop=None):
    r = E.open_arena(sp)
    init, _ = E.snapshot(r)
    tr = E.run_until(r, stop or stop_main, max_steps=max_steps,
                     script=list(script))
    return r, tr, init


def owner_total(st):
    return sum(SE.physical_card_count(st, p, "owner") for p in (0, 1))


def ctrl_total(st):
    return sum(SE.physical_card_count(st, p, "controller") for p in (0, 1))


XYZ_BASE = [
    {"name": "SELECT_IDLECMD", "exact": "summon:c36521307:2:0"},
    {"name": "SELECT_PLACE", "prefix": "place:"},
    {"name": "SELECT_IDLECMD", "prefix": "spsummon:c"},
    {"name": "SELECT_CARD", "contains": "select:"},
    {"name": "SELECT_PLACE", "prefix": "place:"},
    {"name": "SELECT_POSITION", "prefix": "position:1"}]
