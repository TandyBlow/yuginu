"""Section H: automatic counterexample search across the 11 requested types."""
import json
import time

from . import common, counterexamples_search as cs
from .vgame_types import make_rules


def _load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def collect():
    out_dir = common.OUT_DIR
    duel = _load_json(out_dir / "duel_suite.json")["results"]
    goal_data = _load_json(out_dir / "goal_compare.json")
    rules = make_rules()
    items = []

    c1 = cs.model_true_win_gap(duel)
    c1_found = (c1["model_metrics_a"]["F_hand3"] > c1["model_metrics_b"]["F_hand3"]
                and c1["model_metrics_a"]["R_H4"] < c1["model_metrics_b"]["R_H4"]
                and c1["true_win_vs_adversarial_a"] < c1["true_win_vs_adversarial_b"])
    items.append({
        "id": 1, "type": "model_metric_better_but_true_win_lower",
        "found": bool(c1_found), "search_space": "all 14x14/2 deck pairs in duel_suite",
        "case": c1,
    })

    c2 = cs.tactical_equal_true_win_gap(duel)
    c2_found = (c2["true_win_random"][c2["deck_a"]] != c2["true_win_random"][c2["deck_b"]]
                or c2["true_win_adversarial"][c2["deck_a"]] !=
                c2["true_win_adversarial"][c2["deck_b"]])
    items.append({
        "id": 2, "type": "tactically_equivalent_but_true_win_differs",
        "found": bool(c2_found),
        "search_space": "all deck pairs with identical F curve, K, R_H in duel_suite",
        "case": c2,
    })

    c3 = cs.more_negates_case()
    c3_found = (c3["second_negate_marginal_single_threat"] == 0 and
                c3["third_negate_marginal_single_threat"] == 0)
    items.append({
        "id": 3, "type": "more_negates_no_extra_gain",
        "found": bool(c3_found),
        "search_space": "threat sets size 1 and 3, negates 0..3, cost 0/1",
        "case": c3,
    })

    c4 = cs.draw_lower_case(rules)
    c4_found = bool(c4["drop_h2_to_h3"])
    items.append({
        "id": 4, "type": "more_draws_lower_success",
        "found": c4_found,
        "search_space": "small decks {search,T,blank}, h=0..4, physical 2-card hands",
        "case": c4,
    })

    c5 = cs.brick_improves_case(rules)
    c5_found = c5["delta"] > 0
    items.append({
        "id": 5, "type": "brick_improves_some_tactic",
        "found": bool(c5_found),
        "search_space": "search/T decks with 1 vs 2 target copies, h=2",
        "case": c5,
    })

    c6 = cs.remove_strong_case(rules)
    c6_found = bool(c6["metric_improved_by_removal"])
    items.append({
        "id": 6, "type": "remove_strong_card_improves_metric",
        "found": c6_found,
        "search_space": "deck {starter,fin,destroy,blank} vs deck minus destroy",
        "case": c6,
    })

    c7 = cs.duplicate_waste_case(rules)
    c7_found = bool(c7["hopt_x2_equals_x1"] and c7["non_hopt_x2_greater_x1"])
    items.append({
        "id": 7, "type": "duplicate_hopt_waste",
        "found": c7_found,
        "search_space": "hand x1/x2 for HOPT vs non-HOPT draw2, MDP exact",
        "case": c7,
    })

    c8 = cs.all_diff_case(rules)
    c8_found = (max(c8["F_curve_diff"]) > max(c8["F_curve_dup"]) and
                c8["witness_diff_hand"]["result"]["status"] == "reachable" and
                c8["witness_dup_hand"]["result"]["status"] == "unreachable")
    items.append({
        "id": 8, "type": "all_different_beats_duplicate",
        "found": bool(c8_found),
        "search_space": "deck p1+p2 vs p1x2, h=0..4 and hand oracle",
        "case": c8,
    })

    c9 = cs.equiv_hand_case(rules)
    c9_found = (len(c9["multiple_roots_result"].get("brackets") or []) >= 2 and
                c9["deck_size_comparison"]["equivalent_h_on_N8"] !=
                c9["deck_size_comparison"]["equivalent_h_on_N40"])
    items.append({
        "id": 9, "type": "equivalent_hand_count_ambiguous_by_curve_and_deck_size",
        "found": bool(c9_found),
        "search_space": "h=0..4 curves, target 0.3; N=8 vs N=40 same F3",
        "case": c9,
    })

    c10 = cs.already_achieved_case(rules)
    c10_found = c10["delta"] == 0.0 and c10["mdp_value_already_met"] == 1.0
    items.append({
        "id": 10, "type": "goal_already_achieved_extra_resource_zero",
        "found": bool(c10_found),
        "search_space": "fixed state field has fin; add starter effect, MDP exact",
        "case": c10,
    })

    c11 = cs.goal_reversal_case(goal_data)
    rev = c11["reversed_cards"]
    c11_found = (rev["starter"]["G1_marginal"] > rev["starter"]["G2_marginal"]
                 and rev["starter_fin2"]["G1_marginal"] <
                 rev["starter_fin2"]["G2_marginal"])
    items.append({
        "id": 11, "type": "different_goals_reverse_rankings",
        "found": bool(c11_found),
        "search_space": "G1/G2/G3 card marginals and race horizon scan",
        "case": c11,
    })
    return items


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t0 = time.perf_counter()
    items = collect()
    res = {
        "schema": "r14_counterexamples_v1",
        "search_protocol_zh": "自动枚举/遍历小牌组、手牌多重集、规则组合与"
                              "已有全量牌组对；每个反例保存规则/牌组/手牌/顺序/"
                              "数学计算/终局结果/错误原因（有动作日志则一并保存）。",
        "no_strength_scores": True,
        "items": items,
        "found_count": sum(1 for x in items if x["found"]),
        "run": common.Timer().stats(elapsed_sec=round(time.perf_counter() - t0, 3)),
    }
    common.write_json(out_dir / "counterexamples.json", res)
    common.write_csv(out_dir / "counterexamples.csv", [
        {"id": x["id"], "type": x["type"], "found": x["found"],
         "search_space": x["search_space"],
         "error_cause_zh": x["case"].get("error_cause_zh", "")}
        for x in items])
    if verbose:
        print("R14 反例搜索完成: %d/%d found" % (res["found_count"], len(items)))
        for x in items:
            print(" ", x["id"], x["type"], x["found"])
    return res


if __name__ == "__main__":
    run(verbose=True)
