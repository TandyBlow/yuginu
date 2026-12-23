"""Declarative virtual card definitions for the R14 toy environment.

Cards have operational rules only; no strength/score field exists anywhere.
An effect is a dict:
  eid, zone (hand|field|gy), hopt (per card name per turn), searched_only,
  require: list of predicates, cost: list of cost ops, ops: list of effect ops.
"""
from copy import deepcopy


def _starter(name):
    return {name: {
        "kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_has", "fin"]],
            "cost": [["self", "gy"]],
            "ops": [["ss_deck", "fin"]]}]}}


def default_cards():
    cards = {
        "res": {"kind": "monster", "atk": 1000, "normal": True, "effects": []},
        "fin": {"kind": "monster", "atk": 3000, "normal": False, "effects": []},
        "fin2": {"kind": "monster", "atk": 2800, "normal": False, "effects": []},
        "T": {"kind": "monster", "atk": 1500, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False, "searched_only": True,
            "require": [], "cost": [], "ops": [["ss_self"]]}]},
        "draw2": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_size_ge", 2]],
            "cost": [["self", "gy"]], "ops": [["draw_top", 2]]}]},
        "draw1": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_size_ge", 1]],
            "cost": [["self", "gy"]], "ops": [["draw_top", 1]]}]},
        "hopt_draw": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": True,
            "require": [["deck_size_ge", 2]],
            "cost": [["self", "gy"]], "ops": [["draw_top", 2]]}]},
        "search": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_has", "T"]],
            "cost": [["self", "gy"]], "ops": [["add_deck", "T"]]}]},
        "search_fin": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_has", "fin"]],
            "cost": [["self", "gy"]], "ops": [["ss_deck", "fin"]]}]},
        "search_start": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_has", "starter"]],
            "cost": [["self", "gy"]], "ops": [["add_deck", "starter"]]}]},
        "mill": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_has", "gy_starter"]],
            "cost": [["self", "gy"]],
            "ops": [["send_deck_gy", "gy_starter"]]}]},
        "mill_top": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_size_ge", 2]],
            "cost": [["self", "gy"]], "ops": [["mill_top", 2]]}]},
        "gy_starter": {"kind": "monster", "atk": 500, "normal": False,
                       "effects": [{
                           "eid": "e1", "zone": "gy", "hopt": True,
                           "require": [["deck_has", "res"]],
                           "cost": [["self", "banish"]],
                           "ops": [["ss_deck", "res"]]}]},
        "p1": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["hand_has", "p2"], ["deck_has", "fin"]],
            "cost": [["discard", "p1"], ["discard", "p2"]],
            "ops": [["ss_deck", "fin"]]}]},
        "p2": {"kind": "monster", "atk": 0, "normal": False, "effects": []},
        "solo": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["hand_exact", 1], ["deck_has", "fin"]],
            "cost": [["self", "gy"]], "ops": [["ss_deck", "fin"]]}]},
        "brick": {"kind": "monster", "atk": 0, "normal": False, "effects": []},
        "blank": {"kind": "monster", "atk": 0, "normal": False, "effects": []},
        "dual": {"kind": "spell", "atk": 0, "normal": False, "effects": [
            {"eid": "e1", "zone": "hand", "hopt": False,
             "require": [["deck_has", "fin"]],
             "cost": [["self", "gy"]], "ops": [["ss_deck", "fin"]]},
            {"eid": "e2", "zone": "hand", "hopt": False,
             "require": [["deck_has", "T"]],
             "cost": [["self", "gy"]], "ops": [["add_deck", "T"]]}]},
        "lock_draw": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_size_ge", 1]],
            "cost": [["self", "gy"]],
            "ops": [["draw_top", 1], ["restrict", "no_ss"]]}]},
        "free_draw": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_size_ge", 1]],
            "cost": [["self", "gy"]], "ops": [["draw_top", 1]]}]},
        "destroy": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["opp_field_any"]],
            "cost": [["self", "gy"]], "ops": [["destroy_opp"]]}]},
        "burn": {"kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [], "cost": [["self", "gy"]],
            "ops": [["burn", 1000]]}]},
        "gift": {"kind": "monster", "atk": 1500, "normal": False,
                 "effects": [], "on_destroy": [["opp_ss_deck", "res"]]},
        "multi_fin": {"kind": "monster", "atk": 2000, "normal": False,
                      "effects": []},
        "multi_T": {"kind": "monster", "atk": 2000, "normal": False,
                    "effects": []},
    }
    cards.update(_starter("starter"))
    cards.update(_starter("starter2"))
    cards["starter_fin2"] = {
        "kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [["deck_has", "fin2"]],
            "cost": [["self", "gy"]], "ops": [["ss_deck", "fin2"]]}]}
    cards["red_array"] = {
        "kind": "spell", "atk": 0, "normal": False, "effects": [{
            "eid": "e1", "zone": "hand", "hopt": False,
            "require": [], "cost": [], "ops": [["ss_self"]]}]}
    return cards


def make_rules(cards=None, flag_names=("T",), extra_cards=None):
    c = deepcopy(default_cards() if cards is None else cards)
    if extra_cards:
        c.update(deepcopy(extra_cards))
    on_destroy = {name: d.get("on_destroy") for name, d in c.items()
                  if d.get("on_destroy")}
    return {"cards": c, "flag_names": frozenset(flag_names),
            "on_destroy": on_destroy}


DEFAULT_RULES = make_rules()
