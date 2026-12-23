"""Goal metrics: reachable sets, marginals, G5-G7 exact evaluations."""
from dataclasses import replace
from math import comb

from .duel_cards import DUEL_CARDS, is_spell
from .duel_decks import CANDIDATE_DECKS, OPPONENT_DECK
from .duel_solver import evaluate_opening, evaluate_state
from .duel_state import make_state
from .duel_tactic import (DuoOracle, duel_tactic_base, min_hand,
                           reach_fraction)
from .hand_combos import enumerate_hand_multisets, replace_card
from .model_waiting import waiting_exact
from .vgame_engine import Oracle
from .vgame_state import initial_state
from .vgame_types import make_rules


def _canon_hand(hand):
    return tuple(sorted(hand.items()))


def reach_prob(rules, deck, goal, h):
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal,
                    max_nodes=20000)
    den = 0
    good = 0
    from math import comb
    den = comb(sum(deck.values()), h)
    for hand, rem, w in enumerate_hand_multisets(deck, h):
        if oracle.can_achieve(hand, rem)["status"] == "reachable":
            good += w
    return good / den if den else 0.0


def reachable_hand_set(rules, deck, goal, h):
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal,
                    max_nodes=20000)
    out = set()
    for hand, rem, _w in enumerate_hand_multisets(deck, h):
        if oracle.can_achieve(hand, rem)["status"] == "reachable":
            out.add(_canon_hand(hand))
    return out


def goal_suite_analysis():
    rules = make_rules()
    deck = {"starter": 2, "starter_fin2": 1, "red_array": 1, "fin": 1,
            "fin2": 1, "res": 1, "blank": 1}
    goals = {
        "G1_hana": {"field_has": {"fin": 1}},
        "G2_crystal": {"field_has": {"fin2": 1}},
        "G3_hana_crystal_red": {"field_has": {"fin": 1, "fin2": 1,
                                               "red_array": 1}},
    }
    out = {"deck": deck, "goals": goals, "metrics": {}}
    for gname, goal in goals.items():
        oracle = Oracle(rules, initial_state(hand={}, deck={}), goal,
                        max_nodes=20000)
        f = lambda hand, rem, o=oracle: o.can_achieve(hand, rem)["status"]
        wt = waiting_exact(f, {}, deck, H_values=(0, 1, 2, 3, 4, 5))
        k = min_hand_size_virtual(rules, deck, goal)
        base_f3 = reach_prob(rules, deck, goal, 3)
        marginals = {}
        for card in ("starter", "starter_fin2", "red_array", "fin", "fin2",
                     "res"):
            if deck.get(card, 0) <= 0:
                continue
            d2 = replace_card(deck, card, "blank")
            f3 = reach_prob(rules, d2, goal, 3)
            marginals[card] = {"F3_without_card": round(f3, 10),
                               "F3_weight_loss": round(base_f3 - f3, 10)}
        out["metrics"][gname] = {
            "F_hand3": round(base_f3, 10), "K": k,
            "R_H4": wt["H_sensitivity"]["4"]["R_H"],
            "P_T_inf": wt["P_T_infinity"],
            "inclusion_marginals_h3": marginals,
        }
        hs = reachable_hand_set(rules, deck, goal, 3)
        out["metrics"][gname]["reachable_hand_set_size_h3"] = len(hs)
        out.setdefault("_sets", {})[gname] = hs
    sets = out.pop("_sets")
    out["dominance"] = {
        "G3_subset_G1": sets["G3_hana_crystal_red"] <= sets["G1_hana"],
        "G3_subset_G2": sets["G3_hana_crystal_red"] <= sets["G2_crystal"],
        "G1_subset_G2": sets["G1_hana"] <= sets["G2_crystal"],
        "G2_subset_G1": sets["G2_crystal"] <= sets["G1_hana"],
        "G1_only_count": len(sets["G1_hana"] - sets["G2_crystal"]),
        "G2_only_count": len(sets["G2_crystal"] - sets["G1_hana"]),
        "G1_only_witness": sorted(sets["G1_hana"] - sets["G2_crystal"])[:3],
        "G2_only_witness": sorted(sets["G2_crystal"] - sets["G1_hana"])[:3],
        "goal_implication": {
            "G3_implies_G1": True, "G3_implies_G2": True,
            "G1_implies_G2": False, "G2_implies_G1": False,
        },
    }
    # card rankings per goal (higher marginal = more important)
    ranks = {}
    for gname, m in out["metrics"].items():
        cards = sorted(m["inclusion_marginals_h3"],
                       key=lambda c: -m["inclusion_marginals_h3"][c]["F3_weight_loss"])
        ranks[gname] = [{"card": c, "marginal": m["inclusion_marginals_h3"][c]["F3_weight_loss"]}
                        for c in cards]
    out["card_rankings_by_goal"] = ranks
    return out


def min_hand_size_virtual(rules, deck, goal):
    from .model_hand_size import min_hand_size
    return min_hand_size(rules, deck, goal).get("k")



def lethal_goal_metrics():
    out = {}
    goal = {"lp_opp_le": 0}
    for name in ("lethal_starter", "spell_high", "draw_engine",
                 "brick_heavy", "altwin_combo"):
        deck = CANDIDATE_DECKS[name]
        oracle = DuoOracle(duel_tactic_base(), goal, max_nodes=12000,
                           time_limit=8.0)
        f3 = reach_fraction(oracle, deck, 3)["probability"]
        k = min_hand(oracle, deck, 5)
        out[name] = {"G5_lethal_this_turn_F3": f3,
                     "K": k.get("k"), "K_status": k.get("status")}
    return out


def survive_next_turn_metrics():
    """Fixed-state survival against one adversarial opponent turn."""
    out = {}
    base_opp_hand = {"burn2": 1, "big": 1, "res": 1}
    cases = {
        "big_only": ({"big": 1}, {}),
        "big_plus_neg": ({"big": 1}, {"neg": 1}),
        "empty_board": ({}, {}),
    }
    for name, (field, hand) in cases.items():
        deck0 = dict(hand); deck0["blank"] = 3
        deck1 = dict(base_opp_hand); deck1["blank"] = 2
        st = make_state(deck0, deck1, hand0=hand, hand1=base_opp_hand,
                        horizon=1)
        st = replace(st, active=1, field=(tuple(), tuple(
            sorted(field.items()))))
        vec, memo = evaluate_state(st, rule_self="greedy",
                                   rule_opp="adversarial")
        out[name] = {
            "opp_hand": base_opp_hand, "our_field": field, "our_hand": hand,
            "p_opp_win_this_turn": round(vec[1], 8),
            "G6_survival_probability": round(1.0 - vec[1], 8),
            "p_our_win": round(vec[0], 8), "p_draw": round(vec[2], 8),
            "memo_states": len(memo),
        }
    return out


def win_within_turns_metrics():
    out = {}
    for name in ("lethal_starter", "spell_high", "resilient_bodies"):
        deck = CANDIDATE_DECKS[name]
        rows = {}
        for horizon in (2, 4):
            r = evaluate_opening(deck, OPPONENT_DECK, hand_size=3,
                                 horizon=horizon, rule_self="greedy",
                                 rule_opp="adversarial")
            rows[str(horizon)] = {
                "win": r["p_self_win"], "loss": r["p_opp_win"],
                "draw": r["p_draw"], "memo_states": r["memo_states"],
                "elapsed_sec": r["elapsed_sec"],
            }
        out[name] = rows
    return out


