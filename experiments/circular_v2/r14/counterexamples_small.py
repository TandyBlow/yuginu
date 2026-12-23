"""Small-deck counterexample searches on the virtual tactical model."""
import itertools

from .hand_combos import physical_deck
from .model_hand_size import min_hand_size
from .model_reach import reach_exists_fraction
from .vgame_engine import Oracle
from .vgame_state import initial_state


def _f(rules, deck, goal, h):
    return reach_exists_fraction(rules, deck, goal, h)["probability"]


def _hand_details(rules, deck, h, goal):
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal)
    out = []
    for idxs in itertools.combinations(range(len(physical_deck(deck))), h):
        hand = {}
        for i in idxs:
            c = physical_deck(deck)[i]
            hand[c] = hand.get(c, 0) + 1
        rem = dict(deck)
        for c, n in hand.items():
            rem[c] -= n
            if rem[c] == 0:
                del rem[c]
        res = oracle.can_achieve(hand, rem)
        out.append({"hand": hand, "remainder": rem,
                    "status": res["status"], "witness_actions": res["witness"]})
    return out


def draw_lower_case(rules):
    goal = {"field_has": {"T": 1}}
    deck = {"search": 1, "T": 1, "blank": 2}
    curve = [{"h": h, "probability": _f(rules, deck, goal, h)}
             for h in range(0, 5)]
    details = _hand_details(rules, deck, 2, goal)
    return {
        "rules": "vgame_types default", "goal": goal, "deck": deck,
        "F_curve": curve, "drop_h2_to_h3": curve[2]["probability"] > curve[3]["probability"],
        "physical_2card_hands": details,
        "order_example": ["search", "blank", "T", "blank"],
        "error_cause_zh": "抽到 T 进手牌会让 search 失去检索对象，且自然上手的 T 不能自跳；"
                          "所以手牌张数增加反而降低可达率（非单调）。",
    }

def brick_improves_case(rules):
    goal = {"field_has": {"T": 1}}
    d1 = {"search": 1, "T": 1, "blank": 2}
    d2 = {"search": 1, "T": 2, "blank": 1}
    f1 = _f(rules, d1, goal, 2)
    f2 = _f(rules, d2, goal, 2)
    details = _hand_details(rules, d2, 2, goal)
    return {
        "goal": goal, "deck_one_target_copy": d1, "deck_two_target_copies": d2,
        "F_h2_one_copy": f1, "F_h2_two_copies": f2,
        "delta": round(f2 - f1, 10),
        "hand_details_two_copies": details,
        "error_cause_zh": "T 自然上手是废件，但留在牌组时是检索目标；"
                          "多一张 T 提高“检索时目标仍在牌组”的概率，因此废件提高了该战术成功率。",
    }

def remove_strong_case(rules):
    goal = {"field_has": {"fin": 1}}
    d_with = {"starter": 1, "fin": 1, "destroy": 1, "blank": 2}
    d_without = {"starter": 1, "fin": 1, "blank": 2}
    res = {}
    for name, d in (("with_strong_removal", d_with), ("removed_removal", d_without)):
        res[name] = {
            "deck": d, "deck_size": sum(d.values()),
            "F_h2": _f(rules, d, goal, 2),
            "F_h3": _f(rules, d, goal, 3),
            "K": min_hand_size(rules, d, goal)["k"],
        }
    return {
        "goal": goal,
        "strong_card_removed": "destroy (removal spell not on this goal's route)",
        "with_card": res["with_strong_removal"],
        "without_card": res["removed_removal"],
        "metric_improved_by_removal": res["removed_removal"]["F_h2"] >
                                      res["with_strong_removal"]["F_h2"],
        "error_cause_zh": "F(h) 随牌组张数 N 变化；把与目标无关的强效果卡直接移出牌组"
                          "（不补同张数）会让分母变小，F(h) 反而上升。"
                          "比较卡的投入价值必须固定牌组张数并用同效替代基准。",
    }

def all_diff_case(rules):
    goal = {"field_has": {"fin": 1}}
    diff = {"p1": 1, "p2": 1, "fin": 1, "blank": 3}
    dup = {"p1": 2, "fin": 1, "blank": 3}
    oracle = Oracle(rules, initial_state(hand={}, deck={}), goal)
    work = oracle.can_achieve({"p1": 1, "p2": 1}, {"fin": 1, "blank": 3})
    fail = oracle.can_achieve({"p1": 2}, {"fin": 1, "blank": 3})
    return {
        "goal": goal,
        "all_different_deck": diff, "duplicate_deck": dup,
        "F_curve_diff": [_f(rules, diff, goal, h) for h in range(0, 5)],
        "F_curve_dup": [_f(rules, dup, goal, h) for h in range(0, 5)],
        "witness_diff_hand": {"hand": {"p1": 1, "p2": 1}, "result": work},
        "witness_dup_hand": {"hand": {"p1": 2}, "result": fail},
        "error_cause_zh": "p1 需要另一张不同卡 p2 才能发动；两张同名 p1 是重复且互补缺失，"
                          "全不同的互补组合才能完成路线。",
    }
