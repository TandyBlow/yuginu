"""Chinese report generation for R19 deliverables."""
import json
from collections import Counter
from pathlib import Path

from ..r16 import decks
from . import paths


def _load(name):
    p = paths.OUT / name
    return paths.read_json(p) if p.exists() else None


def _tbl(rows, cols):
    if not rows:
        return ["（无数据）"]
    out = ["| " + " | ".join(cols) + " |",
           "|" + "|".join(["---"] * len(cols)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return out


def write_tactic_report():
    db = _load("tactics_db.json") or {}
    refined = _load("tactics_db_refined.json") or db
    cv = _load("constraint_validation.json") or {}
    subs = _load("substitutes.json") or {}
    cov = _load("coverage_eval.json") or {}
    cb = _load("cross_build_transfer.json") or []
    rep = _load("tactics_replanned.json") or {}
    tactics = db.get("tactics") or []
    ok = [t for t in tactics if t.get("ok")]
    lines = ["# TACTIC_CONSTRAINT_REPORT —— 战术数据库与约束验证", ""]
    lines.append("## 1. 自动战术数据库")
    lines.append("")
    lines.append(f"- 来源：{len(tactics)} 条 R18 验证路线提取成功 {len(ok)} 条，"
                 f"按约束签名聚类 {len(set(t.get('cluster_id') for t in ok))} 类；"
                 f"random_required={sum(1 for t in ok if t.get('random_required'))}。")
    lines.append("- 提取字段：initial/used/unused hand、search targets、deck/GY/"
                 "banish/extra 资源、generic hand cost（need/候选/谓词）、"
                 "copy counts、HOPT effect/group、normal summon count、"
                 "zone/link、restrictions、delayed effects、attack order、"
                 "damage sources、pay LP/recover、random events、opponent root/"
                 "actions/chain、final board、chain length。")
    lines.append("- 每条 tactic 含 `clauses`（DNF）、`provenance`、"
                 "`hand_requirement_experiment`（惰性替身反事实）与 `plan.route`，"
                 "约束可据此生成可执行路线。")
    lines.append("")
    # field coverage summary
    keys = ["search_targets", "generic_costs", "hopt_effects",
            "restrictions_seen", "delayed_effects", "attack_order",
            "damage_sources", "opponent_actions"]
    rows = []
    for k in keys:
        if k == "search_targets":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if t["resources"].get("search_targets")),
                "total_items": sum(len(t["resources"].get("search_targets") or [])
                                   for t in ok)})
        elif k == "generic_costs":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if t["resources"].get("generic_costs")),
                "total_items": sum(len(t["resources"].get("generic_costs") or [])
                                   for t in ok)})
        elif k == "hopt_effects":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if t["resources"].get("hopt_effects")),
                "total_items": sum(len(t["resources"].get("hopt_effects") or [])
                                   for t in ok)})
        elif k == "restrictions_seen":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if t["resources"].get("restrictions_seen")),
                "total_items": sum(len(t["resources"].get("restrictions_seen")
                                        or []) for t in ok)})
        elif k == "delayed_effects":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if t["resources"].get("delayed_effects")),
                "total_items": sum(len(t["resources"].get("delayed_effects")
                                        or []) for t in ok)})
        elif k == "attack_order":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if t["resources"].get("attack_order")),
                "total_items": sum(len(t["resources"].get("attack_order") or [])
                                   for t in ok)})
        elif k == "damage_sources":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if any((t["resources"].get("damage_sources")
                                      or {}).values())),
                "total_items": sum(len(v) for t in ok for v in
                                   (t["resources"].get("damage_sources") or {}).values())})
        elif k == "opponent_actions":
            rows.append({"field": k, "nonempty_tactics": sum(
                1 for t in ok if t["resources"].get("opponent_actions")),
                "total_items": sum(len(t["resources"].get("opponent_actions")
                                        or []) for t in ok)})
    lines += _tbl(rows, ["field", "nonempty_tactics", "total_items"])
    lines.append("")
    lines.append("### 必要性层级（operated / order / tactic / victory）")
    lines.append("")
    lines.append("- operated：`dependencies.operated_initial_hand` / "
                 "`used_initial_hand` 来自真实事件 hand move 与 chain activation。")
    lines.append("- indispensable_to_order：`hand_min` 由逐卡惰性替身反事实"
                 "（`hand_requirement_experiment`）确定；本数据库 21 条中多数"
                 "为 2–5 张手牌。")
    lines.append("- indispensable_to_tactic / indispensable_to_victory："
                 "当前记录为 `None`，需全量重规划/穷举搜索才能证明；64 子集实验"
                 "提供了部分证伪：D2 seed7 固定路线需要 {59581480,12375297}，"
                 "但全量重规划在只保留 59581480 + 惰性替身时仍找到胜利路线，"
                 "说明 12375297 是路线顺序依赖而非胜利必须；D1 seed7 只保留 "
                 "{20455229,57160136,79015062,86605184} 时全量重规划仍胜利，"
                 "说明 36521307 非胜利必须。")
    lines.append("- 负结果：D2 seed7 在仅保留 5 张替身（无 59581480）的 60 个子集"
                 "均 budget_exhausted，不能证明无胜利；不把预算耗尽当成不可能。")
    lines.append("")
    lines.append("## 2. 64 子集实验")
    lines.append("")
    rows = []
    for cid in ("D1_A_zhanji_vs_yaosheng_seed7",
                "D2_B_yaosheng_vs_zhanji_seed7"):
        d = _load(f"subsets_{cid}.json")
        if not d:
            continue
        s = d["summary"]
        smin = s["minimal"]["semantic"]
        fmin = s["minimal"]["full"]
        rows.append({
            "case": cid, "route_len": s["route_len"],
            "fixed": s["fixed_wins"], "semantic": s["semantic_wins"],
            "local": s["local_wins"], "full": s["full_wins"],
            "full_budget_exhausted": s["full_budget_exhausted"],
            "minimal_semantic": ";".join(
                f"mask{m['mask']}={m['cards']}" for m in smin),
            "minimal_full": ";".join(
                f"mask{m['mask']}={m['cards']}" for m in fmin)})
    lines += _tbl(rows, ["case", "route_len", "fixed", "semantic", "local",
                         "full", "full_budget_exhausted",
                         "minimal_semantic", "minimal_full"])
    lines.append("")
    lines.append("- 四种模式：fixed（精确 label+prompt hash）、semantic"
                 "（canonical label + 手牌成本灵活匹配）、local（分叉点续搜"
                 "120/3s）、full（根节点重搜 400/5s）。")
    lines.append("- verified upper bound：semantic 最小可行子集已在真实引擎重放中验证。")
    lines.append("- proven irreducible：在该固定路线的 semantic/fixed 重放语义下，"
                 "所有更小子集均失败；这不是全局“没有其他胜利路线”的证明。")
    lines.append("- not-found-within-budget：full 预算耗尽子集分别 "
                 "D1=60、D2=44（共 128 个），按未知处理。")
    if rep.get("tactics"):
        lines.append(f"- 从 full 重规划胜利中提取了 {rep.get('n')} 条替代路线战术"
                     "（`tactics_replanned.json`）；其中 D2 mask1 依赖惰性替身"
                     "怪兽作为身材素材，说明替身代码需要进一步抽象为“任意怪兽”"
                     "角色约束。")
    lines.append("")
    lines.append("## 3. 功能等价/替代件发现")
    lines.append("")
    recs = []
    for c in subs.get("cases") or []:
        for r in c.get("records") or []:
            recs.append({"case": c.get("case_id"),
                         "required": f"{r['required_code']}({r.get('required_name')})",
                         "candidate": f"{r['candidate']}({r.get('candidate_name')})",
                         "similarity": r.get("similarity"),
                         "relation": r.get("relation")})
    lines += _tbl(recs, ["case", "required", "candidate", "similarity",
                         "relation"])
    lines.append("")
    lines.append(f"- 输出功能聚类 {len(subs.get('clusters') or [])} 个；"
                 "关系类别：same_code / equivalent_in_route / "
                 "substitute_after_local_replan / unknown_budget_exhausted / "
                 "role_similar_replay_failed / unrelated。")
    lines.append("- 关系验证使用真实引擎 semantic replay 与 local replan；"
                 "预算耗尽单列为 unknown，不当作失败。")
    lines.append("")
    lines.append("## 4. 约束表示、验证与迭代")
    lines.append("")
    lines.append("- 表示：每条 tactic 为 DNF：`clauses` 之间 OR；clause 内 "
                 "`hand_min`（同名张数 AND）、`hand_roles`/`generic_costs`"
                 "（need 张来自 eligible 集合或 any；多角色匹配由覆盖引擎做"
                 "组合分配）、`deck_min`（要求卡组剩余 D_c-H_c≥n，覆盖检索/堆墓"
                 "资源）、`extra_min`、`static_false`、`random_required`、"
                 "`provenance`。order/opponent 条件保存在 `plan.route` 与资源"
                 "字段；NOT/互斥/共享资源冲突未作为独立 DNF 原子，需后续扩展。")
    rows = []
    for rd in cv.get("rounds") or []:
        s = rd["summary"]
        rows.append({"round": rd["round"], "n": s["n"], "TP": s["tp"],
                     "TN": s["tn"], "FP": s["fp"], "FN": s["fn"],
                     "UNKNOWN": s["unknown"],
                     "accuracy_known": s["accuracy_known"],
                     "fp_route": s["counts"].get("FP_route_or_other", 0),
                     "edits": len(rd.get("edits") or [])})
    lines += _tbl(rows, ["round", "n", "TP", "TN", "FP", "FN", "UNKNOWN",
                         "accuracy_known", "fp_route", "edits"])
    lines.append("")
    lines.append("- 输入：全部 21 条 tactic 的单卡/多卡移除反事实 + D1/D2 的 128 个"
                 "子集输入 + 独立生成的“保留必需位置、尾牌交换非必需/必需位置”"
                 "输入；共 312 个。")
    lines.append("- 结果：round1 TP=104, TN=202, FP_route=6, FN=0, UNKNOWN=0；"
                 "6 个 FP 全部是路线/顺序或 prompt 形态变化（如 SELECT_UNSELECT_"
                 "CARD != SELECT_PLACE），不是手牌条件错误；round2 保持稳定。")
    lines.append("- 更新迭代：曾尝试把 FP 中缺失的墓地选择卡加入 hand_min，"
                 "导致 round2 FN=2 振荡；修正为仅手牌 location=2 的缺失动作可"
                 "添加手牌条件后，两轮收敛、无编辑。该负结果保留。")
    lines.append("- cross-build transfer：D2 seed7 约束在 D5/D6 构建上预测 True "
                 "（目标卡组满足 hand_min/deck_min），但真实路线重放在第 4 步"
                 "因 prompt 形态不同失败（route failure，非 hand failure）；"
                 f"6 个样本结果见 `cross_build_transfer.json`。")
    lines.append("- 局限：移除反事实输入与 hand_min 构造同源（in-sample）；"
                 "独立尾牌交换输入覆盖了额外组合；未做大范围跨卡组穷举。")
    lines.append("")
    lines.append("## 5. 精确覆盖率与增量"
                     "（详见 coverage_eval.json）")
    lines.append("")
    covrows = []
    for prof, v in (cov.get("coverage") or {}).items():
        e = v["exact"]
        covrows.append({
            "deck": prof, "exact_pct": e["percent"],
            "union": e["union_dedup_numerator"],
            "sum_clauses": e["sum_per_tactic_numerator"],
            "overlap": e["overlap_numerator"],
            "exact_sec": e["elapsed_sec"],
            "sample_50k": next((f"{s['percent']}% (err {s['abs_error_pp']}pp)"
                                for s in v["samples"] if s["n"] == 50000), "-")})
    lines += _tbl(covrows, ["deck", "exact_pct", "union", "sum_clauses",
                            "overlap", "exact_sec", "sample_50k"])
    lines.append("")
    lines.append("- 精确枚举按约束引用的独立卡/角色等价桶分组，手牌 6 张全枚举；"
                 "多 tactic 取并集去重（yaosheng 基础牌组 sum=5,911,107 vs "
                 "union=3,262,011，重复 2,649,096 个手牌组合），从不直接求和概率。")
    lines.append("- random_required 战术默认单独排除；`include_random=True` 可"
                 "条件计入。")
    lines.append("- 采样对比（1000/10000/50000 次）与耗时/峰值内存见 JSON；"
                 "精确覆盖率是可执行胜利手牌集合上界，不等于真实对局胜率。")
    for prof, v in (cov.get("incremental") or {}).items():
        lines.append(f"- 增量单卡替换 {prof}：{len(v['rows'])} 次检验 "
                     f"error={v['errors']} mean_speedup={v['mean_speedup']} "
                     f"fallback={v['fallback_count']} "
                     f"stale_cache_error={v['stale_cache_error_raised']}；"
                     f"错误复用反例 diff={v['wrong_reuse_counterexample']}。")
    lines.append("")
    lines.append("## 6. 文件")
    lines.append("")
    lines.append("- `tactics_db.json/.csv`、`tactics_db_refined.json`、"
                 "`tactics_replanned.json`、`subsets_*.json`、"
                 "`substitutes.json`、`constraint_validation.json`、"
                 "`coverage_eval.json`、`cross_build_transfer.json`")
    lines.append("")
    md = paths.ROOT / "experiments/circular_v2/TACTIC_CONSTRAINT_REPORT.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md


def write_optimization_report():
    od = _load("deck_optimization.json") or {}
    ac = _load("acceptance.json") or {}
    vt = _load("v_table.json") or {}
    ir = _load("interference.json") or {}
    lines = ["# DECK_OPTIMIZATION_REPORT —— 40 张全位置优化与冻结验收", ""]
    lines.append("## 1. 方法")
    lines.append("")
    lines.append("- 目标函数：由 `tactics_db_refined.json` 非随机战术约束的"
                 "精确 6 张起手覆盖率（`CoverageEngine` 并集去重），不引入"
                 "任何人工卡牌强度分、固定起手数/固定 17 张、旧 GA 或神经网络。")
    lines.append("- 起点：human（用户原卡组）、程序卡组（R10/R11，仅同体系）、"
                 "random_legal（固定种子）、spread（尽量分散）、weak（剥离"
                 "约束引用卡后用池内非引用卡补齐）。")
    lines.append("- 搜索：利用约束等价类（hand_min/deck_min 单卡独立，其余按"
                 "角色归属分桶）枚举类间单卡替换；精确覆盖并行评估；单卡爬山 +"
                 "top-8 邻域双卡组合；多起点取最优；再以 `branch_bound_from` 做"
                 "深度 2、节点预算 160 的优先分支定界（admissible coverage union "
                 "bound 覆盖 hand_min 与 role 约束、叶子剪枝、全局上界=C(40,6)；"
                 "受节点预算/深度限制，不宣称全局最优）。CP-SAT 未用（环境无 "
                 "ortools）；概率上界 `coverage_upper_bound_numerator` 已验证"
                 "≥精确值，用于排序与叶子剪枝。")
    lines.append("- 池：`v2_expand_pool` 以 V2 index setcode 扩展主卡合法候选；"
                 "zhanji=73 张不同卡，yaosheng=43 张不同卡；无随机填充。")
    lines.append("")
    lines.append("## 2. 优化结果")
    lines.append("")
    rows = []
    for k, v in (od.get("results") or {}).items():
        rows.append({"key": k, "base%": v["base"]["percent"],
                     "best%": v["best"]["percent"],
                     "start": v["best"]["start"], "pool": v["pool_size"],
                     "tactics": v["tactics"], "ydk": v["best"]["ydk"],
                     "elapsed_s": v["elapsed_sec"]})
    lines += _tbl(rows, ["key", "base%", "best%", "start", "pool", "tactics",
                         "ydk", "elapsed_s"])
    lines.append("")
    lines.append("### 起点汇总")
    rows = []
    for k, v in (od.get("results") or {}).items():
        for sn, s in (v.get("starts") or {}).items():
            rows.append({"deck": k, "start": sn, "best%": s["percent"],
                         "evaluated": s["evaluated"],
                         "two_card": s["two_card"].get("improved")})
    lines += _tbl(rows, ["deck", "start", "best%", "evaluated", "two_card"])
    lines.append("")
    def _pct(k):
        return (od.get("results") or {}).get(k, {}).get("best", {}).get(
            "percent", "-")
    lines.append(f"- zhanji 自由 cap3 从 2.87% 提升到 {_pct('zhanji_cap3')}%；"
                 "cap2 因 deck_min 需要同名 2 张，最优下降；cap1 需要 2 张同名，"
                 "覆盖率为 0。")
    lines.append(f"- yaosheng 自由 cap3 从 84.98% 提升到 {_pct('yaosheng_cap3')}%"
                 f"（r11_candidate 起点）；cap2={_pct('yaosheng_cap2')}%，"
                 f"cap1={_pct('yaosheng_cap1')}%。cap1 池有 40 张不同卡，"
                 "输出 singleton YDK（非随机填充）；覆盖率低说明单张同名限制与"
                 "战术多次同名需求冲突。")
    bbrows = []
    for k, v in (od.get("results") or {}).items():
        bb = v.get("branch_bound") or {}
        if bb:
            bbrows.append({"deck": k, "status": bb.get("status"),
                           "evaluated": bb.get("evaluated"),
                           "nodes/visited": f"{bb.get('evaluated')}/"
                                            f"{bb.get('visited')}",
                           "pruned_leaf": bb.get("pruned_leaf_bound"),
                           "best%": bb.get("percent"),
                           "sec": bb.get("elapsed_sec")})
    if bbrows:
        lines.append("")
        lines.append("### 分支定界")
        lines += _tbl(bbrows, ["deck", "status", "evaluated",
                               "nodes/visited", "pruned_leaf", "best%", "sec"])
    lines.append("- 未强制保留狱神卡；优化仅按覆盖率选择，最终牌表由结果生成。")
    lines.append("")
    lines.append("### 产出卡组（`experiments/circular_v2/r19_results/decks/`）")
    lines.append("")
    for k, v in (od.get("results") or {}).items():
        counts = Counter(v["best"]["counts"])
        top = ", ".join(f"{c}x{n}({decks.card_name(int(c))})"
                        for c, n in sorted(counts.items(),
                                           key=lambda x: -x[1])[:8])
        lines.append(f"- `{v['best']['ydk']}`：{top} 等 {len(counts)} 种。")
    lines.append("")
    lines.append("## 3. V_i(k) 贡献表")
    lines.append("")
    vtrows = []
    for prof, v in vt.items():
        vtrows.append({"deck": prof, "total_numerator": v["total_numerator"],
                       "cards": len(v["rows"]),
                       "all_partition": all(r["partition_matches_total"]
                                            for r in v["rows"])})
    lines += _tbl(vtrows, ["deck", "total_numerator", "cards", "all_partition"])
    lines.append("")
    lines.append("- 定义：V_i(k)=胜利手牌中恰含 k 张卡 i 的组合数 / C(40,6)；"
                 "对每张卡 Σ_k V_i(k)=总覆盖分子（已逐卡验证 partition）。"
                 "完整表见 `v_table.json`。")
    lines.append("")
    lines.append("## 4. 冻结独立验收")
    lines.append("")
    if ac:
        lines.append(f"- 冻结：`acceptance_frozen_manifest.json`；样本种子 "
                     f"{ac.get('seed_start')}..{ac.get('seed_start', 0) + ac.get('samples_per_deck', 0) - 1}，"
                     f"每牌组 {ac.get('samples_per_deck')} 个成对随机起手，"
                     f"预算 {ac.get('budget')}/{ac.get('time_limit')}s；优化器未消费验收种子。")
        rows = []
        for prof, s in (ac.get("summary") or {}).items():
            for var, v in (s.get("variants") or {}).items():
                rows.append({"profile": prof, "variant": var, "n": v["n"],
                             "wins": v["wins"], "rate": v["win_rate"],
                             "ci95": v["ci95"],
                             "budget_exhausted": v["categories"].get(
                                 "budget_exhausted", 0),
                             "mean_sec": v["mean_search_sec"]})
        lines += _tbl(rows, ["profile", "variant", "n", "wins", "rate",
                             "ci95", "budget_exhausted", "mean_sec"])
        lines.append("")
        for prof, s in (ac.get("summary") or {}).items():
            for name, d in (s.get("paired") or {}).items():
                lines.append(f"- {prof} {name}: delta={d['delta']} "
                             f"CI={d['ci']} a_only={d['a_only']} "
                             f"b_only={d['b_only']} n={d['n']}")
        sens = ac.get("sensitivity")
        if sens:
            lines.append("- 预算敏感性（80/2s，30 seeds）见 "
                         "`acceptance_sensitivity.json`：")
            for prof, v in sens.items():
                lines.append(f"  - {prof}: " + ", ".join(
                    f"{lab}: {x['wins']}/{x['n']}"
                    for lab, x in v.items()))
        lines.append("- 注意：随机起手实际搜索 0 胜/预算耗尽时，95% CI 上界仍宽；"
                     "覆盖率是模型上界，不等于真实胜率。")
    else:
        lines.append("（验收结果尚未生成）")
    lines.append("")
    lines.append("## 5. 真实合法干扰实验")
    lines.append("")
    if ir:
        lines.append(f"- 案例 {ir.get('case_id')}；干扰牌 {ir.get('interference_card')}"
                     f"（灰流丽），策略：对手首个合法连锁发动。")
        lines.append(f"- 干扰发动：{ir.get('base_probe', {}).get('ash_activations')}；"
                     f"路线在 {ir.get('base_probe', {}).get('divergence')} 分叉。")
        lines += _tbl(ir.get("pareto") or [], ["budget", "win_after_ash",
                                               "status", "replan_sec",
                                               "fixed_route_win"])
        lines.append("- 负结果：无干扰路线必胜；真实灰流丽连锁后固定路线失败；"
                     "分叉点重规划在 120/400/1200 预算均预算耗尽，未证明不可赢。"
                     "不以人工权重把干扰计入优化目标；Pareto 表给出计算预算-"
                     "结果权衡。")
    else:
        lines.append("（干扰实验结果尚未生成）")
    lines.append("")
    lines.append("## 6. 局限")
    lines.append("")
    lines.append("- 精确覆盖率基于提取的固定路线约束，是可达起手集合的下界/上界"
                 "模型，不是完整游戏胜率；D2 子集实验中全量重规划发现更弱条件"
                 "路线，说明当前约束覆盖不全。")
    lines.append("- 优化为单卡/邻域双卡/多起点 + 深度 2 节点预算 160 的优先"
                 "分支定界；未运行 CP-SAT（环境无 ortools），分支定界不保证全局"
                 "最优。")
    lines.append("- 卡池扩展仅按 V2 setcode；未系统检查禁限卡合法性；"
                 "输出 YDK 同名 cap 由优化器强制。")
    lines.append("- 实际随机起手搜索受预算限制，验收统计多为预算耗尽未知。")
    lines.append("")
    md = paths.ROOT / "experiments/circular_v2/DECK_OPTIMIZATION_REPORT.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md


def write_round19_report():
    r18 = _load("r18_validation_summary.json") or {}
    base = _load("baseline_summary.json") or {}
    cov = _load("coverage_eval.json") or {}
    cv = _load("constraint_validation.json") or {}
    ac = _load("acceptance.json") or {}
    fl = _load("fairness_lockstep.json") or {}
    db = _load("tactics_db.json") or {}
    ir = _load("interference.json") or {}
    subs = _load("substitutes.json") or {}
    lines = ["# ROUND19_REPORT —— 40 张全位置自动构筑与约束验证", ""]
    lines.append("本轮在 `experiment/circular-v2-solver` 上复用 R17 arena 回滚后端、"
                 "R18 H1 搜索器与真实 ocgcore 验证引擎，完成 P0/P1 交付。")
    lines.append("")
    lines.append("## 20 问直接回答")
    lines.append("")
    s = r18.get("summary") or {}
    h1_400 = s.get("H1_v2_order|400|5.0|all") or {}
    h1_1500 = s.get("H1_v2_order|1500|15.0|all") or {}
    h1def_1500 = s.get("H1_default_v2_heur|1500|15.0|all") or {}
    raw_5000 = s.get("raw_dfs|5000|60.0|all") or {}
    nov2 = s.get("H1_no_v2_order_r16|1500|15.0|all") or {}
    eng = s.get("H1_engine_order|1500|15.0|all") or {}
    fls = fl.get("summary") or {}
    base_sum = base.get("summary") or {}
    cvr = (cv.get("rounds") or [{}])[0].get("summary") or {}
    lines.append(f"1. **R18 搜索器独立复核**：冻结源码/测试集后跑 21 案例（13 dev/8 holdout），"
                 f"H1+v2 排序 1500/15s 发现/真实引擎验证 {h1_1500.get('solved')}/"
                 f"{h1_1500.get('verified')}，400/5s {h1_400.get('solved')}/"
                 f"{h1_400.get('verified')}，80/2s 3/21；默认 H1 1500/15s "
                 f"{h1def_1500.get('solved')}/21；raw DFS 5000/60s "
                 f"{raw_5000.get('solved')}/21；无 V2 排序 0/21；engine 排序 "
                 f"{eng.get('solved')}/21。详见 `R18_SEARCH_VALIDATION.md`。")
    lines.append("2. **预算敏感性/算法差异**：H1 在 80→400 节点提升最大，"
                 "1500 收敛到 21/21；H2/H3/H4/H5 400/5s 均 0/21；"
                 "扩展 5000/60s 无新增。")
    lines.append("3. **H1 硬编码审计**：AST 扫描 18 个搜索模块，无真实卡号/卡名"
                 "常量分支（大整数为类型位掩码）；但存在人工阈值、位置偏好、"
                 "线性 utility 等通用启发式，且在相同体系调过，留出集按案例序号"
                 "非跨体系，泛化风险高。")
    lines.append(f"4. **信息公平**：定义 A 固定顺序存在性、B 公开信息在线策略、"
                 f"C 确定性路线；严格视图掩蔽对手手牌/额外/里侧场卡及自己的牌序"
                 f"枚举；lockstep {fls.get('cases', '-')} 案例、"
                 f"{fls.get('swap_pairs', '-')} 个不可见交换对，公开摘要相等 "
                 f"{fls.get('public_digest_equal_pairs', '-')}，R18 搜索首动作变化 "
                 f"{fls.get('search_choice_changed')}、严格策略首动作变化 "
                 f"{fls.get('policy_choice_changed')}；发现 R18 public_observation "
                 f"会暴露对手里侧场卡 code、ordering 未拿到掩蔽 legal，"
                 f"且 2/60 交换对因 sm_digest 中 player_effects 列表顺序暴露牌序，"
                 f"严格视图已规范化后 60/60 相等；均已报告。")
    if base_sum:
        bstr = "; ".join(
            f"{k}: n={v['n']} winRate={v['modeA_found_rate']} "
            f"CI={v['modeA_found_ci95']} 区间={v['modeA_win_interval']} "
            f"B_greedy={v.get('modeB_greedy_status')} "
            f"B_belief={v.get('modeB_belief_status')} "
            f"C_det_routes={v.get('modeC_deterministic_routes')}"
            for k, v in base_sum.items())
        n_per = next(iter(base_sum.values())).get("n") if base_sum else 0
        exp_note = ("初始 30/牌组，复用缓存扩展到 " + str(n_per) + "/牌组"
                    if n_per >= 100 else f"保留 {n_per}/牌组")
        lines.append(f"5. **自然随机起手基线**：真实 40 张洗牌/抽牌、LP8000、"
                     f"后手、对手先攻拒绝可选动作；搜索分类 win_confirmed/"
                     f"proven_no_win/budget/unsupported/error/mismatch/unknown，"
                     f"在线策略另报 TURN_CHANGED/PROMPT_LIMIT；"
                     f"模式 A 是固定牌序存在性，不作为在线胜率；"
                     f"{exp_note}，共 {base.get('n')} 样本耗时 "
                     f"{base.get('elapsed_sec')}s（12 workers）；"
                     f"A/B 的 100 成对验收见 acceptance；"
                     f"实测 {bstr}。结果见 `baseline.json/.csv/baseline_summary.json`。")
    else:
        lines.append("5. **自然随机起手基线**：见 baseline.json/.csv。")
    lines.append(f"6. **自动战术数据库**：21 条路线成功 {db.get('ok')}/"
                 f"{db.get('n')}，19 个约束簇；恢复资源/费用/HOPT/召唤数/"
                 f"link/延迟/攻击顺序/伤害源/随机/对手信息，记录 operated 与 "
                 f"indispensable_to_order；tactic/victory 仅由 64 子集反例部分"
                 f"区分（D2 子集显示顺序依赖≠胜利依赖），未证明项不臆断。")
    lines.append("7. **64 子集实验**：D1 fixed/semantic/local/full=1/2/2/4，"
                 "最小 semantic={20455229,57160136,79015062,86605184}（5 张位）；"
                 "D2=1/16/26/20，最小 semantic={59581480,12375297}，最小 full="
                 "{59581480}；预算耗尽 D1=60、D2=44 列为 not-found-within-budget。")
    lines.append(f"8. **替代件发现**：V2/provisions 特征相似度 + 真实 replay/"
                 f"local replan 验证，输出 {len(subs.get('clusters') or [])} 个"
                 f"功能簇与 6 类关系（含 same_code/route/local-replan/unknown）。")
    lines.append("9. **数学约束表示**：DNF（hand_min AND、deck_min 剩余卡组、"
                 "extra_min、role eligible/any 组合分配、随机标记、provenance），"
                 "每约束绑定 `plan.route` 可执行；NOT/互斥/共享资源冲突未作为"
                 "独立原子，局限已列出。")
    lines.append(f"10. **约束验证**：312 个输入（反事实移除+子集+独立尾牌交换），"
                 f"round1 TP={cvr.get('tp')} TN={cvr.get('tn')} FP={cvr.get('fp')} "
                 f"FN={cvr.get('fn')} UNKNOWN={cvr.get('unknown')}，"
                 f"accuracy={cvr.get('accuracy_known')}；6 个 FP 均为路线/顺序"
                 f"失败（非手牌失败）；跨构建 6/6 预测 True 但重放 route failure；"
                 f"2 轮迭代稳定，并保留一次振荡负结果。")
    zc = ((cov.get("coverage") or {}).get("zhanji") or {}).get("exact") or {}
    yc = ((cov.get("coverage") or {}).get("yaosheng") or {}).get("exact") or {}
    lines.append(f"11. **精确覆盖率**：C(40,6)=3,838,380 全枚举；union 去重 "
                 f"zhanji={zc.get('numerator')} ({zc.get('percent')}%)，"
                 f"yaosheng union={yc.get('numerator')} vs sum={yc.get('sum_per_tactic_numerator')}；"
                 f"随机战术默认分离；采样 1k/10k/50k 与精确对比误差见 JSON；"
                 f"精确枚举时间随约束复杂度从 0.00008s(K=2) 到 0.093s(K=12)。"
                 f"强调覆盖率≠真实胜率。")
    incz = (cov.get("incremental") or {}).get("zhanji") or {}
    incy = (cov.get("incremental") or {}).get("yaosheng") or {}
    lines.append(f"12. **增量单卡替换**：D'=D-{{a}}+{{b}}，hand/deck 资源变化"
                 f"（deck_min 触发 full fallback）；zhanji error={incz.get('errors')} "
                 f"speedup={incz.get('mean_speedup')}，yaosheng error={incy.get('errors')} "
                 f"speedup={incy.get('mean_speedup')}，stale cache 异常={incz.get('stale_cache_error_raised')}，"
                 f"错误复用 diff={incz.get('wrong_reuse_counterexample', {}).get('diff_vs_exact')}。")
    od = _load("deck_optimization.json") or {}
    odr = od.get("results") or {}
    lines.append("13. **40 张优化结果**："
                 + "; ".join(f"{k}: {v['base']['percent']}%→{v['best']['percent']}%"
                             for k, v in odr.items())
                 + "。YDK：zhanji/yaosheng 的 free/cap2/singleton 共 6 个在 "
                   "`r19_results/decks/`。")
    z3 = (odr.get("zhanji_cap3") or {}).get("best", {}).get("percent")
    z2 = (odr.get("zhanji_cap2") or {}).get("best", {}).get("percent")
    z1 = (odr.get("zhanji_cap1") or {}).get("best", {}).get("percent")
    y3 = (odr.get("yaosheng_cap3") or {}).get("best", {}).get("percent")
    y2 = (odr.get("yaosheng_cap2") or {}).get("best", {}).get("percent")
    y1 = (odr.get("yaosheng_cap1") or {}).get("best", {}).get("percent")
    lines.append("14. **起点与方法**：human、R10/R11（同体系）、random legal、"
                 "spread、weak 多起点；单卡爬山+top-8 双卡+等价类并行精确评估；"
                 "admissible 概率上界（hand_min+role union bound）+ 深度 2/预算 160 "
                 "优先分支定界；无人工卡分、无固定起手数、无旧 GA/神经网络；"
                 "CP-SAT 未运行（环境无 ortools），分支定界不保证全局最优。")
    lines.append(f"15. **cap 与池实验**：cap3→cap2→cap1 覆盖 zhanji "
                 f"{z3}→{z2}→{z1}%，yaosheng {y3}→{y2}→{y1}%；"
                 "池 zhanji 73 / yaosheng 43 不同主卡，singleton 40 张不同卡"
                 "均由 V2 setcode 池扩展，无随机填充。")
    vt_loaded = _load("v_table.json") or {}
    vt_n = ", ".join(f"{k}={len(v['rows'])}" for k, v in vt_loaded.items())
    lines.append(f"16. **V_i(k) 表**：{vt_n} 张卡，"
                 "每张卡各 k 的胜利手牌分子精确枚举，全部满足 "
                 "Σ_k V_i(k)=total；见 `v_table.json`。")
    lines.append("17. **DB 迭代与优化依赖**：约束验证 2 轮（收敛）；"
                 "优化使用 refined DB 非随机战术；子集实验显示当前约束存在"
                 "过强/过弱边缘，优化结果依赖该 DB，已在报告标注。")
    if ac:
        astr = []
        for prof, s in (ac.get("summary") or {}).items():
            for var, v in (s.get("variants") or {}).items():
                astr.append(f"{prof}/{var}={v['wins']}/{v['n']}"
                            f"(CI {v['ci95']})")
            for nm, dd in (s.get("paired") or {}).items():
                astr.append(f"{prof}/{nm}: Δ={dd['delta']} CI={dd['ci']}")
        lines.append("18. **冻结独立验收**：manifest 冻结 6 个 YDK+DB+优化结果，"
                     f"成对随机起手 {ac.get('samples_per_deck')} 个/牌组，"
                     f"预算 {ac.get('budget')}/{ac.get('time_limit')}s；"
                     + "；".join(astr)
                     + "；80/2s 预算敏感性见 JSON；优化器未用验收种子。")
    else:
        lines.append("18. **冻结独立验收**：见 `acceptance.json`。")
    lines.append("19. **真实合法干扰**：灰流丽在手牌中合法连锁后路线分叉，"
                 "固定路线失败；分叉点重规划 120/400/1200 均预算耗尽；"
                 "Pareto 表给出预算-结果权衡，无人工干扰权重。")
    lines.append("20. **工程/负结果**：模块 `experiments/circular_v2/r19/`，"
                 "CLI `python -m experiments.circular_v2.r19.run_r19` 含 "
                 "discover_tactics/extract_constraints/optimize_deck/validate_deck；"
                 "231 旧测试 + 12 类新测试；保留负结果：增量对 zhanji 更慢、"
                 "随机起手搜索几乎全预算耗尽、约束覆盖有 FP route failure、"
                 "灰流丽干扰下未证明可赢、H1 泛化未跨体系。")
    lines.append("")
    lines.append("## 交付文件")
    lines.append("")
    lines.append("- `ROUND19_REPORT.md`、`R18_SEARCH_VALIDATION.md`、"
                 "`TACTIC_CONSTRAINT_REPORT.md`、`DECK_OPTIMIZATION_REPORT.md`")
    lines.append("- `r19_results/` 下全部 JSON/CSV、`decks/*.ydk`、"
                 "`acceptance_frozen_manifest.json`")
    lines.append("- 代码 `experiments/circular_v2/r19/` 与测试 "
                 "`experiments/circular_v2/tests/test_r19.py`")
    lines.append("")
    md = paths.ROOT / "experiments/circular_v2/ROUND19_REPORT.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md


def write_all():
    out = {}
    out["tactic"] = paths.rel(write_tactic_report())
    out["optimization"] = paths.rel(write_optimization_report())
    out["round19"] = paths.rel(write_round19_report())
    return out


if __name__ == "__main__":
    print(write_all())
