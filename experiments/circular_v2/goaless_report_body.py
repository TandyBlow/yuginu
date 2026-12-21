"""Body sections for the round-2 report."""
from .goaless_report_tables import table, potential_rows, removal_rows


def _model_section(results):
    return (
        "## 3. 牌效数学模型：从引擎状态变化定义资源\n\n"
        "模型不使用“墓地=0.5手牌”等人为换算。每个终局的资源由 `resource_model.py` 从"
        "扩展快照（区域、位置、素材、LP、通常召唤权、活动计数、限制、动态效果、手牌/墓地/除外/额外）"
        "和事件流（抽卡、支付LP、发动、无效、移动原因位、检索、堆墓、复活、素材附着/剥离、对手损失）计算。\n\n"
        "定义的比较方向（仅用于 Pareto，不做加权求和）：\n"
        "- 正向：手牌数、场上怪兽数、连接怪兽数、魔陷数、Xyz 素材数、通常召唤权可用、LP、"
        "被访问过的卡组/额外卡（实际离区）、对手手牌损失、对手场面损失、无效次数；\n"
        "- 负向：自限制数量。\n\n"
        "避免重复计数的做法：\n"
        "- 手牌→场上特殊召唤只是区域转移：手牌数下降与场上怪兽数上升分别记录，不把“特召”另算一张卡；\n"
        "- 卡组→墓地只是资源换位：用 `distinct_cards_accessed/moved` 记录实际被访问的卡，"
        "同一次移动不会同时算作抽卡与检索（事件类型区分 `reason`）；\n"
        "- Xyz：场上怪兽数减少、素材进入 `overlay_material_count`，素材仍单独列出身份；"
        "素材被剥离后从素材计数移出；\n"
        "- 支付代价 + 效果被无效：LP/代价事件与 `chain_negated/chain_disabled` 分开记录，"
        "不把被无效的效果记成已实现收益。\n\n"
        "边界与反例：同一“手牌+场上”数量可能有不同未来合法动作（例如保留通常召唤权、"
        "剩余可发动次数、连接箭头/怪兽区占用、墓地资源能否特召、自限制是否封死后续），"
        "因此资源计数只是必要条件而不是卡组强度的标量评分；同一张墓地卡在条件不满足时"
        "只是潜在资源而不是已实现收益。\n"
    )


def _potential_section(results):
    reps = results.get("representatives", [])
    detail = []
    for r in reps:
        p = r.get("potential") or {}
        detail.append(
            f"- rep {r['rep_index']}：继续搜索 {p.get('continuation_stats', {}).get('nodes_explored')} 节点，"
            f"到达 {p.get('future_terminal_count')} 个后续终局板、{p.get('future_board_classes')} 类；"
            f"可实际到达的区域转移：{p.get('transitions')}；新发动效果：{p.get('newly_activated')}；"
            f"预算命中：nodes={p.get('reached_max_nodes_budget')}, time={p.get('reached_time_budget')}。")
    return (
        "## 4. 潜在资源与实际收益\n\n"
        "潜在资源不靠人工估值，而是从代表终局出发继续做合法状态转移搜索（`potential.py`），"
        "只把真的能到达的未来板中的区域变化/发动记为潜在可兑现收益；"
        "条件无法满足或预算内不可达的卡不记为已获得。\n\n"
        + potential_rows(reps) + "\n\n"
        + "\n".join(detail) + "\n"
    )


def _interference_section(results):
    rows = []
    for name, item in results.get("interference", {}).items():
        s = item["summary"]
        it = s["interference"]
        setup = item["opponent_setup"]
        rows.append([name, s["stats"]["nodes_explored"], s["board_count"],
                     it["boards_with_opponent_hand_loss"],
                     it["boards_with_opponent_field_loss"],
                     it["boards_with_negated_effects"],
                     it["max_opponent_hand_lost"], it["max_opponent_field_lost"],
                     it["max_negated_effects"],
                     f"手牌{setup['opp_hand']} 怪兽{setup['opp_mzone']} 魔陷{setup['opp_szone']} "
                     f"policy={setup['opp_policy'].get('mode')}"])
    return (
        "## 6. 干扰效果的受控条件化结果\n\n"
        "不规定对手场景概率；下表是三个固定对手装置下的条件化可达结果：\n\n"
        + table(["setup", "nodes", "boards", "有对手手牌损失", "有对手场面损失",
                 "有无效", "max手牌损失", "max场面损失", "max无效", "对手装置"], rows)
        + "\n\n"
        "这些结果只说明在相应装置下哪些干扰能力实际出现、最多损失多少，"
        "不把不同装置混成一个期望值。\n"
    )


def _pareto_removal_section(results):
    ms = results["main_summary"]
    rem = results["removals"]
    base = rem["baseline"]["summary"]
    return (
        "## 7. Pareto 前沿与单卡移除实验\n\n"
        f"主实验可见终局板 {ms['board_count']} 个，Pareto 前沿 {ms['pareto_frontier_size']} 个，"
        f"被支配 {ms['dominated_count']} 个。前沿仍然偏大，因为资源维度多且存在互不支配的取舍"
        "（例如手牌数 vs 场面/素材、通常召唤权 vs 展开件、自限制数量）；"
        "终局板支配不能直接剪掉中间搜索状态，除非能证明中间状态的所有未来可达终局都被支配。\n\n"
        f"移除实验基线（预算 {rem['baseline']['budget_nodes']}）："
        f"boards={base['board_count']}, frontier={base['pareto_frontier_size']}, "
        f"interference={base['interference']}。\n\n"
        + removal_rows(rem) + "\n\n"
        "解释：\n"
        "- 圆武（CIRC）位于初始手牌，移除它相当于起手不再是“圆武+4填充”，"
        "初始手牌全是填充卡，主卡组仍保留其余实验卡；这是起手条件改变，不是普通主卡组替换；\n"
        "- 西格玛/径武/超阶乘原本在主卡组，移除后用填充卡补齐到40张；"
        "达朗贝尔/飞溅/炽魂/栗仔球/拉普拉斯在额外卡组，移除后额外卡组少一张；\n"
        "- 贡献不压缩成单一标量，而是多维：可达终局板数、Pareto 前沿、各资源方向的最大值、"
        "对手损失/无效的上界、以及相对基线丢失/新增的战术签名数。\n"
        "- 注意这是等预算 DFS 对照：基线在 300 节点内未到达使用飞溅/炽魂的路线，"
        "所以这两张卡的“丢失战术=0”只表示该预算下可观测贡献为零，不代表整个卡组中无贡献；"
        "例如圆武移除后终局板暴跌到 3 且场面为 0，西格玛移除后丢失 11 个战术签名，"
        "超阶乘移除丢失 10 个战术签名并改变可达组合，而径武/达朗贝尔/栗仔球移除后虽然节点预算耗尽但仍有大量新的分支形状。\n"
    )


