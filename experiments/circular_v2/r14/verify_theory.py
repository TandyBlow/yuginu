"""Run and persist the 15 virtual-environment theory checks."""
import json
import time

from . import common
from .theory_checks_a import (check_1_hypergeometric,
                              check_2_first_success_waiting,
                              check_3_rth_success, check_4_draw2_distance,
                              check_5_search_vs_draw2,
                              check_6_negate_nonlinearity,
                              check_7_followup, check_8_destroy_gy)
from .theory_checks_b import (check_9_brick_draw, check_10_substitutes,
                              check_11_complementary, check_12_multi_tactic,
                              check_13_hopt_duplicates,
                              check_14_search_target_in_hand,
                              check_15_time_value)
from .vgame_types import make_rules


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    timer = common.Timer()
    rules = make_rules()
    checks = [
        check_1_hypergeometric(rules),
        check_2_first_success_waiting(rules),
        check_3_rth_success(rules),
        check_4_draw2_distance(rules),
        check_5_search_vs_draw2(rules),
        check_6_negate_nonlinearity(rules),
        check_7_followup(rules),
        check_8_destroy_gy(rules),
        check_9_brick_draw(rules),
        check_10_substitutes(rules),
        check_11_complementary(rules),
        check_12_multi_tactic(rules),
        check_13_hopt_duplicates(rules),
        check_14_search_target_in_hand(rules),
        check_15_time_value(rules),
    ]
    result = {
        "schema": "r14_theory_checks_v1",
        "n_checks": len(checks),
        "passed": sum(1 for c in checks if c.get("pass")),
        "failed": sum(1 for c in checks if not c.get("pass")),
        "checks": checks,
    }
    result["run"] = timer.stats()
    common.write_json(out_dir / "theory_checks.json", result)
    rows = []
    for c in checks:
        rows.append({"id": c["id"], "name": c["name"],
                     "pass": c["pass"]})
    common.write_csv(out_dir / "theory_checks.csv", rows)
    _plots(out_dir, checks)
    if verbose:
        print("R14 理论校验：%d/%d 通过" %
              (result["passed"], result["n_checks"]))
        for c in checks:
            print("  [%s] %02d %s" %
                  ("PASS" if c["pass"] else "FAIL", c["id"], c["name"]))
    return result


def _plots(out_dir, checks):
    by_id = {c["id"]: c for c in checks}
    series = {}
    c10 = by_id[10]["F_curves_h1_to_4"]
    for name in ("A_only", "A_and_B"):
        series[name] = [(h, p) for h, p in zip(range(1, 5), c10[name])]
    c9 = by_id[9]["curve"]
    series["search+T_brick"] = [(r["h"], r["probability"]) for r in c9]
    c12 = by_id[12]["results"]
    series["dual_G1"] = [(h, p) for h, p in
                         zip(range(1, 5), c12["G1_fin"]["F"])]
    series["dual_G1_or_G2"] = [(h, p) for h, p in
                               zip(range(1, 5), c12["G1_or_G2"]["F"])]
    common.write_svg_lines(
        out_dir / "probability_curves.svg",
        "F(h): 随机 h 张手牌可达概率（虚拟环境）", series,
        xlabel="手牌张数 h", ylabel="F(D,G,h)")
    ws = {"starter_first_success": [
        (int(k), v["R_H"])
        for k, v in sorted(by_id[2]["H_sensitivity"].items(),
                           key=lambda kv: int(kv[0]))]}
    for r in by_id[3]["rows"]:
        ws[f"res_r{r['r']}"] = [
            (int(k), v["R_H"])
            for k, v in sorted(r["H_sensitivity"].items(),
                               key=lambda kv: int(kv[0]))]
    common.write_svg_lines(
        out_dir / "waiting_RH_sensitivity.svg",
        "R_H = E[min(T_G,H)] 随预算 H 变化", ws,
        xlabel="预算 H（额外抽牌测量上限）", ylabel="R_H")
    neg = {}
    for key in ("one_draw2_nocost", "three_draw2_nocost", "combo_nocost",
                "three_draw2_cost1"):
        t = by_id[6]["tables"][key]
        neg[key] = [(int(k), t["values_saved"][int(k)]) for k in t["rows"]]
    common.write_svg_lines(
        out_dir / "negation_values.svg",
        "k 次无效带来的损失减少（minimax）", neg,
        xlabel="无效次数 k", ylabel="saved loss")


if __name__ == "__main__":
    r = run()
    print(json.dumps({"passed": r["passed"], "failed": r["failed"]},
                     ensure_ascii=False))
