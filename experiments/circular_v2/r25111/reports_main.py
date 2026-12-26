"""Generate R25.11.1 main report."""
import json
from experiments.circular_v2.r25111.reports_lib import W, J, _ok_rows, _accept_stats


def main_part():
    ex = J("expand_audit.json") or {}
    cap = J("capability_predicates.json") or {}
    disc = J("discovery_results.json") or {}
    probes = J("terminal_probes.json") or {}
    reopt = J("count_reopt_old_arrays.json") or {}
    cross = J("cross_archetype_targets.json") or {}
    base = J("../r2511_results/engine_acceptance.json") or {}
    after = J("engine_acceptance_after.json") or {}
    bok, bn, bs = _accept_stats(base)
    aok, an, asec = _accept_stats(after)
    goals = disc.get("goals") or []
    singles = disc.get("singles") or []
    gmap = {g["label"]: g for g in goals}
    ca = probes.get("caesar") or {}
    eq = probes.get("equip") or {}
    cok = bool(ca.get("ok"))
    eok = bool(eq.get("ok"))
    cats = cap.get("class_counts") or {}
    dead = len(cap.get("dead_conditions") or [])
    seq = cap.get("n_exact_equivalent_pairs", len(cap.get("exact_equivalent_pairs") or []))
    stages = reopt.get("stages") or {}
    topA = ((stages.get("A_old_185") or {}).get("top") or [{}])[0]
    topC = ((stages.get("C2_capability_no_resource") or {}).get("top")
            or [{}])[0]
    c2 = reopt.get("C2_best_by_copy_count") or {}
    reopt_line = json.dumps(
        {k: {kk: vv for kk, vv in (v or {}).items()
             if kk in ("0", "3")} for k, v in c2.items()},
        ensure_ascii=False)
    ex_line = "; ".join(
        "%s=%s" % (r["label"], r["n_states"])
        for r in (ex.get("probes") or []))
    plan = [
        "## 已完成的核心工作",
        "- P0: expand 判据审计（`EXPAND_DEFINITION_AUDIT.md`）; 孤立探测: %s。"
        % ex_line,
        "- P1: 185条件结构审计（`CAPABILITY_PREDICATE_AUDIT.md`）: %s; "
        "死条件 %d; 精确等价条件对 %d。" % (
            json.dumps(cats, ensure_ascii=False), dead, seq),
        "- P2/P3/P12: 修复引擎回放语义（同名1回合1次特召、分支意图、额外怪兽"
        "回额外卡组、装备状态、超量素材/取除、连锁窗口效果/容量），基线失败"
        " 11 条，重跑复验 %d/%d 成功（%ss，基线 %ss）。" % (
            aok, an, asec, bs),
        "- P4/P12: 自主求解器目标发现（`discovery_results.json`，%.2fs）: %s"
        % (disc.get("seconds", 0), _ok_rows(goals)),
        "- 单卡探测与正常/禁通召对比（共 %d 项）: 锻冶师/咏圣有解，路里/魏丝/"
        "红泪通常召唤可启动但禁通召=0；见 `AUTONOMOUS_REDISCOVERY.md`。"
        % len(singles),
        "- P2 引擎探针: 凯撒两素材可无效两次、第三次因素材为0不再被提供；"
        "装备大圣棺时对方效果遮蒙者不能以赫赫君王为对象，破坏装备后可以被"
        "取为对象（caesar_ok=%s, equip_ok=%s；详见 `TERMINAL_ENGINE_PROBES.md`）。"
        % (cok, eok),
        "- P6: 大气吸收者送墓目标枚举 %s 个恶魔族候选，%s 有墓地触发动作，"
        "%s 与送墓效果兼容，%s 带已分类标签（`cross_archetype_targets.json`）。"
        % (cross.get("n_deck_fiends_matching"),
           cross.get("n_with_grave_trigger_action"),
           cross.get("n_compatible_on_deck_effect_send"),
           cross.get("n_compatible_with_classified_tags")),
        "- P9 局部重估（旧 16384 数组后处理，非新路线库重枚举）: A_old top=%s;"
        " C2 top=%s; C2 0/3 对比=%s（`count_reopt_old_arrays.json`）。"
        % (topA.get("vec"), topC.get("vec"), reopt_line),
    ]
    qa = [
        ("Q1 expand 率为何接近抽到组件概率？",
         "expand 定义为模板 depth>0（任意动作）；孤立牌组探测 %s；通用牌组中"
         "任意可动作单卡都满足，故 max expand 与至少抽到1张可动作组件概率"
         "一致，不代表有效展开。" % ex_line),
        ("Q2 185条件多少属于真实终场收益？",
         "结构分类 %s；死条件 %d 个；只有 D_legal_now 12 个是当前可发动能力，"
         "E_conditional 12 个为条件能力；B/C/D_counted 共151个是中间资源或"
         "计数/依赖指标，不能直接算作终场收益。" % (
             json.dumps(cats, ensure_ascii=False), dead)),
        ("Q3 哪些是中间/重复统计？",
         "B_intermediate_resource=18、C_realized_resource_dep=60、"
         "D_counted_metric=73、G=8；精确等价对 %d；dead %d；明细在 "
         "`capability_predicates.json`。" % (seq, dead)),
        ("Q4 落泪之日 11 条失败修复多少？",
         "11/11 修复相关根因：模型缺少同名1回合1次特殊召唤（SetSPSummonOnce）"
         "与 SELECT_OPTION 分支意图/额外怪兽回额外卡组语义。重跑 160 job 的"
         "引擎复验由 %d/%d 变为 %d/%d。" % (bok, bn, aok, an)),
        ("Q5 锻冶师一卡能否自主发现两只六星恶魔族？",
         "能。%s。" % _ok_rows([gmap["H1_eng_2lvl6"]]
                              if "H1_eng_2lvl6" in gmap else [])),
        ("Q6 能否自主发现两素材凯撒？",
         "能。%s，终场凯撒带 xyz_mats=[28143384,46640168]。" % _ok_rows(
             [gmap["H2_eng_caesar"]] if "H2_eng_caesar" in gmap else [])),
        ("Q7 凯撒两次合法无效是否兑现？",
         "真实 ocgcore 探针: attempt1/2 凯撒效果被提供并 chain_negated，"
         "素材余量 2→1→0；attempt3 凯撒不再被提供，Monster Reborn 正常结算"
         "（见 `terminal_probes.json`）。"),
        ("Q8 赫赫君王装备大圣棺能否发现？",
         "能。%s；但本地 cards.cdb/Lua 的 11464648 没有“同时无效两张表侧卡”"
         "效果，该子项与外部描述冲突，记录于 HUMAN_COMBO_ACCEPTANCE.md。" %
         _ok_rows([gmap["H3_eng_desirae_equip"]]
                  if "H3_eng_desirae_equip" in gmap else [])),
        ("Q9 多目标/保护/装备丢失验证？",
         "装备保护与丢失已由真实引擎验证: 有装备时 Veiler 目标列表不含 "
         "11464648，MST 破坏装备后目标列表含 11464648；多目标无效因本地卡"
         "数据冲突未验证。"),
        ("Q10 咏圣一卡可形成哪些真实终场？",
         "单卡自主发现（%s）及 H4 装备线（%s）均引擎验证；含 46640168 "
         "to_hand 分支后通召红泪的变体。" % (
             "see AUTONOMOUS_REDISCOVERY.md", _ok_rows(
                 [gmap["H4_tract_desirae_equip"]]
                 if "H4_tract_desirae_equip" in gmap else []))),
        ("Q11 路里单卡通召真实终场？",
         "路里单独：通召允许时达到 大气吸收者+大圣棺并引擎验证；禁通召时"
         "EXHAUSTED_COMPLETE 0 路线。目标 赫赫君王+装备 H5 未达到（0 状态）。"),
        ("Q12 红泪单卡通召真实终场？",
         "通召允许时可达 镇魂棺（value:followup 等，引擎验证）；禁通召 0 "
         "路线。目标 红泪→凯撒达到 6 状态并验证；红泪→赫赫君王+装备 0 状态。"),
        ("Q13 第二张锻冶师独立卡组保留价值？",
         "未完成本轮重算；旧模型上下文贡献见 COPY_CONTRIBUTION，但基于旧"
         "expand/标签模型，不应当作新模型结论。"),
        ("Q14 能否自主发现刻魔进入破械？",
         "能（牌组内加入破械3张主卡+阎摩后）: %s；终场 阎摩/破械相关后续。"
         % _ok_rows([gmap["H7_tract_unchained"]]
                    if "H7_tract_unchained" in gmap else [])),
        ("Q15 大气吸收者其他验证送墓目标？",
         "%s 个符合筛选，%s 有墓地触发，%s 兼容送墓；已分类 %s 个，"
         "例见 `cross_archetype_targets.json`。" % (
             cross.get("n_deck_fiends_matching"),
             cross.get("n_with_grave_trigger_action"),
             cross.get("n_compatible_on_deck_effect_send"),
             cross.get("n_compatible_with_classified_tags"))),
        ("Q16 天国之乱与破械组件各自提供什么？",
         "本轮只得到 H7 顶层路线（大气吸收者送布幽→连接阎摩）及候选枚举；"
         "未逐项完成“天国之乱 vs 破械组件”的对照消融。"),
        ("Q17 修正后 16384 结果变化？",
         "未用新模型重跑 16384 路线库；只做旧数组后处理（A/B/C/C2），"
         "top 向量仍受旧 expand/陈旧条件支配，不能当作修正后的新结论。"),
        ("Q18 旧模型为何偏好魏丝/路里/布幽？",
         "旧 expand 只要 depth>0；孤立探测显示路里/魏丝/红泪能 normal_summon "
         "或 normal_summon_then_link，布幽仅 normal_summon；锻冶师/咏圣/"
         "天国之乱孤立为0。因此旧模型把“可动作”当作展开收益。"),
        ("Q19 修正后是否仍选择零锻冶师？",
         "尚不能回答：需用新终场模型重建路线库/条件重算 16384；旧数组上 "
         "C2 能力子集仅能说明 duanzao=0 时最佳 .9193 低于 all-3 .96。"),
        ("Q20 不同额外卡组配置是否改变主卡比例？",
         "未执行 X0–X3 完整槽位竞争；已发现的新终场步骤使用了旧固定额外"
         "中不存在的 11464648 与 79559912，说明额外配置会解锁不同终场。"),
        ("Q21 两种真实宿主是否产生不同组件数量？",
         "未执行（P10 宿主实验未完成）；不能从现有数据给出宿主差异结论。"),
        ("Q22 通召竞争是否影响构筑？",
         "未做宿主级重算；单卡对照显示路里/魏丝/红泪禁通召均为 0 路线，"
         "红泪线使用通召且咏圣线存在 to_hand 后通召的分支。"),
        ("Q23 数学概率与真实引擎误差？",
         "基线引擎复验 %d/%d 失败 11；修复后 %d/%d 成功（%ss）。旧模型中"
         "抽样 solver expand 率与模型 U 有偏差（如 random_a 1.0 vs 0.742），"
         "该量已被降级为过程指标。" % (bok, bn, aok, an, asec)),
        ("Q24 rich/poor 是否被证明为可达概率上下界？",
         "未被证明。P_L/P_U 只是模板库上下文覆盖代理；模板库缺路线/深度截断/"
         "预算耗尽/额外目标缺失/语义误建模均可破坏单调性；本轮未做穷举玩具池"
         "或“模型判不可能但引擎找到”的反例搜索。"),
        ("Q25 哪些方案优势在干扰后消失？",
         "未执行 9 种手坑的完整干扰后重规划实验（P11）；只做了装备保护与"
         "素材消耗的定向引擎探针。"),
        ("Q26 哪些常规展开可被独立发现？",
         "已发现并引擎验证: H1 锻冶师→两只六星、H2 锻冶师→两素材凯撒、"
         "H3 锻冶师→装备大圣棺赫赫君王、H4 咏圣→装备赫赫君王、"
         "H6 红泪→凯撒、H7 咏圣→破械。"),
        ("Q27 哪些未被发现，阻断层？",
         "H5 路里→赫赫君王装备与 H6 红泪→赫赫君王装备在给定资源/预算内"
         "goal_met=false（状态仍 DEPTH_BOUNDED，非证明不可能）；H3 的"
         "“同时无效两张”被本地卡文本否定。"),
        ("Q28 是否发现验收案例之外的新有效路线？",
         "是：H4 的 46640168 to_hand→通召红泪→大圣棺融合线、H1 的装备"
         "落泪之日终场、H7 的 大气吸收者送布幽→阎摩线均为程序求解并引擎验证；"
         "另有 %s 个破械/恶魔墓地候选。" % cross.get(
             "n_compatible_with_classified_tags")),
        ("Q29 当前评价器适合更大规模自动构筑吗？",
         "还不适合：新终场模型尚未回灌 16384 路线库与条件枚举；宿主、干扰、"
         "额外槽位、300 手抽样与内存优化未完成；旧 expand 与旧条件不能继续"
         "作为优化目标。"),
        ("Q30 下一轮优先级？",
         "1) 用新终场模型/路线语义重编译路线库并重跑 16384 与 500+ 自然手；"
         "2) 补全 P5 额外槽位 X0–X3 与 P10 真实宿主通召竞争；3) P11 干扰后"
         "重规划；4) 再做性能内存优化（避免未修正评价器上的规模扩张）。"),
    ]
    lines = ["# R25.11.1 报告：评价正确性、独立验收与重新求解", ""]
    lines += plan
    lines += ["", "## 未完成项（如实记录）",
              "- P5 X0–X3 额外槽位对照、P7 完整支配关系、P8 上下界证明与反例",
              "- P9 新路线库 16384 阶段 A–G 全量重估、P10 真实宿主实验",
              "- P11 九种干扰的完整重规划实验、P13 内存/性能重构与 300 手验收",
              "- P12 H8 扰动矩阵未执行；H3 多目标无效与本地数据冲突。", "",
              "## 直接回答 Q1–Q30", ""]
    for q, a in qa:
        lines.append("- **%s** %s" % (q, a))
    lines += ["", "## 产物", "JSON: expand_audit, capability_predicates, "
              "discovery_results, cross_archetype_targets, "
              "count_reopt_old_arrays, terminal_probes, "
              "engine_acceptance_after; 报告见同目录 14 个 Markdown。", ""]
    W("ROUND25111_REPORT.md", lines)
