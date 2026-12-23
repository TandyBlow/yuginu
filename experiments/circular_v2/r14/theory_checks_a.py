"""Theory checks 1-8 for the R14 virtual environment."""
from dataclasses import replace
from fractions import Fraction
from math import comb, factorial
from itertools import combinations

from .interference import (combo_payoff_game, followup_negate_value,
                            negate_value_table)
from .model_reach import (physical_bruteforce, reach_exists_fraction,
                           reach_exists_mc, reach_mdp_probability)
from .model_waiting import (expected_first_success, expected_rth_success,
                            waiting_exact)
from .vgame_engine import MDP, Oracle
from .vgame_state import freeze, initial_state
from .waiting_mc import waiting_mc


def _mdp_hand(rules, hand, deck, goal):
    base = initial_state(hand={}, deck={})
    m = MDP(rules, goal)
    st = replace(base, hand=freeze(hand), deck=freeze(deck))
    return str(m.value(st)), float(m.value(st))


def check_1_hypergeometric(rules):
    deck = {"starter": 3, "brick": 5}
    goal = {"hand_has_any": ["starter"]}
    rows = []
    for h in range(0, 6):
        ex = reach_exists_fraction(rules, deck, goal, h)
        bf = physical_bruteforce(rules, deck, goal, h)
        mc = reach_exists_mc(rules, deck, goal, h, samples=1200,
                             seed=100 + h)
        formula = 1 - comb(5, h) / comb(8, h) if h <= 5 else 1.0
        rows.append({
            "h": h, "exact": ex["probability"], "bruteforce": bf["probability"],
            "formula": round(formula, 10), "mc": mc["probability"],
            "mc_ci95": mc["wilson_95_ci"],
            "abs_error_mc": round(abs(mc["probability"] - formula), 8),
            "matches_formula": abs(ex["probability"] - formula) < 1e-9,
            "matches_bruteforce": abs(bf["probability"] - ex["probability"]) < 1e-8,
        })
    return {
        "id": 1, "name": "独立单卡启动件超几何分布", "deck": deck, "goal": goal,
        "rows": rows, "pass": all(r["matches_formula"] and
                                  r["matches_bruteforce"] for r in rows),
        "note_zh": "启动件为同一种有效牌，手牌为无放回抽样。",
    }


def _starter_waiting(rules):
    deck = {"starter": 3, "brick": 5}
    goal = {"hand_has_any": ["starter"]}
    base = initial_state(hand={}, deck={})
    oracle = Oracle(rules, base, goal)
    ff = lambda hand, rem: oracle.can_achieve(hand, rem)["status"]
    return deck, goal, ff


def check_2_first_success_waiting(rules):
    deck, goal, ff = _starter_waiting(rules)
    ex = waiting_exact(ff, {}, deck, H_values=(0, 1, 2, 3, 5, 8, 10))
    mc = waiting_mc(ff, {}, deck, samples=3000, seed=202,
                    H_values=(0, 1, 2, 3, 5, 8, 10), exact_report=ex)
    formula = expected_first_success(8, 3)
    # Compare first-hit distribution against negative-hypergeometric count.
    N, M = 8, 3
    dist_checks = []
    for k in range(1, N + 1):
        fails = k - 1
        if fails <= N - M:
            ways = 1
            for j in range(fails):
                ways *= (N - M - j)
            ways *= M
            falling = factorial(N) // factorial(N - k)
            formula_p = Fraction(ways, falling)
        else:
            formula_p = Fraction(0)
        got = float(ex["first_hit_probability"].get(str(k), 0.0))
        dist_checks.append({"k": k, "formula": round(float(formula_p), 10),
                            "exact": round(got, 10),
                            "ok": abs(float(formula_p) - got) < 1e-9})
    return {
        "id": 2, "name": "首次抽中有效牌期望 (N+1)/(M+1)",
        "N": 8, "M": 3, "formula_expectation": formula,
        "exact_expectation_H10": ex["H_sensitivity"]["10"]["R_H"],
        "exact_P_inf": ex["P_T_infinity"],
        "identity_ok": ex["H_sensitivity"]["10"]["identity_ok"],
        "distribution_formula_ok": all(d["ok"] for d in dist_checks),
        "distribution_checks": dist_checks,
        "H_sensitivity": ex["H_sensitivity"],
        "mc_H10": mc["R_H"]["10"], "stats": {"elapsed_sec": ex["elapsed_sec"]},
        "pass": (abs(ex["H_sensitivity"]["10"]["R_H"] - formula) < 1e-9
                 and ex["probability_sums_to_one"]
                 and all(d["ok"] for d in dist_checks)),
        "note_zh": "公式前提：空手、剩余牌堆 N 张中 M 张有效、无其他介入。",
    }


def check_3_rth_success(rules):
    base = initial_state(hand={}, deck={})
    deck = {"res": 4, "brick": 4}
    rows = []
    for r in (2, 3):
        goal = {"hand_has": {"res": r}}
        oracle = Oracle(rules, base, goal)
        ff = lambda hand, rem, o=oracle: o.can_achieve(hand, rem)["status"]
        ex = waiting_exact(ff, {}, deck, H_values=(0, 1, 2, 5, 10))
        formula = expected_rth_success(8, 4, r)
        mc = waiting_mc(ff, {}, deck, samples=2000, seed=300 + r,
                        H_values=(0, 1, 2, 5, 10), exact_report=ex)
        rows.append({
            "r": r, "formula": formula,
            "exact_R_H10": ex["H_sensitivity"]["10"]["R_H"],
            "P_inf": ex["P_T_infinity"],
            "identity_ok": ex["H_sensitivity"]["10"]["identity_ok"],
            "mc_R_H10": mc["R_H"]["10"],
            "H_sensitivity": ex["H_sensitivity"],
            "matches": abs(ex["H_sensitivity"]["10"]["R_H"] - formula) < 1e-9,
        })
    return {
        "id": 3, "name": "需要 r 张有效资源时期望 r(N+1)/(M+1)",
        "N": 8, "M": 4, "rows": rows,
        "pass": all(r["matches"] and r["P_inf"] == 0.0 for r in rows),
        "note_zh": "适用条件：需要第 r 张同类有效牌，且 M>=r。",
    }


def check_4_draw2_distance(rules):
    deck = {"starter": 2, "blank": 4}
    goal = {"hand_has_any": ["starter"]}
    N, M = 6, 2
    base = initial_state(hand={}, deck={})
    oracle = Oracle(rules, base, goal)
    ff = lambda hand, rem: oracle.can_achieve(hand, rem)["status"]
    physical = ["starter"] * 2 + ["blank"] * 4
    before = expected_first_success(N, M)
    post = []
    for idxs in combinations(range(N), 2):
        drawn = [physical[i] for i in idxs]
        hand = {}
        for c in drawn:
            hand[c] = hand.get(c, 0) + 1
        rem = dict(deck)
        for c in drawn:
            rem[c] -= 1
            if rem[c] == 0:
                del rem[c]
        if hand.get("starter", 0) > 0:
            after = 0.0
        else:
            wait = waiting_exact(ff, hand, rem, H_values=(0, 10))
            after = wait["H_sensitivity"]["10"]["R_H"]
        post.append({"drawn": sorted(drawn), "distance_after": after})
    avg_after = sum(x["distance_after"] for x in post) / len(post)
    change = before - avg_after
    closed_after = (1 - comb(4, 2) / comb(6, 2)) * 0 + \
        (comb(4, 2) / comb(6, 2)) * (5 / 3)
    return {
        "id": 4, "name": "随机抽二的期望距离变化",
        "N": N, "M": M, "before_distance": round(before, 8),
        "expected_after_distance_enum": round(avg_after, 8),
        "expected_after_distance_closed": round(closed_after, 8),
        "expected_distance_change": round(change, 8),
        "naive_card_wise_change_would_be": 2,
        "outcomes": post,
        "pass": abs(avg_after - closed_after) < 1e-9,
        "note_zh": "抽二两张均非有效时，剩余 N-2 张的等待距离为 (N-1)/(M+1)；命中时距离为 0。",
    }
from .theory_checks_a2 import (check_5_search_vs_draw2,
                              check_6_negate_nonlinearity, check_7_followup,
                              check_8_destroy_gy)
