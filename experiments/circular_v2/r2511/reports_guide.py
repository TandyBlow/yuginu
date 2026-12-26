"""Chinese build guide writer for R25.11."""
from experiments.circular_v2.r2511.reports_sections import W


def write_guide(rows, hyp, ea, W=W, f4=lambda x: "%.4f" % float(x) if x is not None else "na"):
    # ---------------- Chinese build guide ----------------
    guide = ["# 刻魔组件投入指南（自动推导版）", "",
             "说明: 本指南比例完全来自模型对 16384 向量的精确概率"
             "评价与真实引擎抽样；未用人工经验赋分。无单一“推荐比例”时"
             "保留非支配候选（多个答案）。", "",
             "| 构筑环境 | 锻冶师 | 咏圣 | 路里 | 魏丝 | 红泪 | 布幽 | "
             "天国之乱 | 额外组件 |", "|---|---|---|---|---|---|---|---|---|"]
    for name, v, sl, u, l in rows:
        cells = list(v.astype(int)) + ["固定5张"]
        guide.append("| %s | %s |" % (name, " | ".join(
            str(x) for x in cells)))
    guide += ["", "## 代表候选（程序自动非支配解摘要）", "",
              "下表列出 %d 个结构代表候选（避免强制单一答案；"
              "完整非支配集合见 count_optimization.json）。" % len(rows), ""]
    for name, v, sl, u, l in rows:
        guide += ["- **%s**: `%s`，slots=%d，P_U(expand)=%s，"
                  "P_L(expand)=%s" % (name, list(map(int, v)), sl, f4(u),
                                      f4(l))]
    guide += ["", "## 各卡单张增量速览（孤立 / 其余=1 上下文）", ""]
    for lab in ("A_duanzao", "B_yongsheng", "C_lurrie", "D_wei",
                "E_luolei", "F_buyou", "G_tianguo"):
        iso = (hyp.get(lab) or {}).get("isolated") or {}
        oth = (hyp.get(lab) or {}).get("others_one") or {}
        guide.append("- %s: 孤立 k1/k2/k3=%s/%s/%s；其余=1 k1/k2/k3=%s/%s/%s "
                     "(max_gain_U)" % (
                         lab,
                         f4((iso.get("1") or {}).get("max_gain_U")),
                         f4((iso.get("2") or {}).get("max_gain_U")),
                         f4((iso.get("3") or {}).get("max_gain_U")),
                         f4((oth.get("1") or {}).get("max_gain_U")),
                         f4((oth.get("2") or {}).get("max_gain_U")),
                         f4((oth.get("3") or {}).get("max_gain_U"))))
    guide += ["", "## 手牌实例说明", ""]
    ex_jobs = [j for j in (ea.get("jobs") or []) if j.get("engine")]
    for j in ex_jobs[:6]:
        guide.append("- 牌组 `%s` 起手 `%s`（组件计数 `%s`）：求解 status=%s，"
                     "路线存在=%s，引擎复验=%s（route zones ok=%s）。" % (
                         j.get("deck"), j.get("hand"), j.get("hvec"),
                         j.get("status"), j.get("has_expand"),
                         (j.get("engine") or {}).get("ok"),
                         (j.get("engine") or {}).get("zones_match")))
    guide += ["",
              "- 起手 5 张中某组件抽到 h 张、余下牌组有 x-h 张；模板只有"
              "在 r<=h 且 d<=x-h 时有效。1/2/3 张的差别来自：",
              "  - 1 张：上手概率 C(x,1)C(40-x,4)/C(40,5)；可启动但后续抽到"
              "同卡概率低；",
              "  - 2 张：抽到 1 张概率升高且仍有 1 张留卡组/手牌用于丢弃、"
              "触发或作为素材（d<=x-h 的剩余卡组条件）；重复上手可负担多"
              "次消耗/二次展示；",
              "  - 3 张：上手至少 1 张概率最高，但第二/三张的边际收益递减"
              "（见上表逐卡 k1/k2/k3）；手卡超量同卡不额外增加终场能力，"
              "仅增加重复上手时的动作冗余。",
              "- 未抽到组件（仅填充卡）时 expand=0；抽到并消耗后，若模板需要"
              "从卡组取用（检索/堆墓/融合素材/特召），还需 x-h>=d；替换掉某"
              "组件会同时改变上手与剩余牌组两侧概率（见 "
              "`replacement_opportunity.csv`）。",
              "- 注意: 本指南未完成人类推荐比例对照（冻结后另行执行）。", ""]
    W("FIENDSMITH_BUILD_GUIDE_ZH.md", guide)

