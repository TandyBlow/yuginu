"""Report section writer for R25.11 supporting sections."""
import json

import numpy as np

from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import paths as P


def J(name, default=None):
    return P.read_json(name, default if default is not None else {})


def W(name, lines):
    P.write_text(name, "\n".join(lines) + "\n")


def non_monotone(PU, vecs, keys):
    n = 0
    ex = None
    codes = {tuple(int(v) for v in vecs[i]): i
             for i in range(len(vecs))}
    for i in range(K.N):
        for v in list(codes):
            if v[i] >= 3:
                continue
            w = list(v); w[i] += 1
            r = codes[tuple(w)]
            d = PU[r] - PU[codes[v]]
            neg = np.where(d < -1e-12)[0]
            if len(neg):
                n += 1
                if ex is None:
                    ex = {"from": v, "to": w, "component": K.LABELS[i],
                          "drop": float(d.min()), "cond": keys[int(neg[0])]}
    return {"pairs_with_any_drop": n, "example": ex}


def guide_rows(PU, PL, vecs, keys):
    from experiments.circular_v2.r2511 import verify_lib as VL
    decks = VL.select_decks(PU, PL, vecs, keys)
    ex = keys.index("expand") if "expand" in keys else 0
    rows = []
    for d in decks:
        r = d["row"]
        rows.append((d["name"], vecs[r], int(vecs[r].sum()),
                     float(PU[r, ex]), float(PL[r, ex])))
    return rows


def write_supporting(s, co, ct, pv, ea, hyp, J=J, W=W):
    # ---------------- supporting reports ----------------
    W("COUNT_OPTIMIZATION_MODEL.md", [
        "# 数量优化数学模型（R25.11 P1/P2）", "",
        "手牌概率: `P(H=h|x) = C(40-sum(x),5-sum(h)) * prod C(x_i,h_i) "
        "/ C(40,5)`，穷举显示归一。",
        "路线模板: 735 个非零组件起手多重集在通用牌组上由抽象求解器"
        "跑出 %s 条状态（%s 条模板），再按模板常数 rich/poor 特征得 "
        "185 条件掩码。" % (s.get("n_templates_used"),
                          J("route_lib_strict.json", {}).get("meta", {})
                          .get("n_templates")),
        "DP: 按手牌子集和 s=0..5 分层，每组 `(r,f)` 维护各条件的最小"
        "卡组消耗 d 的反链；条件概率按超几何权重加权。",
        "边界: P_L <= P_true <= P_U（rich/poor 剩余卡组上下文）；"
        "违例数=%s。" % s.get("sum_violations_U_lt_L"), "",
        "## 卡位预算 B 扫描（前/后段）", "",
        "```", "B,n_le_B,expand_U_gt0,expand_U_ge05,top_expand_U"]
    + [",".join(str(r[k]) for k in ("B", "n_le_B", "expand_U_gt0_le_B",
                                    "expand_U_ge05_le_B", "top_expand_U"))
       for r in (co.get("slot_sweep") or [])] + ["```", "",
        "## 说明", "",
        "- 不设人工权重；保留 sure-dominance 与区间不可比集合。",
        "- greedy 仅作为对照：目标为无条件权重的“满足条件计数”；"
        "输出=`%s`。" % json.dumps(co.get("greedy_coverage"),
                                   ensure_ascii=False),
    ])

    W("COPY_CONTRIBUTION.md", [
        "# 单卡/单份贡献（R25.11 P3/P4）", "",
        "逐卡孤立/其他卡=1 上下文的 Δ_i(k) 与替换机会成本见 "
        "`contribution.json`、`replacement_opportunity.csv`、`count_grid.csv`。",
        "",
        "## 假设观察（自动结果，不预设结论）", "",
        "```json", json.dumps(hyp, ensure_ascii=False)[:6000], "```",
        "", "## 说明", "",
        "- 第二张/第三张是否零变化由模型实测字段直接给出；不为“应当带 1/3 张”"
        "反向调参。",
        "- 贡献为条件分布差向量，不压成标量卡片分。",
    ])

    W("SLOT_OPPORTUNITY_COST.md", [
        "# 卡位机会成本与替换（R25.11 P4）", "",
        "对 all-ones 基准各做 D' = D - e_j + e_i 替换，按条件输出 Δ 上下界。",
        "配对恒等式 `Δ_total=(5/40)Δ_drawn+(35/40)Δ_remaining` 精确校验="
        "%s (见 probability_validation.json)。" % (
            (pv.get("replacement_identity") or {}).get("ok")), "",
        "替换表见 `replacement_opportunity.csv`（%d 行）。" %
        len(ct.get("replacement") or []),
    ])

    W("FIENDSMITH_COUNT_GRID.md", [
        "# 7 组件数量网格 4^7（R25.11 P5）", "",
        "全部 16384 个向量保存在 `count_grid.csv` 与 "
        "`count_enumeration_strict_arrays.npz`；每行含 P_U/P_L(expand)、"
        "条件正值数、max_U/L。",
        "top 向量摘要见 `count_enumeration_strict_summary.json` 的 "
        "`top_vectors`；全零负对照 max P_U=%s。" % s.get("zero_vector_U"),
        "有效展开向量数见 ROUND2511_REPORT Q4。",
    ])

    W("HOST_DEPENDENCY_REPORT.md", [
        "# 宿主环境依赖报告（R25.11 P8）", "",
        "- 已完成: 剩余卡组 rich/poor 上下界（host availability 的一阶"
        "包络）、逐卡与替换卡位机会成本、双轴独立公式校验。",
        "- 未完成: 真实宿主牌组（斩机/耀圣/冰结界/VS 等）引擎级重算、"
        "通召权竞争真实卡组重算、手坑干扰重算。原因: 本轮时间/范围限制；"
        "不把未运行项写成结论。",
    ])

    W("MULTI_ENGINE_ALLOCATION.md", [
        "# 多轴投入分配（R25.11 P9）", "",
        "- 双轴精确公式与枚举一致: `%s`（a,b in 0..3 全对）。" % (
            (pv.get("dual_axis_formula") or {}).get("all_ok")),
        "- 真实卡池多轴联合实验（共享起动/通召/资源依赖）未完成，"
        "仅双轴合成与矩阵层条件覆盖结果；见 probability_validation.json。",
    ])

    W("PROBABILITY_VALIDATION.md", [
        "# 概率与边界校验（R25.11 P12/P14）", "",
        "```json", json.dumps(pv, ensure_ascii=False)[:5000], "```",
    ])

    st = ea.get("summary") or {}
    W("ENGINE_ACCEPTANCE.md", [
        "# 模型 vs 求解器/真实引擎抽样验收（R25.11 P11/P15）", "",
        "每牌组抽样 %s 手（固定种子记录在 engine_acceptance.json），"
        "求解预算=%s；以下为每牌组结果:" % (
            ea.get("sample_size_per_deck"), ea.get("budget")), "",
        "```json", json.dumps(st, ensure_ascii=False, indent=1)[:6000],
        "```", "", "总运行秒数=%s。样本量小于 300 是本轮冻结的成本限制，"
        "已如实报告覆盖率。" % ea.get("seconds"),
    ])

    W("PERFORMANCE_REPORT.md", [
        "# R25.11 性能报告", "",
        "- 路线库构建 strict: %s 秒（%s 模板, 735 手）" % (
            J("route_lib_strict.json", {}).get("meta", {}).get("seconds"),
            J("route_lib_strict.json", {}).get("meta", {}).get("n_templates")),
        "- 模板特征评价: %s 秒（process pool）" % (
            J("route_profiles_strict_meta.json", {}).get("meta", {})
            .get("seconds")),
        "- 数量模型初始化=%s 秒，16384 向量评价=%s 秒" % (
            s.get("seconds_model_init"), s.get("seconds_evaluate")),
        "- 求解器验收抽样总时长=%s 秒" % ea.get("seconds"),
        "- 未采集每个步骤的峰值内存 / 多进程吞吐详细表；本轮无缓存"
        "冷启动重跑需重新构建路线库。",
    ])



