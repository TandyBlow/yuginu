"""Theory checks 9-15 for the R14 virtual environment."""
from dataclasses import replace
from fractions import Fraction

from .interference import negate_value_table
from .model_hand_size import min_hand_size
from .model_reach import reach_exists_fraction, reach_mdp_probability
from .vgame_engine import MDP, Oracle
from .vgame_state import freeze, initial_state
from .vgame_engine import MDP
from .hand_combos import physical_deck
from itertools import combinations


def _mdp_hand(rules, hand, deck, goal):
    base = initial_state(hand={}, deck={})
    m = MDP(rules, goal)
    st = replace(base, hand=freeze(hand), deck=freeze(deck))
    return str(m.value(st)), float(m.value(st))


def check_9_brick_draw(rules):
    deck = {"search": 1, "T": 1, "blank": 2}
    goal = {"field_has": {"T": 1}}
    rows = []
    for h in (1, 2, 3):
        ex = reach_exists_fraction(rules, deck, goal, h)
        rows.append({"h": h, "probability": ex["probability"],
                     "hands_reachable": ex["hands_reachable_multisets"],
                     "hands_total": ex["hands_total_multisets"]})
    # Physical 2-card hands: explicitly show search+blank works, search+T fails.
    physical = physical_deck(deck)
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal)
    details = []
    for idxs in combinations(range(len(physical)), 2):
        hand = {}
        for i in idxs:
            hand[physical[i]] = hand.get(physical[i], 0) + 1
        rem = dict(deck)
        for k, v in hand.items():
            rem[k] -= v
            if rem[k] == 0:
                del rem[k]
        res = oracle.can_achieve(hand, rem)
        details.append({"hand": hand, "status": res["status"],
                        "witness": res["witness"]})
    variant = reach_exists_fraction(
        rules, {"search": 1, "T": 2, "blank": 1}, goal, 2)
    return {
        "id": 9, "name": "抽到展开废件可能降低成功概率",
        "deck": deck, "goal": goal, "curve": rows,
        "drop_h2_to_h3": rows[1]["probability"] > rows[2]["probability"],
        "hand_details": details,
        "two_T_copies_h2": variant["probability"],
        "pass": rows[1]["probability"] > rows[2]["probability"],
        "note_zh": "T 只有在被效果从卡组加入手牌后（T*）才能自跳；自然抽到是废件，且使检索无对象。",
    }


def check_10_substitutes(rules):
    goal = {"field_has": {"fin": 1}}
    decks = {
        "A_only": {"starter": 2, "fin": 1, "blank": 3},
        "B_only": {"starter2": 2, "fin": 1, "blank": 3},
        "A_and_B": {"starter": 1, "starter2": 1, "fin": 1, "blank": 3},
    }
    curves = {}
    ks = {}
    for name, deck in decks.items():
        curves[name] = [reach_exists_fraction(rules, deck, goal, h)["probability"]
                        for h in (1, 2, 3, 4)]
        ks[name] = min_hand_size(rules, deck, goal)["k"]
    equal_curves = (curves["A_only"] == curves["B_only"] == curves["A_and_B"])
    return {
        "id": 10, "name": "两张功能相同的卡存在替代关系",
        "decks": decks, "goal": goal, "F_curves_h1_to_4": curves,
        "K": ks, "equal_curves": equal_curves,
        "pass": equal_curves and len(set(ks.values())) == 1,
        "note_zh": "starter 与 starter2 规则完全相同；任意换成同名牌后所有 F(h) 与 K 不变。",
    }


def check_11_complementary(rules):
    goal = {"field_has": {"fin": 1}}
    base = {"fin": 1, "blank": 5}
    d_p1 = {"fin": 1, "p1": 1, "blank": 4}
    d_p2 = {"fin": 1, "p2": 1, "blank": 4}
    d_both = {"p1": 1, "p2": 1, "fin": 1, "blank": 3}
    h2 = {name: reach_exists_fraction(rules, d, goal, 2)["probability"]
          for name, d in [("base", base), ("p1", d_p1), ("p2", d_p2),
                          ("both", d_both)]}
    ks = {name: min_hand_size(rules, d, goal) for name, d in
          [("base", base), ("p1", d_p1), ("p2", d_p2), ("both", d_both)]}
    inter = (h2["both"] - h2["p1"] - h2["p2"] + h2["base"])
    return {
        "id": 11, "name": "两张单独无用的卡组合后具有价值",
        "goal": goal, "F_h2_2x2": h2, "K_status": {
            k: {"status": v["status"], "k": v["k"]} for k, v in ks.items()},
        "F_curve_both": [reach_exists_fraction(rules, d_both, goal, h)["probability"]
                         for h in (1, 2, 3, 4)],
        "interaction_h2": round(inter, 10),
        "pass": (h2["p1"] == 0 and h2["p2"] == 0 and h2["both"] > 0
                 and inter > 0),
        "note_zh": "p1 需要 p2 才能发动；单独任何一张都不能完成目标，合在一起才可达。",
    }
from .theory_checks_b2 import (check_12_multi_tactic,
                              check_13_hopt_duplicates,
                              check_14_search_target_in_hand,
                              check_15_time_value)
