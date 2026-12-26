"""Synthetic counterexample cases for virtual resource model."""


def _mk_cases():
    return {
        "1_lose_1_gain_3": {
            "init": {"A": 1},
            "actions": [
                {"name": "A_lose1_unlock", "pre": {"A": 1},
                 "consume": {"A": 1}, "gain": {"seed": 1},
                 "flag": "opened"},
                {"name": "seed_gain3", "pre": {"seed": 1},
                 "consume": {"seed": 1}, "gain": {"gold": 3}},
            ],
            "payoff": {"tokens": {"gold": 1}, "value": {"gold": 3}},
        },
        "2_lose_field_gy_effect": {
            "init": {"field_monster": 1},
            "actions": [
                {"name": "send_field_to_gy", "pre": {"field_monster": 1},
                 "consume": {"field_monster": 1}, "gain": {"gy_effect": 1}},
                {"name": "resolve_gy", "pre": {"gy_effect": 1},
                 "consume": {"gy_effect": 1}, "gain": {"end_board": 1}},
            ],
            "payoff": {"tokens": {"end_board": 1}, "value": {"end_board": 3}},
        },
        "3_pair_joint_only": {
            "init": {"A": 1, "B": 1},
            "actions": [
                {"name": "A_only", "pre": {"A": 1}, "consume": {"A": 1},
                 "gain": {"junk": 1}},
                {"name": "B_only", "pre": {"B": 1}, "consume": {"B": 1},
                 "gain": {"junk": 1}},
                {"name": "A_and_B_combo", "pre": {"A": 1, "B": 1},
                 "consume": {"A": 1, "B": 1}, "gain": {"board": 1}},
            ],
            "payoff": {"tokens": {"board": 1}, "value": {"board": 3}},
        },
        "4_triple_no_pair": {
            "init": {"A": 1, "B": 1, "C": 1},
            "actions": [
                {"name": "AB", "pre": {"A": 1, "B": 1},
                 "consume": {"A": 1, "B": 1}, "gain": {"x": 1}},
                {"name": "AC", "pre": {"A": 1, "C": 1},
                 "consume": {"A": 1, "C": 1}, "gain": {"x": 1}},
                {"name": "BC", "pre": {"B": 1, "C": 1},
                 "consume": {"B": 1, "C": 1}, "gain": {"x": 1}},
                {"name": "ABC", "pre": {"A": 1, "B": 1, "C": 1},
                 "consume": {"A": 1, "B": 1, "C": 1}, "gain": {"board": 1}},
            ],
            "payoff": {"tokens": {"board": 1}, "value": {"board": 3}},
        },
        "5_profitable_cycle": {
            "init": {"A": 1},
            "actions": [
                {"name": "A_to_B", "pre": {"A": 1},
                 "consume": {"A": 1}, "gain": {"B": 1}},
                {"name": "B_to_C", "pre": {"B": 1},
                 "consume": {"B": 1}, "gain": {"C": 1}},
                {"name": "C_to_A_profit", "pre": {"C": 1},
                 "consume": {"C": 1}, "gain": {"A": 1}, "profit": 3},
            ],
            "payoff": {"tokens": {"A": 1}, "value": {"A": 1}},
        },
        "6_cycle_no_gain": {
            "init": {"A": 1},
            "actions": [
                {"name": "A_to_B", "pre": {"A": 1},
                 "consume": {"A": 1}, "gain": {"B": 1}},
                {"name": "B_to_C", "pre": {"B": 1},
                 "consume": {"B": 1}, "gain": {"C": 1}},
                {"name": "C_to_A", "pre": {"C": 1},
                 "consume": {"C": 1}, "gain": {"A": 1}},
            ],
            "payoff": {"tokens": {"A": 1}, "value": {"A": 1}},
        },
    }
