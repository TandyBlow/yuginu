"""Summaries and Chinese markdown for frozen-R18 validation."""
from collections import Counter, defaultdict

from . import paths


def _group_key(r):
    return (r["config"], r["budget"], r["time_limit"], r["split"])


def summarize(rows, cases):
    by = defaultdict(list)
    for r in rows:
        by[_group_key(r)].append(r)
        by[(r["config"], r["budget"], r["time_limit"], "all")].append(r)
    summary = {}
    for (cfg, budget, tl, split), rs in sorted(by.items()):
        if split not in ("dev", "holdout", "all"):
            continue
        n = len(rs)
        summary[f"{cfg}|{budget}|{tl}|{split}"] = {
            "config": cfg, "budget": budget, "time_limit": tl, "split": split,
            "cases": n,
            "solved": sum(1 for r in rs if r["found"]),
            "verified": sum(1 for r in rs if r["verified"]),
            "different_route": sum(1 for r in rs
                                   if r.get("different_from_reference")),
            "mean_expansions": round(
                sum((r["expansions"] or 0) for r in rs) / n, 1) if n else 0,
            "mean_engine_steps": round(
                sum((r["engine_steps"] or 0) for r in rs) / n, 1) if n else 0,
            "mean_elapsed_sec": round(
                sum(r["elapsed_sec"] for r in rs) / n, 3) if n else 0,
            "total_elapsed_sec": round(
                sum(r["elapsed_sec"] for r in rs), 3),
            "status_counts": dict(Counter(r["status"] for r in rs)),
            "unsupported": sum(1 for r in rs if r.get("unsupported")),
            "error": sum(1 for r in rs if r.get("error")),
        }
    # per-case best outcome per core config at highest budget
    per_case = {}
    for c in cases:
        cid = c["case_id"]
        rs = [r for r in rows if r["case_id"] == cid]
        best = [r for r in rs if r["found"]]
        per_case[cid] = {
            "split": c["split"], "category": c["category"],
            "group": c["group"], "seed": c["seed"],
            "solved_by_any": bool(best),
            "verified_by_any": any(r["verified"] for r in rs),
            "configs_solved": sorted(set(r["config"] for r in best)),
            "min_budget_solved": min(
                (r["budget"] for r in best), default=None),
            "different_routes": sorted(set(
                r["config"] for r in rs
                if r.get("different_from_reference") and r["found"])),
        }
    return {"summary": summary, "per_case": per_case,
            "configs": sorted(set(r["config"] for r in rows)),
            "budgets": sorted(set(r["budget"] for r in rows))}


def write_report(out, rows, cases):
    s = out["summary"]
    a = out["audit"]
    lines = ["# R18_SEARCH_VALIDATION —— 冻结 R18 搜索器独立复核", ""]
    lines.append("R18 源码与测试集在搜索前冻结（`r18_freeze.json`）；"
                 "正式搜索只读取 query 文件（不含路线/胜利），"
                 "不读取 R18 answer 中的操作顺序或终场。")
    lines.append("")
    lines.append("## 1. 复核矩阵与总体结果")
    lines.append("")
    lines.append("| 配置 | 预算/时限 | 拆分 | n | 发现 | 原引擎验证 | 平均扩展 | 平均耗时s | 不同路线 |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for k, v in s.items():
        if v["split"] == "all":
            lines.append(
                f"| {v['config']} | {v['budget']}/{v['time_limit']}s | "
                f"all | {v['cases']} | {v['solved']} | {v['verified']} | "
                f"{v['mean_expansions']} | {v['mean_elapsed_sec']} | "
                f"{v['different_route']} |")
    lines.append("")
    lines.append("### 按开发集 13 / 留出集 8 拆分（最高预算 1500/15s 与 extended）")
    lines.append("")
    lines.append("| 配置 | 预算 | dev | holdout | 平均扩展(dev/holdout) |")
    lines.append("|---|---|---:|---:|---|")
    for cfg in out["configs"]:
        for b in out["budgets"]:
            d = s.get(f"{cfg}|{b}|"
                      + ("15.0" if b == 1500 else
                         "5.0" if b == 400 else
                         "2.0" if b == 80 else "60.0") + "|dev")
            h = s.get(f"{cfg}|{b}|"
                      + ("15.0" if b == 1500 else
                         "5.0" if b == 400 else
                         "2.0" if b == 80 else "60.0") + "|holdout")
            if d and h and b in (1500, 5000):
                lines.append(
                    f"| {cfg} | {b} | {d['solved']}/{d['cases']} | "
                    f"{h['solved']}/{h['cases']} | "
                    f"{d['mean_expansions']}/{h['mean_expansions']} |")
    lines.append("")
    lines.append("## 2. 21 个案例逐项结果")
    lines.append("")
    lines.append("| case | split | 任意配置发现 | 原引擎验证 | 最早预算 | 不同路线配置 |")
    lines.append("|---|---|---:|---:|---:|---|")
    for cid, v in sorted(out["per_case"].items()):
        lines.append(
            f"| {cid} | {v['split']} | {v['solved_by_any']} | "
            f"{v['verified_by_any']} | {v['min_budget_solved']} | "
            f"{','.join(v['different_routes']) or '-'} |")
    lines.append("")
    lines.append("## 3. H1 排序规则审计")
    lines.append("")
    lines.append(f"- 静态扫描模块：{', '.join(a['scanned_modules'])}")
    lines.append(f"- 发现卡号字面量/中文卡名字面量规则："
                 f"{a['hardcoded_card_rule_detected']} "
                 f"(literal_findings={len(a['literal_findings'])})")
    lines.append(f"- 结论：{a['verdict']}")
    lines.append("- 字面量扫描仅把 cards.cdb 中真实存在的卡号视为卡号常量；"
                 "`v2_features.py` 的大整数是类型/标记位掩码，"
                 "`ordering.py`/`planner.py` 的 code 比较是通用字段比较或集合成员判断，"
                 "不含具体卡号/卡名常量。")
    lines.append("")
    lines.append("人工规则清单（通用启发式，非卡号特判）：")
    for r in a["hand_authored_heuristics"]:
        lines.append(f"- `{r['module']}`：{r['rule']}。{r['note']}。")
    lines.append("")
    lines.append("## 4. 泛化风险与局限")
    lines.append("")
    lines.append("- 21 个正例只覆盖 3 套不同主卡构建（原神、耀圣=R10 original、"
                 "R11 候选）与两个体系；dev/holdout 按案例序号划分而非按卡组/体系划分，"
                 "留出集不是跨体系泛化测试。")
    lines.append("- 搜索使用固定牌序存在性模式；搜索结果不能直接当作在线策略胜率"
                 "（详见 ROUND19_REPORT 信息公平与基线章节）。")
    lines.append("- H1 的排序与启发式来自 R18 开发过程，含人工阈值/位置偏好；"
                 "虽无卡号特判，仍存在隐含战术偏好。")
    lines.append("")
    md = paths.ROOT / "experiments/circular_v2/R18_SEARCH_VALIDATION.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md
