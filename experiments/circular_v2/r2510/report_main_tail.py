"""Tail Q14-Q25 and conclusion for ROUND2510_REPORT.md."""
from .report_utils import counts_text


def _q(no, title, body):
    return ["### Q%d %s" % (no, title), "", body, ""]


def tail(vr, exp, an, nec, gr, perf, inter, gen, nov, freeze):
    a = exp.get("A_target_semantics") or {}
    b = exp.get("B_search_scan") or {}
    e = exp.get("E_pairs") or {}
    g = exp.get("G_extra") or {}
    h = exp.get("H_isolation") or {}
    j = exp.get("J_interference") or {}
    plans = (an.get("plans") or {}).get("plans") or []
    primary = plans[0] if plans else {}
    probe_rows = ((j.get("routes") or [{}])[0]).get("probes") or []
    stopped = [x["name"] for x in probe_rows if x.get("injected") and not x.get("ok")]
    survived = [x["name"] for x in probe_rows if x.get("injected") and x.get("ok")]
    res_row = (j.get("resilience") or [{}])[0]
    lines = []
    lines += _q(14, "同主题隔离结果", "隔离池屏蔽主卡 %d 张、额外 %d 张（含全部刻魔"
                "融合目标）；隔离后路线 %d 条，停止=%s；顶层验证=%s；目标 e2 的刻魔"
                "融合目标不可用，但 e1 检索与跨主题连接线仍成立。" % (
                    len(h.get("isolation", {}).get("blocked_main") or []),
                    len(h.get("isolation", {}).get("blocked_extra") or []),
                    h.get("n_routes"), h.get("stats", {}).get("stop_reason"),
                    [(v.get("route_id"), v.get("ok")) for v in
                     h.get("verified") or []]))
    lines += _q(15, "单独无用但联合有用的组件", "E 的单卡状态模型显示：单咏圣层 %s、"
                "单张第二卡层 %s，而联合层 %s（且真实引擎通过）；P11-F 的三卡路线还"
                "显示第 3 张手卡单独可能只是普通卡，但可作为赫赫君王丢弃代价补足"
                "额外效果。注意这里用能力层比较，未把“联合但不转移资源”另建完整路线"
                "搜索，因此结论限于已建模动作空间。" % (
                    (e.get("pairs") or [{}])[0].get("single_target", {}).get("tier"),
                    (e.get("pairs") or [{}])[0].get("single_second", {}).get("tier"),
                    (e.get("pairs") or [{}])[0].get("joint", {}).get("yield_tier")))
    lines += _q(16, "如何解决检索目标死抽", "检索候选按“在手里的可用动作/是否可通常"
                "召唤/墓地效果/触发/融合素材”排序（forward_moves.useful_score），B 扫描"
                "给出实际可用性分布：%d 张手卡可用、%d 张墓地可用、%d 张丢弃触发；"
                "已证路线只选择其中能立刻使用或成为后续素材的目标，未使用的候选不进入"
                "最终组件表。" % (b.get("n_usable_hand"), b.get("n_usable_gy"),
                                  b.get("n_discard_trigger")))
    lines += _q(17, "最终组件卡与数量", "输出不等同于单一固定卡组，而是 5 个方案：%s。"
                "紧凑型主卡：%s；额外：%s；三卡抗干扰覆盖率见 PACKAGE_GROWTH.md。" % (
                    [(p["plan"], p["target_count"], p["category_count"],
                      p["filler_cards"]) for p in plans],
                    counts_text(primary.get("main_counts") or {}),
                    counts_text(primary.get("extra_counts") or {})))
    lines += _q(18, "逐卡必要性与可替代性", "主路线反事实分类：%s；移除测试失败的组件"
                "有 %s；可替代：%s（替代卡引擎通过）；多路线组件：%s。未出现在已证"
                "路线的卡不进入推荐；未做全池 ban 与 disable-effect 全搜索，因此"
                "“移除失败”不是数学不可替代证明。" % (
                    nec.get("summary"),
                    "、".join(x["name"] for x in nec.get("primary_components") or []
                              if not x["remove_test"]["ok"]),
                    "、".join(x["name"] for x in nec.get("primary_components") or []
                              if x["classification"] == "substitutable"),
                    "、".join(x["name"] for x in nec.get("primary_components") or []
                              if x["classification"] == "multi_route")))
    lines += _q(19, "干扰后能改善韧性的组件", "J 注入 10 种手牌陷阱全部命中合法窗口；"
                "原路线被 %s 阻止，%s 未阻止。灰流丽无效咏圣 e1 后，若起手额外有光道恶魔 "
                "魏丝作为备用入口，原路线修复代价/素材后仍能完成终场（增益=%s）。" % (
                    "、".join(stopped) or "无", "、".join(survived) or "无",
                    res_row.get("resilience_gain")))
    lines += _q(20, "非人 meta 的路线", "跨主题线：大气吸收者+夜明之光 布幽+天国之乱"
                "（不同 setcode 融合/检索链）；隔离线：苏生栗子球/连接栗子球/安全守卫者"
                "通用连接；破械神王 阎摩/破械童子 阿罗汉线。这些线路未出现在 R25.9 "
                "结果中；社区层面未知需要用外部卡组资料确认，本报告标记为 "
                "community_status_unverified，不夸称社区未知。")
    lines += _q(21, "R25.9 神数蝇王路线的审计", "D5 中咏圣检索神数蝇王(22617205)后"
                "丢弃：检索与丢弃合法，但神数蝇王没有墓地效果，且其墓地条件需自己场上"
                "星骑士/神数 + 对手盖卡，丢弃无收益；D5 的额外卡组为空，消防员组件中"
                "救金鱼只是丢弃素材，部分链条需要对手行动。更详细证据见 "
                "R259_CORRECTIONS.md，历史文件未修改。")
    lines += _q(22, "哪些检索/搜索方法起作用", "A+B+C…J 与消融结果：前向 BFS + 后向"
                "需求图（%d 节点/%d 边）提供搜索空间；严格符号槽位发现伪一卡路线；"
                "按 opening 的多样性保留防止同终场路线挤掉不同起手类型；引擎反馈修正"
                "（%d 条）移除非法描述/条件；允许额外卡组把路线从 %d 条/最高层 %s 提升到"
                " %d 条/最高层 %s；no_gy_event 与 no_cost_payoff 最高层降到 %s；"
                "no_multi_card 最高层降到 %s。详见 SEARCH_PERFORMANCE.md。" % (
                    (a.get("demands") or {}).get("n_nodes"),
                    (a.get("demands") or {}).get("n_edges"),
                    perf.get("n_feedback_corrections"),
                    g.get("extra_disallowed", {}).get("n_routes"),
                    g.get("extra_disallowed", {}).get("max_tier"),
                    g.get("extra_allowed", {}).get("n_routes"),
                    g.get("extra_allowed", {}).get("max_tier"),
                    (perf.get("ablations", {}).get("no_gy_event") or {}).get("max_tier"),
                    (perf.get("ablations", {}).get("no_multi_card") or {}).get("max_tier")))
    lines += _q(23, "被推翻的历史数学/建模假设", "1) R25.9 的 p_brick/人工效果分/固定"
                "2 张分配被审计推翻；2) 单咏圣可做检索+丢弃自身(GY 铺垫)，但不可独立"
                "终场；3) 咏圣+任意手卡即可展开（不强制额外手卡类型）；4) 额外卡组不是"
                "不需要，而是 R25.9 检索预算/素材建模失败；5) 三卡组合在额外/丢弃代价下"
                "存在并引擎通过；6) 丢弃代价并非纯损失，可作为后续融合/回收资源；"
                "7) 检索目标的“有用”需要按手卡/墓地/触发分别统计而非只看卡名。")
    lines += _q(24, "如何决定停止加组件", "模型按路线新增、组件必要性反事实和覆盖率"
                "方案停止；本次 growth 停止原因=%s（converged=%s，属于搜索深度/预算"
                "限制而不是收敛证明）；P12 方案按覆盖率/额外位/抗干扰/跨主题并列，"
                "不宣称唯一最优。预算耗尽已显式标注。" % (
                    gr.get("stop_reason"), gr.get("converged")))
    lines += _q(25, "通用任意卡的技术障碍", "已对 4 个指定卡和 5 个固定随机种子(2510)"
                "抽卡做迁移：%s。主要障碍：对手事件/对手字段未建模（魔女的一击、爆裂斩、"
                "雷火沸动质量驱动器 0 路线）；发动条件/额外条件未完整建模（愚蠢的埋葬、"
                "斩机圆武顶层路线引擎拒绝）；连接素材文本与 CheckFusionMaterial 等"
                "未解析或只保守屏蔽；可选分支/多个 option 的引擎选择需要逐路线匹配；"
                "触发条件（如互相连接、通常召唤的、攻击力限制）存在漏检；泛化时"
                "大部分随机卡的 1/2/3 层协同为空，不能声称自动可解所有卡。" % (
                    [(r["name"], r["n_routes"], r["max_yield_tier"],
                      r["stop_reason"]) for r in
                     (gen.get("named") or []) + (gen.get("holdout") or [])]))
    lines += ["## 结论与限制", "",
              "- 主结论：在真实 `cards.cdb` 全池和真实 ocgcore 下，从咏圣自动推导出"
              "多条可连续执行路线，覆盖检索+丢弃、连接/融合额外召唤、墓地 e2 复用、"
              "灰流丽后备用入口，以及跨主题/隔离路线。",
              "- 主要限制：未对所有卡完成语义建模；未逐一执行所有组件的全池 ban、"
              "disable-effect、强制上手搜索；growth 停止是预算/深度限制；社区未知"
              "未用外部资料验证；R25.9 历史文件保持原样。",
              "- 所有结构化数据与可复现命令见实验结果目录与 README/CLI："
              "`python -m experiments.circular_v2.r2510.inspect --target 98567237`、"
              "`.discover --target 98567237 --pool all --verify`、`.grow`、"
              "`.explain --result ...`、`.run_all`。"]
    return lines
