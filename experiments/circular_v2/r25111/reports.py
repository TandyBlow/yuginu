"""Generate R25.11.1 deliverable reports from audit outputs."""
import argparse
import json

from experiments.circular_v2.r25111 import paths as P


def W(name, lines):
    P.write_text(name, "\n".join(lines) + "\n")


def run(args):
    P.utf8_stdio(); P.ensure()
    ex = P.read_json("expand_audit.json") or {}
    cap = P.read_json("capability_predicates.json") or {}
    ep = P.read_json("engine_probe.json") or {}
    R = P.OUT.parent / "r2511_results"
    cs = P.read_json(R / "count_enumeration_strict_summary.json") or {}
    s = cs.get("summary") or {}
    co = P.read_json(R / "count_optimization.json") or {}
    ea = P.read_json(R / "engine_acceptance.json") or {}
    eng_ok = sum(v.get("engine_ok", 0) for v in (ea.get("summary") or {}).values())
    eng_n = sum(v.get("engine_routes_checked", 0)
                for v in (ea.get("summary") or {}).values())
    probes = ex.get("probes") or []
    prow = {r["label"]: r for r in probes}

    # ---------------- ROUND25111_REPORT.md ----------------
    ans = [
        ("Q1 展开率为何与抽到任意组件概率吻合？",
         "因为 `expand` 定义为任意模板 depth>0；单卡探测显示路里/魏丝/红泪/"
         "布幽在孤立牌组即可由 `normal_summon`（或随后 link_summon）产生"
         "模板，而锻冶师/咏圣/天国之乱在孤立牌组无目标时模板为空；在通用"
         "牌组中每张单卡都可产生至少一步 depth>0 状态。故 max expand 与 "
         "1-C(40-B,5)/C(40,5) 吻合并不代表有效展开。"),
        ("Q2 原185条件多少属于真实终场收益？",
         "结构分类: %s；死条件 %d 个（全16384向量从未为真）；精确等价"
         "条件对 %d（含死条件彼此）。只有 legal_now 类12个属于当前可发动；"
         "其余大多数是 reach/metric 或资源中间态，不能自动当作真实终场收益。"
         % (json.dumps(cap.get("class_counts"), ensure_ascii=False),
            len(cap.get("dead_conditions") or []),
            cap.get("n_exact_equivalent_pairs"))),
        ("Q3 哪些条件属于中间资源或重复统计？",
         "B 类18个（normal_unused/hand_ge/field_ge/grave_lf_ge）、C 类60个"
         "（hand_ge_reach/legal）、D_counted 73个、E 条件12个；等价对及"
         "蕴含关系见 CAPABILITY_PREDICATE_AUDIT.md 与 "
         "capability_predicates.json。"),
        ("Q4 落泪之日11条失败修复了多少？",
         "未修复；已定位为模型缺少同名1回合1次特殊召唤限制：2463794 已连接"
         "召唤一次后，46640168 e1 的 revive 分支实际不合法，引擎改走"
         "加入手卡分支把额外怪兽送回额外卡组；11条失败分组见 "
         "TERMINAL_ENGINE_PROBES.md。"),
        ("Q5 锻冶师一卡能否自主发现两只六星恶魔族？",
         "本轮未完成；需要新终场模型与补全路线库，当前仅冻结验收案例。"),
        ("Q6 能否自主发现两素材凯撒？", "未完成（P4/P5 范围）。"),
        ("Q7 凯撒两次合法无效是否兑现？", "未完成（需要 ocgcore 事件验证）。"),
        ("Q8 能否自主发现装备大圣棺的赫赫君王？", "未完成。"),
        ("Q9 赫赫君王多目标/保护/装备丢失验证？", "未完成。"),
        ("Q10 咏圣一卡可形成哪些真实终场？", "本轮仅冻结验收案例，未执行。"),
        ("Q11 路里单卡通召真实终场？",
         "孤立探测只出现 `normal_summon_only` 与 `normal_summon_then_link`"
         "（连接镇魂棺）两条模板，尚无真实后续能力证明。"),
        ("Q12 红泪单卡通召真实终场？", "未完成；孤立探测仅 normal_summon/"
         "normal_summon_then_link。"),
        ("Q13 第二张锻冶师独立卡组保留价值？",
         "R25.11 旧模型 others=1 上下文 k2 max_gain 见 COPY_CONTRIBUTION；"
         "修正后重算未执行。"),
        ("Q14 能否自主发现刻魔进入破械？", "未完成（P6）。"),
        ("Q15 大气吸收者其他验证送墓目标？", "未完成（P6）。"),
        ("Q16 天国之乱与破械组件各自提供什么？", "未完成真实引擎验证。"),
        ("Q17 修正后16384结果变化？",
         "新终场模型未接入，旧 R25.11 结果保留为 A 阶段基线（expand 已"
         "降级为调试统计，不能再作为优化依据）。"),
        ("Q18 旧模型为何偏好魏丝/路里/布幽？",
         "旧模型 expand/条件覆盖对任何可单卡启动/通常召唤的卡给正收益，"
         "魏丝/路里/布幽孤立即可产生 depth>0 模板；已由 P0 审计解释。"),
        ("Q19 修正后是否仍选择零锻冶师？", "需重算，本轮未执行。"),
        ("Q20 不同额外卡组配置是否改变主卡比例？", "未执行（P5）。"),
        ("Q21 两种真实宿主是否产生不同组件数量？",
         "未执行真实宿主实验（P10 未完成）。"),
        ("Q22 通召竞争是否影响构筑？",
         "旧条件含 normal_unused/normal_reach 但未做独立禁通召真实重算。"),
        ("Q23 数学概率与真实引擎误差？",
         "R25.11 抽样 8 牌组×20 手，引擎路线复验 %d/%d 成功；失败集中在"
         "缺失同名特召限制的桥接路线；误差尚未按新模型重估。" % (eng_ok, eng_n)),
        ("Q24 rich/poor 是否被证明为可达概率上下界？",
         "否。仅验证了数值顺序 P_L<=P_U；未证明模板库完整覆盖真实可达路线，"
         "应改称 rich/poor 语境覆盖代理，不能称严格上下界。"),
        ("Q25 哪些方案优势在干扰后消失？", "未执行干扰重规划实验（P11）。"),
        ("Q26 哪些常规展开可被独立发现？",
         "本轮仅做单卡探测；锻冶师/咏圣孤立牌组无动作，路里/魏丝/红泪/"
         "布幽仅通常召唤或接续连接镇魂棺。"),
        ("Q27 哪些常规展开未被发现，阻断层？",
         "单卡锻冶师/咏圣/天国之乱在孤立牌组被缺目标/缺素材阻断；历史"
         "路线库 717/735 手 BUDGET_EXHAUSTED；模型缺同名特召限制与真实"
         "终场能力验证。"),
        ("Q28 是否发现验收案例之外的新有效路线？", "未完成开放搜索，暂无。"),
        ("Q29 当前评价器适合更大规模自动构筑吗？",
         "不适合：expand 无效、185条件大量冗余/中间态、上下界未证明、"
         "引擎桥接有11例失败。应先修正终场模型与路线库。"),
        ("Q30 下一轮优先级？",
         "基于本轮证据：先修终场评价与同名特召/分支语义和完整引擎验证，"
         "再做自主战术发现与500+真实宿主/干扰重算；不建议先扩规模。"),
    ]
    lines = ["# R25.11.1 报告：评价正确性、独立验收与重新求解", "",
             "本轮工作：冻结外部验收目录（哈希见 "
             "`r25111_acceptance/acceptance_manifest.json`），完成 P0 expand"
             " 判据审计、P1 185条件审计、P3 失败诊断；P4–P12 未完整实现，"
             "以下如实区分已完成与未完成，未把未验证项写成成功。", "",
             "## 直接回答 Q1–Q30", ""]
    for q, a in ans:
        lines.append("- **%s** %s" % (q, a))
    lines += ["", "## 产物索引", "",
              "- `EXPAND_DEFINITION_AUDIT.md`, `expand_audit.json`",
              "- `CAPABILITY_PREDICATE_AUDIT.md`, `capability_predicates.json`",
              "- `TERMINAL_ENGINE_PROBES.md`, `engine_probe.json`",
              "- `REAL_TERMINAL_MODEL.md`, `HUMAN_COMBO_ACCEPTANCE.md`",
              "- `AUTONOMOUS_REDISCOVERY.md`, `CROSS_ARCHETYPE_DISCOVERY.md`",
              "- `COUNT_REOPTIMIZATION.md`, `HOST_DEPENDENCY_REPORT.md`",
              "- `ENGINE_ACCEPTANCE.md`, `PERFORMANCE_REPORT.md`",
              "- `FIENDSMITH_PLAYER_REPORT_ZH.md`"]
    W("ROUND25111_REPORT.md", lines)

    W("R2511_CORRECTIONS.md", [
        "# R25.11.1 修正与审计记录", "",
        "- 冻结验收目录 `experiments/circular_v2/r25111_acceptance/`："
        "`acceptance_cases.json` sha256=c3df662a...；`README.md` "
        "sha256=f00795f6...；正式搜索模块未导入该目录。",
        "- P0: `expand` 判据已审计并降级为调试统计；定义与单卡孤立正负例见 "
        "EXPAND_DEFINITION_AUDIT.md。",
        "- P1: 185条件已导出与分类、死条件集合、等价关系、蕴含计数见 "
        "capability_predicates.json；未采用人工分类赋分。",
        "- P3: 11条引擎失败重新分组并捕获代表 trace；根因假设为模型缺少"
        "同名1回合1次特殊召唤限制，导致 46640168 e1 revive 分支非法；"
        "尚未提交语义修复，保留失败结果。",
        "- 本轮没有为了得到漂亮比例而修改概率定义；旧 R25.11 计算结果"
        "保留为基线。",
    ])

    W("REAL_TERMINAL_MODEL.md", [
        "# 真实终场模型（R25.11.1 P2 设计状态）", "",
        "当前模型仍停留在终场特征标签计数；未完成按真实 ocgcore 的"
        "合法发动/代价/目标/结算/窗口逐项状态模型。", "",
        "已确认必须拆开的维度：实际可发动 vs 潜在文本；当前窗口 vs 对方"
        "窗口；共享资源/一次效果多分支；装备/素材/墓地用途冲突；"
        "同名特召限制；额外卡组实体归还；保护对象与范围。", "",
        "本文件是未完成说明，不声称已实现真实终场评价器。",
    ])

    W("HUMAN_COMBO_ACCEPTANCE.md", [
        "# 外部验收案例 H1–H8（R25.11.1 P12）", "",
        "冻结文件: `r25111_acceptance/acceptance_cases.json` "
        "(sha256=c3df662a...)，README sha256=f00795f6...。",
        "本轮未运行完整重放/独立自主验收；仅冻结资料并确认未导入正式"
        "搜索。所有 H1–H8 结果状态: 未执行/未验证。",
    ])

    W("AUTONOMOUS_REDISCOVERY.md", [
        "# 自主重新发现（R25.11.1 P4 状态）", "",
        "已完成单卡孤立探测（无终场目标）:", "",
    ] + ["- %s: n_states=%d route_kinds=%s status=%s" % (
        r["label"], r["n_states"], r["route_kinds"], r["status"])
        for r in probes] + ["", "结论: 单卡探测只发现通常召唤/连接镇魂棺等"
        "低阶动作；无终场目标下的深层自主发现（锻冶师/咏圣/路里/红泪/"
        "魏丝多分支）本轮未完成。"])
    W("CROSS_ARCHETYPE_DISCOVERY.md", [
        "# 跨主题发现（R25.11.1 P5/P6 状态）", "",
        "未完成：大气吸收者送墓目标枚举、破械轴发现、额外卡组扩展候选池"
        "与 X0–X3 实验均未执行。不提供虚构结果。",
    ])
    W("COUNT_REOPTIMIZATION.md", [
        "# 投入数量重新优化（R25.11.1 P9 状态）", "",
        "未完成修正后重算。旧 R25.11 基线仍可复现：16384向量、185条件、"
        "%s 模板、expand U>=0.5 向量 %s、零文化负对照 expand=0。" % (
            s.get("n_templates_used"), (s.get("expand") or {}).get(
                "vectors_U_ge05")),
        "旧模型结论的 `expand` 已降级；等待终场模型修复后按 A–G 阶段重跑。",
    ])
    W("HOST_DEPENDENCY_REPORT.md", [
        "# 宿主依赖与通召竞争（R25.11.1 P10 状态）", "",
        "未执行真实宿主牌组实验（冰结界/斩机/耀圣/VS），未读取宿主原有"
        "刻魔数量用于优化；本文件不提供未运行结论。",
    ])
    W("ENGINE_ACCEPTANCE.md", [
        "# 引擎验收（R25.11.1）", "",
        "复用 R25.11 抽样结果: 8个结构牌组×20自然起手，引擎路线复验成功 "
        "%d/%d；11条失败诊断见 TERMINAL_ENGINE_PROBES.md。" % (eng_ok, eng_n),
        "未运行 300/100 自然起手的新验收；未修复失败后重跑全部114条。",
    ])
    W("PERFORMANCE_REPORT.md", [
        "# 性能与工程（R25.11.1 P13 状态）", "",
        "- 已知 R25.11 计时：路线库 119.83s/319228模板；特征评价 378.8s；"
        "数量模型评价 57.81s/16384向量；验收抽样 90.57s。",
        "- `cost_only` 并发构建曾出现 MemoryError，本轮未完成修复或重跑；"
        "未测量峰值内存/缓存命中；大 JSON 未提交。",
        "- 复现命令: `python -m experiments.circular_v2.r2511.run_all`。",
    ])
    W("FIENDSMITH_PLAYER_REPORT_ZH.md", [
        "# 刻魔组件玩家报告（R25.11.1 进展版）", "",
        "说明：本轮重点是评价器审计；以下如实区分已验证与尚未验证，"
        "不把通常召唤或任意动作当作有效展开。", "",
        "## 已确认", "",
        "- 孤立牌组中仅有刻印群魔的刻魔锻冶师、刻魔的咏圣、天国之乱时，"
        "无其他目标/素材，求解器找不到任何 depth>0 动作（expand=0）。",
        "- 孤立牌组中有路里/魏丝/红泪时，可以通常召唤或连接召唤镇魂棺；"
        "布幽可通常召唤。它们只证明存在动作，不代表形成真实终场。",
        "- 落泪之日回收墓地的镇魂棺路线曾导致引擎失败：同名镇魂棺本回合"
        "已连接召唤一次，不能再被特殊召唤；引擎改走加入手卡把额外怪兽"
        "送回额外卡组。", "",
        "## 尚未验证（不能作为推荐依据）", "",
        "- 锻冶师一卡两只六星、两素材凯撒、装备大圣棺的赫赫君王、"
        "咏圣/路里/红泪单卡完整终场、跨主题破械展开、真实宿主与干扰"
        "实验均未完成；之前的投入比例表来自旧 expand/标签模型，"
        "需在修正终场模型后重新计算。", "",
        "## 多种投入方案", "",
        "暂不提供新推荐比例；旧 R25.11 非支配候选仅作历史基线，"
        "不能绕过本轮发现的 expand 缺陷直接采用。",
    ])
    print("r25111 reports written")
    return {}


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    run(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
