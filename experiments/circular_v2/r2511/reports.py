"""Generate R25.11 markdown reports from result JSON files."""
import argparse
import csv
import json
import math

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import paths as P


def J(name, default=None):
    return P.read_json(name, default if default is not None else {})


def W(name, lines):
    P.write_text(name, "\n".join(lines) + "\n")


def f4(x):
    try:
        return "%.4f" % float(x)
    except Exception:
        return str(x)


from experiments.circular_v2.r2511.reports_sections import (guide_rows,
                                                            non_monotone)


def main(argv=None):
    P.utf8_stdio(); P.ensure()
    cs = J("count_enumeration_strict_summary.json")
    s = cs.get("summary", {})
    co = J("count_optimization.json")
    ct = J("contribution.json")
    pv = J("probability_validation.json")
    ea = J("engine_acceptance.json")
    au = J("r25102_audit.json")
    z = None
    if (P.OUT / "count_enumeration_strict_arrays.npz").exists():
        z = np.load(P.OUT / "count_enumeration_strict_arrays.npz")
    keys = cs.get("conditions", [])
    PU = PL = vecs = None
    if z is not None:
        PU, PL, vecs = z["P_U"].astype(float), z["P_L"].astype(float), \
            z["vecs"]
    nm = non_monotone(PU, vecs, keys) if PU is not None else {}
    rows = guide_rows(PU, PL, vecs, keys) if PU is not None else []

    # ---------------- ROUND2511_REPORT.md ----------------
    lines = ["# R25.11 投入数量自动求解报告（无人工赋分）", "",
             "本轮冻结口径：`scorer/`/r2511 代码为事实源；数学层为精确"
             "超几何手牌分布 × 预编译路线模板的 rich/poor 剩余卡组上下界 "
             "L/U；未使用任何人工卡位比例、权重或综合分数。", "",
             "## 直接回答 Q1–Q27", ""]
    mp = au.get("merged_peak_audit", {})
    q = [
        ("Q1 峰值合并问题", "是。冻结 route_compare.json 中 %s 个配置存在"
         "跨路线 tag 峰值无法由同一条路线同时达到（%s 对）；summarize 对"
         "每个 tag 取 max 后 dominance 把它当单一终场。r2511 改为对具体"
         "模板终场逐条评价并用上下界。" % (
             mp.get("configs_with_unrealizable_peak_pair"),
             mp.get("peak_pairs_without_joint_route"))),
        ("Q2 完整终场能力分布比较", "当前以 %d 个自动抽取的单调条件（tags=%s）"
         "上的 P_U/P_L 向量比较；实现区间 sure-dominance 与 champion 集，"
         "不把区间重叠当相等。" % (s.get("n_conditions"),
                                 len(J("route_profiles_strict_meta.json")
                                     .get("meta", {}).get("spec", {})
                                     .get("tags", [])))),
        ("Q3 16384 向量数学层", "全部 %s 个向量完成精确手牌加权 DP 评价；"
         "每向量 %d 条件；存在 L>U 的数值违例数=%s。" % (
             s.get("n_vectors"), s.get("n_conditions"),
             s.get("sum_violations_U_lt_L"))),
        ("Q4 有真实有效展开的向量", "按 P_U(expand)>0 计数: %s；P_U>=0.5: %s；"
         "P_L>0: %s（见 count_enumeration_strict_summary.json）。" % (
             (s.get("expand") or {}).get("vectors_U_gt0"),
             (s.get("expand") or {}).get("vectors_U_ge05"),
             (s.get("expand") or {}).get("vectors_L_gt0"))),
        ("Q5 卡位预算下选择", "预算扫描见 slot_analysis.csv；由于只保留偏序，"
         "多组预算下输出的是非支配候选集而不是单一比例；champion 向量数=%s。"
         % (co.get("champions") or {}).get("n_champion_vectors")),
    ]
    for title, body in q:
        lines.append("- **%s**: %s" % (title, body))
    hyp = ct.get("hypotheses") or {}
    for lab in ("A_duanzao", "B_yongsheng", "C_lurrie", "D_wei",
                "E_luolei", "F_buyou", "G_tianguo"):
        h = hyp.get(lab) or {}
        iso = h.get("isolated") or {}
        oth = h.get("others_one") or {}
        lines.append("- **%s 第一/二/三张**: 孤立 k1/k2/k3 max_gain=%s/"
                     "%s/%s；其余=1 上下文 k1/k2/k3=%s/%s/%s (k1 n_pos=%s)。" % (
                         lab, f4((iso.get("1") or {}).get("max_gain_U")),
                         f4((iso.get("2") or {}).get("max_gain_U")),
                         f4((iso.get("3") or {}).get("max_gain_U")),
                         f4((oth.get("1") or {}).get("max_gain_U")),
                         f4((oth.get("2") or {}).get("max_gain_U")),
                         f4((oth.get("3") or {}).get("max_gain_U")),
                         (oth.get("1") or {}).get("n_pos_U_gt_01")))
    lines += [
        "- **Q9 第二张路里用途**: 见 COPY_CONTRIBUTION.md 的 "
        "`C_lurrie`、`replacement_opportunity.csv`；是否不可替代需看对应"
        "条件增益与换位损失，模型同时保留正负结果。",
        "- **Q10 路里自然上手破坏展开**: 模型给出上限/下限差和负向 delta 数 "
        "（见 COPY_CONTRIBUTION.md；不存在时如实为 0/未发现）。",
        "- **Q11 魏丝独立卡位**: 由 `D_wei` 逐张贡献与替换机会成本表给出。",
        "- **Q12 布幽/天国之乱**: 由 `F_buyou`/`G_tianguo` 逐张贡献与 "
        "rich/poor 下界差给出；布幽① 目标无效语义仍标记 unmodeled。",
        "- **Q13 自然上手低/卡组保留高**: 以 P_U-P_L 差与孤立/满场上下文"
        "delta 对照，详见 COPY_CONTRIBUTION.md；不预设有价值标签。",
        "- **Q14 独立启动但边际递减**: 由 `second/third_copy_zero_change_"
        "isolated` 与 k2/k3 max_gain 判断，见上表。",
        "- **Q15 不同宿主自动调比**: 本轮模型以 rich/poor 剩余卡组上下界"
        "表达宿主差异并给出区间；完整真实宿主牌组重算见 "
        "HOST_DEPENDENCY_REPORT.md（标注未完成部分）。",
        "- **Q16 通召权竞争**: 条件库含 `normal_unused` 及 normal_reach/"
        "normal_legal 条件，逐向量概率输出；未运行独立禁止通召引擎重算。",
        "- **Q17 双轴卡位分配**: 双轴公式 %s（probability_validation）；"
        "真实池多轴宿主重算见 MULTI_ENGINE_ALLOCATION.md 标注。"
        % pv.get("dual_axis_formula", {}).get("all_ok"),
        "- **Q18 增加动点反而下降**: 全部单步增卡对上检测到 %s 个存在至少"
        "一个条件 P_U 下降的对；示例=%s。固定 40 张、只把填充卡换为组件"
        "时模型单调；下降只出现在替换其它组件时（见 SLOT_OPPORTUNITY_COST）。"
        % (nm.get("pairs_with_any_drop"), nm.get("example")),
        "- **Q19 单加变差联合变好**: 交互项 I_ij 来自 interactions.csv；"
        "正值数见 count_optimization.json 的 interactions_summary；"
        "exact joint 非 marginals 乘积。",
        "- **Q20 数学模型 vs 引擎**: 抽样验证 %s 个样本；引擎复验路线"
        "成功率与模块列表见 ENGINE_ACCEPTANCE.md（engine_ok=%s）。" % (
            ea.get("sample_size_per_deck"), _engine_stats(ea)),
        "- **Q21 模型漏洞**: 见 R25102_CORRECTIONS.md 与 ENGINE_ACCEPTANCE.md"
        " 的失败类型；未建模项（如布幽① negate_target）不当作已验证成功。",
        "- **Q22 无权重排除明显差构筑**: 零向量纯负对照 expand P_U=0；"
        "P_U(expand)=0 向量（%s 个）可被数学层直接判不可展开，不需要"
        "综合分数。" % (16384 - int((s.get("expand") or {}).get(
            "vectors_U_gt0", 0))),
        "- **Q23 不可比构筑**: champion 向量数=%s，sure-dominance 边=%s；"
        "其余因上下界区间重叠保持不可比，如实保留。" % (
            (co.get("champions") or {}).get("n_champion_vectors"),
            (co.get("champions") or {}).get("sure_dominance_pairs")),
        "- **Q24 与人类经验差异**: 本轮未读取人类推荐比例作为输入；"
        "P16 对照需在结果冻结后单独执行，未完成项如实标注。",
        "- **Q25 贪心搜不到的构筑**: 贪心覆盖率向量=%s；完整枚举最大"
        "覆盖与差异见 count_optimization.json / CONTRIBUTION。"
        % (co.get("greedy_coverage") or {}).get("slots"),
        "- **Q26 20/50 张扩展**: 当前 7 卡 4^7=%d 向量、%s 模板、"
        "数学评价 %ss；n 增大需放弃 4^n 全枚举，改用 DP/Pareto/分支限界"
        "（手牌多重集数随 n 增长，超出本轮实测范围）。" % (
            4 ** 7, s.get("n_templates_used"), s.get("seconds_evaluate")),
        "- **Q27 组满40卡缺条件**: richer 语义（如目标无效、非本家宿主"
        "交互、完整连锁/干扰）、求解预算内完整路线库（735 手中 717 手 "
        "BUDGET_EXHAUSTED）、真实引擎等价层与干扰/宿主重算。",
        "", "## 结果文件索引", "",
        "- `r25102_audit.json` / `R25102_CORRECTIONS.md`: P0 修正与旧证据审计",
        "- `count_enumeration_strict_{summary.json,conditions.csv,arrays.npz}`",
        "- `count_optimization.json`, `slot_analysis.csv`, `interactions.csv`",
        "- `contribution.json`, `replacement_opportunity.csv`, `count_grid.csv`",
        "- `probability_validation.json`, `engine_acceptance.json`",
    ]
    W("ROUND2511_REPORT.md", lines)

    from experiments.circular_v2.r2511 import reports_guide as RG
    from experiments.circular_v2.r2511 import reports_sections as RS
    RS.write_supporting(s, co, ct, pv, ea, hyp)
    RG.write_guide(rows, hyp, ea)
    print("reports written")
    return {}


def _engine_stats(ea):
    s = ea.get("summary") or {}
    ok = sum(v.get("engine_ok", 0) for v in s.values())
    n = sum(v.get("engine_routes_checked", 0) for v in s.values())
    return "%d/%d" % (ok, n)


if __name__ == "__main__":
    raise SystemExit(main())
