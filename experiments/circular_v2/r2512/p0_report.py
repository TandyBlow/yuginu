"""Markdown report writer for P0 validation corrections."""
from experiments.circular_v2.r2512 import paths as P

CAP_ZH = {
    "effective_terminal_any": "有效终场",
    "caesar_2mat": "凯撒两素材",
    "desirae_equip_seq": "震怒之日装备",
    "desirae_negate_two": "震怒之日无效两张",
    "rextremende_immune": "赫赫君王抗性",
}
LABEL_ZH = {
    "consistent_verified": "一致且已复验",
    "verification_gap_closed": "原验证缺口闭合",
    "model_search_gain": "新模型额外发现",
    "engine_rejected_route": "引擎拒绝（模型误报）",
    "route_not_stored_or_verified": "路线未存储/未复验",
    "route_mixed_not_verified": "仅部分路线复验",
    "old_model_false_positive": "旧模型误报",
    "proved_unreachable": "已证穷尽不可达",
    "search_budget_unknown": "搜索预算未知",
}


def _pct(x):
    return "%.2f%%" % (100.0 * float(x))


def write(agg):
    lines = []
    lines.append("# R25.11.2 跨投入向量验证修正报告（R25.12 P0）")
    lines.append("")
    lines.append("本报告对 R25.11.2 的六个代表向量做**逐向量独立重解与逐手牌引擎验证**。"
                 "旧流水线的 `P_verified` 只为每个手牌、每个 cap 保留"
                 "一条最短 evidence 路线（在 3,3,3,3 牌组下求解），"
                 "再用 `deck_used <= X-H` 粗略过滤；当同一手牌存在"
                 "多种资源需求路线时，较浅路线遮蔽了更适合低卡位向量"
                 "的路线（如需要第二张红泪而非第二张锻冶师的路线）。"
                 "本报告为每个向量构造合法 40 张实体牌组，对每种合法组件"
                 "手牌求解并保留资源需求非支配路线，逐条在真实 ocgcore 复验。")
    lines.append("")
    lines.append("## 1. 六个向量的覆盖对比")
    lines.append("")
    lines.append("| 向量 | 指标 | R25.11.2 模型 | R25.11.2 已复验 | "
                 "修正模型 | 修正已复验 | 变化 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for vkey, s in agg["summary"].items():
        for cap in ("effective_terminal_any", "caesar_2mat",
                    "desirae_equip_seq", "rextremende_immune"):
            c = s["caps"].get(cap) or {}
            om = c.get("grid_old_model", c.get("old_model", 0))
            ov = c.get("grid_old_verified", c.get("old_verified", 0))
            nm = c.get("model", 0)
            nv = c.get("verified", 0)
            lines.append(
                "| %s | %s | %s | %s | %s | %s | 模型%+.2f%% / 复验%+.2f%% |"
                % (vkey, CAP_ZH[cap], _pct(om), _pct(ov), _pct(nm),
                   _pct(nv), 100 * (nm - om), 100 * (nv - ov)))
    lines.append("")
    lines.append("## 2. 差异分类（按精确手牌概率质量加权）")
    lines.append("")
    caps = ("effective_terminal_any",)
    for cap in caps:
        lines.append("### %s" % CAP_ZH[cap])
        lines.append("")
        labels = sorted({lab for s in agg["summary"].values()
                         for lab in (s["labels"].get(cap) or {})})
        lines.append("| 向量 | " + " | ".join(LABEL_ZH.get(x, x)
                                              for x in labels) + " |")
        lines.append("|---|" + "---:|" * len(labels))
        for vkey, s in agg["summary"].items():
            row = s["labels"].get(cap) or {}
            lines.append("| %s | " % vkey + " | ".join(
                _pct(row.get(x, 0)) for x in labels) + " |")
        lines.append("")
    lines.append("## 3. 非支配资源需求路线示例")
    lines.append("")
    lines.append("同一手牌/同一终场存在不同实体需求时全部保留，"
                 "并分别进行引擎复验。下表列出修正后仍存在两种以上"
                 "有效终场需求模板的手牌（节选）。")
    lines.append("")
    lines.append("| 向量 | 手牌 | 权重 | 终场需求模板（起手 / 卡组 / 额外 / 通召） |")
    lines.append("|---|---|---:|---|")
    shown = 0
    for vkey, s in agg["summary"].items():
        for hk, h in s["hands"].items():
            if h.get("missing"):
                continue
            nd = [r for r in (h.get("nd_detail") or [])]
            if not nd:
                continue
            et = [r for r in nd if r.get("cap") == "effective_terminal_any"]
            decks = {str(r.get("deck_req")) for r in et}
            hands = {str(r.get("hand_req")) for r in et}
            if len(decks) < 2 and len(hands) < 2:
                continue
            desc = "; ".join(
                "%s/%s/%s/%s" % (r["hand_req"], r["deck_req"],
                                 r["extra_req"],
                                 "通召" if r.get("normal_used") else "保留通召")
                for r in et[:4])
            lines.append("| %s | %s | %.4f | %s |" % (
                vkey, hk, h["weight"], desc))
            shown += 1
            if shown >= 14:
                break
        if shown >= 14:
            break
    lines.append("")
    lines.append("## 4. 引擎复验与失败分类")
    lines.append("")
    et = agg.get("engine_totals") or {}
    lines.append("- 每条非支配代表路线均以该向量的合法 40 张牌组和"
                 "对应 5 张起手在真实 ocgcore 上重放，比较最终区域与模型状态。")
    lines.append("- 复验路线总数 %d，通过 %d，被引擎拒绝 %d（拒绝率 %.2f%%）。"
                 % (et.get("routes", 0), et.get("ok", 0),
                    et.get("rejected", 0),
                    100.0 * et.get("rejected", 0) /
                    max(1, et.get("routes", 0))))
    lines.append("- 手牌求解终态分布：%s。" % ", ".join(
        "%s=%d" % (k, v) for k, v in sorted(
            (agg.get("status_counts") or {}).items(), key=lambda kv: str(kv[0]))))
    rej = et.get("rejected_examples") or []
    if rej:
        lines.append("- 被拒绝路线示例：%s。" % "; ".join(
            "%s/%s %s attempts=%s" % (r["vector"], r["hand"],
                                      str(r.get("mismatch"))[:90],
                                      r.get("attempts"))
            for r in rej[:6]))
    else:
        lines.append("- 所有已复验路线均与模型终态一致；无真实引擎拒绝。")
    lines.append("- `engine_rejected_route` 表示模型有路线模板但真实引擎全部"
                 "拒绝（记录具体 mismatch）；`route_not_stored_or_verified` "
                 "表示受每手路线存储上限未复验，不能当作失败。")
    lines.append("- `proved_unreachable` 仅在虚拟求解器 `EXHAUSTED_COMPLETE` "
                 "且无模板可达该 cap 时计入；其余未知状态保留为 "
                 "`search_budget_unknown`。")
    lines.append("")
    lines.append("## 5. 结论（回答 Q1/Q2）")
    lines.append("")
    lines.append("- Q1 缺口来源：evidence 路线按最短深度唯一化（每手每 cap "
                 "一条），且只在 (3,3,3,3) 牌组上发现；该路线的 `deck_used` "
                 "常要求第二张锻冶师（A=2），在 A 只有 1 张的向量中不可行，"
                 "同时遮蔽了同手牌下需要第二张红泪（D=2 → deck A1+D1）"
                 "或从手牌直接使用第二张副本的合法路线。旧 `P_verified` "
                 "也未把同手牌的其它终场证据路线并入 `effective_terminal_any`。")
    lines.append("- Q2 1002/1112 的真实路线：修正求解会逐向量枚举，"
                 "把可用实体数量纳入求解器（而非事后过滤），并保留所有"
                 "非支配资源需求模板分别复验；详细路线与 mismatch 见 "
                 "`p0_validation_corrected.json` 与 `cache/p0/`。")
    P.write_text("R25112_VALIDATION_CORRECTED.md", "\n".join(lines) + "\n")
    return {"path": str(P.OUT / "R25112_VALIDATION_CORRECTED.md")}
