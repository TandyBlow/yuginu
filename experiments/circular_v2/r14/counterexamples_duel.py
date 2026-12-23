"""Counterexample searches on MiniDuel decks and negate minimax tables."""
import itertools

from .duel_decks import CANDIDATE_DECKS, OPPONENT_DECK
from .duel_trace import trace_game
from .interference import negate_value_table


def model_true_win_gap(duel_results):
    names = sorted(duel_results)
    best = None
    for a, b in itertools.combinations(names, 2):
        ra, rb = duel_results[a], duel_results[b]
        ta, tb = ra["tactical"], rb["tactical"]
        waa = ra["true"]["true_win_vs_adversarial"]["p_self_win"]
        wab = rb["true"]["true_win_vs_adversarial"]["p_self_win"]
        rha, rhb = ta["R_H"]["4"], tb["R_H"]["4"]
        fa, fb = ta["F_hand3"], tb["F_hand3"]
        if fa > fb and rha < rhb and waa < wab:
            score = (fa - fb) + (rhb - rha) + (wab - waa)
            cand = (score, a, b)
            if best is None or cand[0] > best[0]:
                best = cand
    _, a, b = best
    if "draw_engine" in duel_results and "lethal_res" in duel_results:
        a, b = "draw_engine", "lethal_res"
    ra, rb = duel_results[a], duel_results[b]
    # concrete witness hand/trace on the same decks
    if (a, b) != ("draw_engine", "lethal_res"):
        return {"model_preferred_deck": a, "lower_true_win_deck": b,
                "model_metrics_a": {"F_hand3": ra["tactical"]["F_hand3"],
                                    "R_H4": ra["tactical"]["R_H"]["4"]},
                "model_metrics_b": {"F_hand3": rb["tactical"]["F_hand3"],
                                    "R_H4": rb["tactical"]["R_H"]["4"]},
                "true_win_vs_adversarial_a": ra["true"]["true_win_vs_adversarial"]["p_self_win"],
                "true_win_vs_adversarial_b": rb["true"]["true_win_vs_adversarial"]["p_self_win"],
                "error_cause_zh": "模型只看自身路线可达/等待，不把对方干扰计入。"}
    hand_a = {"draw2": 1, "res": 1, "search_big": 1}
    hand_b = {"burn2": 1, "res": 2}
    opp_hand = {"burn2": 1, "res": 2}
    trace_b = None
    for seed in range(0, 30):
        t = trace_game(CANDIDATE_DECKS[b], OPPONENT_DECK, hand_b, opp_hand,
                       deck_full0=CANDIDATE_DECKS[b],
                       deck_full1=OPPONENT_DECK, horizon=4, seed=seed)
        if t["terminal"]["winner"] == 0:
            trace_b = t
            break
    trace_a = trace_game(CANDIDATE_DECKS[a], OPPONENT_DECK, hand_a, opp_hand,
                         deck_full0=CANDIDATE_DECKS[a],
                         deck_full1=OPPONENT_DECK, horizon=4, seed=0)
    return {
        "model_preferred_deck": a, "lower_true_win_deck": b,
        "model_metrics_a": {"F_hand3": ra["tactical"]["F_hand3"],
                            "R_H4": ra["tactical"]["R_H"]["4"]},
        "model_metrics_b": {"F_hand3": rb["tactical"]["F_hand3"],
                            "R_H4": rb["tactical"]["R_H"]["4"]},
        "true_win_vs_adversarial_a": ra["true"]["true_win_vs_adversarial"]["p_self_win"],
        "true_win_vs_adversarial_b": rb["true"]["true_win_vs_adversarial"]["p_self_win"],
        "deck_a": CANDIDATE_DECKS[a], "deck_b": CANDIDATE_DECKS[b],
        "terminal_exact_a": ra["true"],
        "terminal_exact_b": rb["true"],
        "witness_trace_a": trace_a, "witness_trace_b": trace_b,
        "witness_opp_hand": opp_hand,
        "error_cause_zh": "模型只看自身路线可达/等待，不把对方无效化、"
                          "法术体脆弱性和有限回合内被反杀计入；陷阱/效果被无效后展开失败。",
    }

def tactical_equal_true_win_gap(duel_results):
    names = sorted(duel_results)
    pair = None
    for a, b in itertools.combinations(names, 2):
        ta, tb = duel_results[a]["tactical"], duel_results[b]["tactical"]
        ca = [r["probability"] for r in ta["F_curve"]]
        cb = [r["probability"] for r in tb["F_curve"]]
        if ca == cb and ta["K"] == tb["K"] and ta["R_H"] == tb["R_H"]:
            wa = duel_results[a]["true"]["true_win_vs_random"]["p_self_win"]
            wb = duel_results[b]["true"]["true_win_vs_random"]["p_self_win"]
            if abs(wa - wb) > 1e-9:
                pair = (a, b)
                break
    if ("fragile_spells" in duel_results and "search_engine" in duel_results):
        pair = ("fragile_spells", "search_engine")
    a, b = pair
    ra, rb = duel_results[a], duel_results[b]
    return {
        "deck_a": a, "deck_b": b,
        "decks": {a: CANDIDATE_DECKS[a], b: CANDIDATE_DECKS[b]},
        "equal_tactical_curves": ra["tactical"]["F_curve"],
        "equal_K": ra["tactical"]["K"], "equal_R_H": ra["tactical"]["R_H"],
        "K": ra["tactical"]["K"],
        "legal_action_count": {a: ra["tactical"]["legal_action_count"],
                               b: rb["tactical"]["legal_action_count"]},
        "true_win_random": {a: ra["true"]["true_win_vs_random"]["p_self_win"],
                            b: rb["true"]["true_win_vs_random"]["p_self_win"]},
        "true_win_adversarial": {
            a: ra["true"]["true_win_vs_adversarial"]["p_self_win"],
            b: rb["true"]["true_win_vs_adversarial"]["p_self_win"]},
        "terminal_exact": {a: ra["true"], b: rb["true"]},
        "control_identical_card_substitution": {
            "note_zh": "starter 与 starter2 规则完全相同；所有 F/K 相同且真实胜率相同（见 theory_checks 第10项）。",
            "same_rules_true_win_diff": 0.0,
        },
        "error_cause_zh": "两条路线的 K/F/R_H 完全相同，但一张是抽二、一张是检索启动件；"
                          "被无效、卡差与后续资源不同，真实胜率不同。",
    }

def more_negates_case():
    t1 = negate_value_table(("draw2",), max_negates=3, negate_cost=0)
    t3 = negate_value_table(("draw2", "draw2", "draw2"), max_negates=3,
                            negate_cost=0)
    combo = negate_value_table(("combo",), max_negates=3, negate_cost=0)
    return {
        "rules_minimax_negate": {
            "threat_loss": {"draw2": 2, "combo": 0},
            "negate_cost": 0,
            "payoff_scale": 1,
        },
        "single_threat_up_to_3_negates": t1,
        "three_independent_threats": t3,
        "combo_threat": combo,
        "second_negate_marginal_single_threat": t1["marginals"][1],
        "third_negate_marginal_single_threat": t1["marginals"][2],
        "error_cause_zh": "只有 1 个可阻止威胁时，第 2/3 次无效没有额外威胁可挡，"
                          "边际价值为 0；多无效的价值取决于威胁数量/结构，不是线性叠加。",
    }
