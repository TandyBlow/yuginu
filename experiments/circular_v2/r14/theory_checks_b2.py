"""Theory checks 12-15 for the R14 virtual environment."""
from dataclasses import replace
from fractions import Fraction

from .interference import negate_value_table
from .model_hand_size import min_hand_size
from .model_reach import reach_exists_fraction
from .vgame_engine import MDP, Oracle
from .vgame_state import freeze, initial_state


def _mdp_hand(rules, hand, deck, goal):
    base = initial_state(hand={}, deck={})
    m = MDP(rules, goal)
    st = replace(base, hand=freeze(hand), deck=freeze(deck))
    return str(m.value(st)), float(m.value(st))


def check_12_multi_tactic(rules):
    deck = {"dual": 1, "fin": 1, "T": 1, "blank": 3}
    g1 = {"field_has": {"fin": 1}}
    g2 = {"field_has": {"T": 1}}
    union = {"any": [g1, g2]}
    both = {"all": [g1, g2]}
    out = {}
    for name, goal in [("G1_fin", g1), ("G2_T", g2), ("G1_or_G2", union),
                       ("G1_and_G2", both)]:
        out[name] = {
            "F": [reach_exists_fraction(rules, deck, goal, h)["probability"]
                  for h in (1, 2, 3, 4)],
            "K": min_hand_size(rules, deck, goal)["k"],
        }
    h2 = {k: v["F"][1] for k, v in out.items()}
    h3 = {k: v["F"][2] for k, v in out.items()}
    overcount_h2 = round(h2["G1_fin"] + h2["G2_T"] - h2["G1_or_G2"], 10)
    overcount_h3 = round(h3["G1_fin"] + h3["G2_T"] - h3["G1_or_G2"], 10)
    no_dual = {"fin": 1, "T": 1, "blank": 4}
    delta_union_h2 = round(h2["G1_or_G2"] -
                           reach_exists_fraction(rules, no_dual, union, 2)["probability"], 10)
    return {
        "id": 12, "name": "一张卡同时服务于多个战术",
        "deck": deck, "results": out,
        "double_count_h2": overcount_h2, "double_count_h3": overcount_h3,
        "dual_marginal_union_h2": delta_union_h2,
        "pass": (overcount_h2 > 0 and overcount_h3 > 0 and
                 out["G1_and_G2"]["F"][2] == 0),
        "note_zh": "dual 可以选择 ss fin 或检索 T；同一张卡不能在同一回合同时完成两条路线；union 概率不是两个单目标概率相加。",
    }


def check_13_hopt_duplicates(rules):
    goal = {"field_has": {"fin": 1}}
    rem = {"starter": 1, "fin": 1, "blank": 3}
    hand_values = {}
    for card in ("hopt_draw", "draw2"):
        for n in (1, 2):
            frac, val = _mdp_hand(rules, {card: n}, rem, goal)
            hand_values[f"{card}_x{n}"] = {"fraction": frac,
                                           "probability": val}
    sweep = {}
    for k in range(0, 4):
        deck = {"hopt_draw": k, "starter": 1, "fin": 1, "blank": 4 - k}
        sweep[str(k)] = {
            "F_h2": reach_exists_fraction(rules, deck, goal, 2)["probability"],
            "F_h4": reach_exists_fraction(rules, deck, goal, 4)["probability"],
        }
    equal_hopt = hand_values["hopt_draw_x1"]["fraction"] == \
        hand_values["hopt_draw_x2"]["fraction"]
    draw2_gain = hand_values["draw2_x2"]["probability"] > \
        hand_values["draw2_x1"]["probability"]
    return {
        "id": 13, "name": "同名卡重复上手受到一回合一次限制",
        "remaining_deck": rem, "goal": goal,
        "hand_mdp": hand_values,
        "hopt_x2_equals_x1": equal_hopt,
        "non_hopt_x2_greater_x1": draw2_gain,
        "deck_copy_sweep": sweep,
        "pass": equal_hopt and draw2_gain,
        "note_zh": "hopt_draw 同名每回合只能发动一次，手里第二张不增加当回合可发动作；同名多投入只能提高上手率（冗余），不能翻倍效果。",
    }


def check_14_search_target_in_hand(rules):
    goal = {"field_has": {"T": 1}}
    deck = {"search": 1, "T": 1, "blank": 2}
    rows = []
    for h in (1, 2, 3):
        ex = reach_exists_fraction(rules, deck, goal, h)
        rows.append({"h": h, "probability": ex["probability"]})
    variant = reach_exists_fraction(
        rules, {"search": 1, "T": 2, "blank": 1}, goal, 2)
    # Direct check: hand={search,T} vs hand={search,blank}
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal)
    fail = oracle.can_achieve({"search": 1, "T": 1}, {"blank": 2})
    work = oracle.can_achieve({"search": 1, "blank": 1}, {"T": 1, "blank": 1})
    return {
        "id": 14, "name": "检索对象全部上手导致检索效果失效",
        "deck": deck, "goal": goal, "curve": rows,
        "search_plus_T_hand": fail,
        "search_plus_blank_hand": work,
        "two_T_copies_h2_probability": variant["probability"],
        "pass": (fail["status"] == "unreachable" and
                 work["status"] == "reachable" and
                 variant["probability"] > rows[1]["probability"]),
        "note_zh": "search 需要卡组里存在 T；T 已在手则 search 无合法对象；自然抽到的 T 不能自跳（只有被效果加入的 T* 能自跳）。多投入一张 T 反而提高 h=2 成功率。",
    }


def check_15_time_value(rules):
    goal = {"lp_opp_le": 0}
    r1000 = Oracle(rules, initial_state(hand={}, deck={}, lp_opp=1000),
                   goal).can_achieve({"burn": 1}, {})
    r8000 = Oracle(rules, initial_state(hand={}, deck={}, lp_opp=8000),
                   goal).can_achieve({"burn": 1}, {})
    tables = {
        "before_combo_resolves": negate_value_table(("combo",), max_negates=1),
        "after_combo_resolved_into_two_draw2": negate_value_table(
            ("draw2", "draw2"), max_negates=1),
    }
    return {
        "id": 15, "name": "不同时间点的相同效果具有不同价值",
        "burn_goal": goal,
        "burn_at_lp1000": r1000, "burn_at_lp8000": r8000,
        "negate_before_combo": tables["before_combo_resolves"],
        "negate_after_combo": tables["after_combo_resolved_into_two_draw2"],
        "same_negate_value_dropped": (
            tables["before_combo_resolves"]["values_saved"][1] >
            tables["after_combo_resolved_into_two_draw2"]["values_saved"][1]),
        "pass": (r1000["status"] == "reachable" and
                 r8000["status"] != "reachable" and
                 tables["before_combo_resolves"]["values_saved"][1] == 4 and
                 tables["after_combo_resolved_into_two_draw2"]["values_saved"][1] == 2),
        "note_zh": "同一张 burn 在对方 LP<=1000 时立即致命，在 8000 时不能；同一张无效在 combo 尚未结算时阻止 4 点损失，在 combo 已结算后只值 2 点。",
    }
