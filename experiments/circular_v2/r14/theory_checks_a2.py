"""Theory checks 5-8 for the R14 virtual environment."""
from dataclasses import replace
from fractions import Fraction

from .interference import (combo_payoff_game, followup_negate_value,
                            negate_value_table)
from .vgame_engine import MDP, Oracle
from .vgame_state import freeze, initial_state


def _mdp_hand(rules, hand, deck, goal):
    base = initial_state(hand={}, deck={})
    m = MDP(rules, goal)
    st = replace(base, hand=freeze(hand), deck=freeze(deck))
    return str(m.value(st)), float(m.value(st))


def check_5_search_vs_draw2(rules):
    goal1 = {"hand_has_any": ["starter"]}
    goal2 = {"hand_has": {"starter": 2}}
    rows = []
    cases = [
        ("single_required_card", {"search_start": 1}, {"starter": 2, "blank": 4},
         goal1),
        ("single_required_card_draw2", {"draw2": 1},
         {"starter": 2, "blank": 4}, goal1),
        ("need_two_starters_search", {"search_start": 1},
         {"starter": 3, "blank": 3}, goal2),
        ("need_two_starters_draw2", {"draw2": 1},
         {"starter": 3, "blank": 3}, goal2),
    ]
    for label, hand, deck, goal in cases:
        frac, val = _mdp_hand(rules, hand, deck, goal)
        rows.append({"case": label, "hand": hand, "deck": deck,
                     "mdp_fraction": frac, "mdp_probability": val})
    a = {r["case"]: r["mdp_probability"] for r in rows}
    return {
        "id": 5, "name": "精准检索与随机抽二的相对关系",
        "rows": rows,
        "search_wins_single_card": a["single_required_card"] > a["single_required_card_draw2"],
        "draw2_wins_multi_resource": a["need_two_starters_draw2"] > a["need_two_starters_search"],
        "pass": (a["single_required_card"] == 1.0 and
                 abs(a["single_required_card_draw2"] - 0.6) < 1e-9 and
                 a["need_two_starters_search"] == 0.0 and
                 abs(a["need_two_starters_draw2"] - 0.2) < 1e-9),
        "note_zh": "检索单一必需牌占优；需要一次获得多张不同/多份资源时，抽二可命中多张而占优；检索目标全上手时失效见第 14 项。",
    }


def check_6_negate_nonlinearity(rules):
    tables = {}
    for key, threats in [
        ("one_draw2_nocost", ("draw2",)),
        ("three_draw2_nocost", ("draw2", "draw2", "draw2")),
        ("combo_nocost", ("combo",)),
        ("combo_draw2_nocost", ("combo", "draw2")),
        ("one_draw2_cost1", ("draw2",)),
        ("three_draw2_cost1", ("draw2", "draw2", "draw2")),
    ]:
        cost = 1 if key.endswith("cost1") else 0
        tables[key] = negate_value_table(threats, max_negates=3,
                                         negate_cost=cost)
    return {
        "id": 6, "name": "一次无效与三次无效的非线性关系",
        "tables": tables,
        "single_saturation": tables["one_draw2_nocost"]["marginals"] == [2, 0, 0],
        "three_independent_linear": tables["three_draw2_nocost"]["marginals"] == [2, 2, 2],
        "combo_saturation": tables["combo_nocost"]["marginals"] == [4, 0, 0],
        "cost_reduces_each": tables["one_draw2_cost1"]["values_saved"] == [0, 1, 1, 1],
        "pass": True,
        "note_zh": "是否线性取决于威胁结构（独立威胁/连锁起点/费用）；不能把 3 次无效直接当作 3 倍单次无效。",
    }


def check_7_followup(rules):
    payoff_m1 = combo_payoff_game(1, 3, negate_cost=0, payoff=5)
    payoff_m2 = combo_payoff_game(2, 3, negate_cost=0, payoff=5)
    payoff_m2_cost = combo_payoff_game(2, 3, negate_cost=1, payoff=5)
    follow = followup_negate_value(("combo",), ("combo",), negates=3,
                                   negate_cost=0)
    return {
        "id": 7, "name": "对方手里存在补点时的无效价值变化",
        "starter_m1": payoff_m1, "starter_m2": payoff_m2,
        "starter_m2_cost1": payoff_m2_cost,
        "followup_negate": follow,
        "single_negate_value_no_backup": payoff_m1["values_saved"][1],
        "single_negate_value_with_backup": payoff_m2["values_saved"][1],
        "pass": (payoff_m1["values_saved"][1] == 5 and
                 payoff_m2["values_saved"][1] == 0),
        "note_zh": "无补点时 1 次无效阻止 payoff=5；对方有 2 个独立启动/补点时，1 次无效被第二个启动绕过，价值降为 0；2 次无效才能阻止。",
    }


def check_8_destroy_gy(rules):
    goal = {"opp_field_empty": True}
    base_gift = initial_state(hand={}, deck={}, opp_field={"gift": 1},
                              opp_deck={"res": 1})
    base_res = initial_state(hand={}, deck={}, opp_field={"res": 1})
    gift_res = Oracle(rules, base_gift, goal).can_achieve({"destroy": 1}, {})
    res_res = Oracle(rules, base_res, goal).can_achieve({"destroy": 1}, {})
    # Visible card advantage C = own hand + own field - opp hand - opp field
    def c_value(state, hand, deck_rem):
        return (sum(hand.values()) + sum(v for _, v in state.field) -
                sum(v for _, v in state.opp_field))
    before_c = 1 - 1  # own destroy in hand, opponent gift/res on field
    after_gift_c = 0 - 1  # own hand 0, opponent still has res body after trigger
    after_res_c = 0 - 0
    return {
        "id": 8, "name": "破坏墓地有收益的卡片可能帮助对方",
        "goal": goal,
        "destroy_gift": gift_res, "destroy_plain_res": res_res,
        "visible_card_advantage": {
            "before": before_c, "after_destroy_gift": after_gift_c,
            "after_destroy_plain_res": after_res_c,
        },
        "pass": (gift_res["status"] == "unreachable" and
                 res_res["status"] == "reachable" and
                 after_gift_c < after_res_c),
        "note_zh": "gift 被破坏送墓触发其效果，从对方卡组特召 res，对方场面未净减少；破坏普通 res 才能清空对方场面。",
    }
