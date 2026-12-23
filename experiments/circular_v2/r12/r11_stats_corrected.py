"""Rebuild R11 suppression statistics on paired same-sample denominators."""
import json
from collections import Counter

from . import common

RAW = common.ROOT / "experiments/circular_v2/r11_results/suppression/suppression.json"

A_OUTCOMES = ("verified_exec_success", "verified_exec_failure",
              "verified_exec_unknown", "search_incomplete",
              "semantic_or_model_failure", "missing_row")


def _a_outcome(r):
    if not r:
        return "missing_row"
    if not r.get("a_verified"):
        cls = r.get("outcome_class")
        return "search_incomplete" if cls == "search_incomplete" else \
            (cls or "semantic_or_model_failure")
    if r.get("a_exec_solved") is True:
        return "verified_exec_success"
    if r.get("a_exec_solved") is False:
        return "verified_exec_failure"
    return "verified_exec_unknown"


def _b_outcome(r, key):
    b = (r.get("budgets") or {}).get(key)
    if not b:
        return "no_replay_record"
    oc = b.get("outcome")
    if b.get("solved"):
        return "replanned_success" if b.get("replanned_success") else \
            "verified_same_plan"
    if oc == "interrupted_with_interference":
        return "interrupted_with_interference"
    if oc == "interrupted_by_board":
        return "interrupted_by_board"
    if oc == "plan_executed_goal_missing":
        return "plan_executed_goal_missing"
    return oc or "route_replay_failure"


def correct_goal(rows):
    n = len(rows)
    a_dist = Counter(_a_outcome(r) for r in rows)
    a_success = a_dist["verified_exec_success"]
    a_known = a_success + a_dist["verified_exec_failure"]
    a_unknown = n - a_known
    out = {
        "n": n, "a_outcomes": dict(a_dist),
        "a_success_known": a_success, "a_known": a_known,
        "a_unknown": a_unknown,
        "a_lower_all": round(a_success / n, 6) if n else None,
        "a_upper_all": round((a_success + a_unknown) / n, 6) if n else None,
        "budgets": {},
    }
    keys = sorted({k for r in rows for k in (r.get("budgets") or {})},
                  key=int)
    for key in keys:
        b_dist = Counter(_b_outcome(r, key) for r in rows)
        paired, a_s, b_s, n_interf, n_no_interf_success = 0, 0, 0, 0, 0
        for r in rows:
            ao = _a_outcome(r)
            bo = _b_outcome(r, key)
            b = (r.get("budgets") or {}).get(key) or {}
            if b.get("policy_used", 0) > 0:
                n_interf += 1
            if ao in ("verified_exec_success", "verified_exec_failure") and \
                    bo != "no_replay_record":
                paired += 1
                a_s += ao == "verified_exec_success"
                b_s += bool(b.get("solved"))
                if bo == "verified_same_plan" and b.get(
                        "policy_used", 0) == 0:
                    n_no_interf_success += 1
        unknown = n - paired
        # same-sample paired difference A - B, plus worst/best bounds
        supp_point = round((a_s - b_s) / paired, 6) if paired else None
        supp_lo = round((a_s - b_s - unknown) / n, 6) if n else None
        supp_hi = round((a_s - b_s + unknown) / n, 6) if n else None
        out["budgets"][key] = {
            "n_total": n, "n_paired": paired, "n_unknown": unknown,
            "a_success_paired": a_s, "b_success_paired": b_s,
            "a_rate_paired": round(a_s / paired, 6) if paired else None,
            "b_rate_paired": round(b_s / paired, 6) if paired else None,
            "suppression_paired": supp_point,
            "suppression_lower_all_unknown_worst": supp_lo,
            "suppression_upper_all_unknown_best": supp_hi,
            "b_outcomes": dict(b_dist),
            "n_policy_interference_observed": n_interf,
            "n_same_plan_no_interference_success": n_no_interf_success,
        }
    return out


def correct_all(raw):
    return {
        "source": "experiments/circular_v2/r11_results/suppression/"
                  "suppression.json",
        "schema": raw.get("schema"),
        "endboard_ids": raw.get("endboard_ids"),
        "goals": {g: correct_goal(v.get("rows") or [])
                  for g, v in (raw.get("results") or {}).items()},
        "notes": [
            "paired statistic uses same rows for A and B; rows without a "
            "verified A route are unknown, not failures",
            "lower/upper bounds treat all unknown rows as B-win / A-win "
            "extremes respectively",
            "historical r11 suppression.json is left unchanged",
        ],
    }


def render_md(res):
    lines = [
        "# R11 压制统计修正（同一样本口径）",
        "",
        "原始结果保留在 `experiments/circular_v2/r11_results/suppression/"
        "suppression.json`，未修改。",
        "旧口径把 A 的 n=11 比率（或下界）减去 B 的 n=可重放 比率，"
        "分母不同（如 9/11 - 6/9），且把未验证样本计入了 B 的样本。",
        "",
    ]
    for goal, r in res["goals"].items():
        lines += [
            f"## {goal}",
            "",
            f"总数 n={r['n']}，A 已知执行成功 {r['a_success_known']}，"
            f"A 未知 {r['a_unknown']}；A 成功率（全样本界）"
            f"[{r['a_lower_all']}, {r['a_upper_all']}]。",
            f"A 结局分布：`{json.dumps(r['a_outcomes'], ensure_ascii=False)}`",
            "",
            "| budget | n_paired | n_unknown | A成功 | B成功 | 配对压制率(A-B) | 全样本下界 | 全样本上界 | B结局 |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for key, b in r["budgets"].items():
            bo = ",".join(f"{k}:{v}" for k, v in sorted(b["b_outcomes"].items()))
            lines.append(
                f"| {key} | {b['n_paired']} | {b['n_unknown']} | "
                f"{b['a_success_paired']} | {b['b_success_paired']} | "
                f"{b['suppression_paired']} | "
                f"{b['suppression_lower_all_unknown_worst']} | "
                f"{b['suppression_upper_all_unknown_best']} | {bo} |")
        lines += [
            "",
            "同一样本内无干扰且原计划成功的样本数：" +
            ", ".join(f"b{k}={b['n_same_plan_no_interference_success']}"
                      for k, b in r["budgets"].items()) +
            "；观察到策略干扰的样本数：" +
            ", ".join(f"b{k}={b['n_policy_interference_observed']}"
                      for k, b in r["budgets"].items()) + "。",
            "",
        ]
    lines += [
        "## 修正后结论",
        "",
        "- 瑶圣-花（yaosheng_hana）budget=2：配对 9 个样本中 A 9 成功、B 6 成功，"
        "配对压制率 3/9=0.3333；全样本上下界 [0.0909, 0.4545]（2 个未知样本）。",
        "- 数学 Laplace（math_laplace）budget=2：配对 5 个样本中 A 5 成功、B 4 成功，"
        "配对压制率 1/5=0.2000；全样本上下界 [-0.4545, 0.6364]（6 个未知样本）。",
        "- 历史文件中把未验证样本当作 B 的分母/未做配对产生的数值不可用于结论；"
        "未知统一保留为未知并给出保守上下界。",
    ]
    return "\n".join(lines) + "\n"


def main():
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    res = correct_all(raw)
    common.write_json(common.OUT / "r11_stats_corrected.json", res)
    (common.ROOT / "ROUND11_STATISTICS_CORRECTED.md").write_text(
        render_md(res), encoding="utf-8")
    print(json.dumps({g: {k: {kk: vv for kk, vv in b.items()
                              if kk in ("n_paired", "n_unknown",
                                        "suppression_paired",
                                        "suppression_lower_all_unknown_worst",
                                        "suppression_upper_all_unknown_best")}
                           for k, b in r["budgets"].items()}
                      for g, r in res["goals"].items()},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
