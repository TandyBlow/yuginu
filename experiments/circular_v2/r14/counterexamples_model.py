"""Small-model counterexample searches: HOPT, inversion, achieved goal, goals."""
from dataclasses import replace

from .counterexamples_small import _f
from .model_equiv import equivalent_hand_count
from .vgame_engine import MDP
from .vgame_state import freeze, initial_state


def _mdp_val(rules, hand, deck, goal, base_state=None):
    base = base_state or initial_state(hand={}, deck={})
    st = replace(base, hand=freeze(hand), deck=freeze(deck))
    return float(MDP(rules, goal).value(st))


def duplicate_waste_case(rules):
    goal = {"field_has": {"fin": 1}}
    rem = {"starter": 1, "fin": 1, "blank": 3}
    vals = {}
    for card in ("hopt_draw", "draw2"):
        for n in (1, 2):
            vals["%s_x%d" % (card, n)] = _mdp_val(rules, {card: n}, rem, goal)
    return {
        "goal": goal, "remaining_deck": rem,
        "hand_mdp_values": vals,
        "hopt_x2_equals_x1": vals["hopt_draw_x1"] == vals["hopt_draw_x2"],
        "non_hopt_x2_greater_x1": vals["draw2_x2"] > vals["draw2_x1"],
        "error_cause_zh": "同名卡每回合只能发动一次；手里第二张同名 HOPT 卡不增加"
                          "当回合可发动次数，复制张卡本身没有翻倍效果。",
    }

def equiv_hand_case(rules):
    goal = {"field_has": {"T": 1}}
    deck = {"search": 1, "T": 1, "blank": 2}
    curve = [(h, _f(rules, deck, goal, h)) for h in range(0, 5)]
    target = 0.3
    eq = equivalent_hand_count(curve, target, deck_size=4)
    d8 = {"starter": 3, "blank": 5}
    d40 = {"starter": 15, "blank": 25}
    g = {"hand_has_any": ["starter"]}
    c8 = [(h, _f(rules, d8, g, h)) for h in range(0, 6)]
    c40 = [(h, _f(rules, d40, g, h)) for h in range(0, 6)]
    p_target = c8[3][1]
    eq8 = equivalent_hand_count(c8, p_target, deck_size=8)
    eq40 = equivalent_hand_count(c40, p_target, deck_size=40)
    return {
        "nonmonotone_curve": curve, "target": target,
        "multiple_roots_result": eq,
        "deck_size_comparison": {
            "same_F_at_h3": p_target,
            "curve_N8": c8, "curve_N40": c40,
            "equivalent_h_on_N8": eq8.get("equivalent_h"),
            "equivalent_h_on_N40": eq40.get("equivalent_h"),
        },
        "error_cause_zh": "F(h) 非单调时同一概率对应多个 h（多根）；"
                          "等价手牌数必须绑定参照牌组的牌组规模，相同 F 在不同 N 下对应不同 h。",
    }

def already_achieved_case(rules):
    goal = {"field_has": {"fin": 1}}
    base = initial_state(hand={}, deck={"fin": 1, "blank": 2}, field={"fin": 1})
    with_starter = _mdp_val(rules, {"starter": 1}, {"fin": 1, "blank": 1},
                            goal, base_state=base)
    without = _mdp_val(rules, {}, {"fin": 1, "blank": 2}, goal, base_state=base)
    return {
        "goal": goal, "base_state_field": {"fin": 1},
        "mdp_value_already_met": without,
        "mdp_value_with_extra_starter": with_starter,
        "delta": round(with_starter - without, 10),
        "error_cause_zh": "目标状态已满足时，MDP 立即返回值 1；额外资源/检索效果"
                          "不再增加达成概率（已达成状态的边际价值为零）。",
    }

def goal_reversal_case(goal_data):
    ranks = goal_data["goal_suite"]["card_rankings_by_goal"]
    g1 = {r["card"]: r["marginal"] for r in ranks["G1_hana"]}
    g2 = {r["card"]: r["marginal"] for r in ranks["G2_crystal"]}
    race = goal_data.get("race_non_additivity", {})
    return {
        "goal_rankings": ranks,
        "reversed_cards": {
            "starter": {"G1_marginal": g1.get("starter"), "G2_marginal": g2.get("starter")},
            "starter_fin2": {"G1_marginal": g1.get("starter_fin2"),
                             "G2_marginal": g2.get("starter_fin2")},
        },
        "race_horizon_flip_example": (race.get("flip_examples") or [None])[0],
        "error_cause_zh": "G1=鲜花 时 starter 边际最高、starter_fin2 为 0；"
                          "G2=水晶翼 时完全反转。不同目标下同一张卡价值不同，"
                          "不能脱离目标给卡固定总分；race 中同一等待变化在不同 H 下胜负也反转。",
    }
