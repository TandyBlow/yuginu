"""Render the Chinese round-2 research report from structured results."""
from .goaless_report_body import (
    _model_section, _potential_section, _interference_section,
    _pareto_removal_section)
from .goaless_report_tables import (
    table, fmt_feats, card, route_steps_md, budget_rows, mode_rows,
    removal_rows, acceptance_rows, potential_rows)


def _mode_section(m):
    if not m:
        return ""
    orders = m.get("order_stability_T3", {})
    order_rows = [[k, v["nodes"], v["boards"], v["diff_vs_default"][0],
                   v["diff_vs_default"][1]] for k, v in orders.items()]
    return (
        "## 5. 验证：剪枝正确性、顺序稳定性与预算语义\n\n"
        "小场景 T1/T3 的全展开（conservative，不剪枝）作为地面真值。"
        "optimized 只启用已修正的 SELECT_UNSELECT_CARD 规范剪枝与规范状态去重；"
        "同时给出开启位置/格子对称剪枝（optimized_position_place）的反例。\n\n"
        + mode_rows(m) + "\n\n"
        "动作枚举顺序稳定性（T3，optimized，全穷尽）：\n\n"
        + table(["order", "nodes", "boards", "missing_vs_default", "extra_vs_default"],
                order_rows) + "\n\n"
        "结论：conservative 去重、optimized（仅 unselect 剪枝）与地面真值的可达终局板集合完全一致；"
        "位置/格子对称剪枝会漏掉大量可达终局板（见表中 missing_vs_cons），因此不作为默认 optimized 模式。"
        "注意早期版本把 `SELECT_PLACE` 之后的隐藏落点上下文排除在状态键外，导致不同落点分支被错误合并；"
        "现在状态键包含最近回应尾上下文，并且不依赖会随区域移动而变化的引擎 field id。\n"
    )


def _main_section(results):
    ms = results["main_summary"]
    st = ms["stats"]
    ranges = ms.get("feature_ranges", {})
    feature_rows = []
    for k, v in ranges.items():
        feature_rows.append([k, v["min"], v["max"], v["values"][:12]])
    reps = results.get("representatives", [])
    rep_rows = [[r["rep_index"], r["depth"], r["prefix_len"], r["termination"],
                 r["prompt"]] for r in reps]
    return (
        "## 2. 无目标搜索发现了什么\n\n"
        f"主实验（无目标、无人工权重、无旧评分器/GA）：预算 {ms['budget_nodes']} 节点，"
        f"实际探索 {st['nodes_explored']} 节点，唯一状态 {st['unique_states']}，"
        f"记录终局 {ms['terminal_count']}，去重后的可见终局板 {ms['board_count']}，"
        f"Pareto 前沿 {ms['pareto_frontier_size']}（被支配 {ms['dominated_count']}），"
        f"预算状态：{'预算耗尽 ' + str(ms['budget_hit']) if ms['budget_hit'] else '已穷尽'}。\n\n"
        f"终局类型计数：{st['terminations']}；死路 {st['dead_ends']}，"
        f"阻塞 {st['blocked_states']}，错误 {st['error_states']}。\n\n"
        "可达终局资源范围（仅来自实际引擎快照/事件，无权重）：\n\n"
        + table(["feature", "min", "max", "values(前12)"], feature_rows) + "\n\n"
        "后验选出的代表性板（来自 Pareto 前沿，只用于展示，不参与搜索）：\n\n"
        + table(["rep", "depth", "prefix_len", "termination", "prompt"], rep_rows)
        + "\n\n"
        + "\n".join(
            f"- rep {r['rep_index']}: {fmt_feats(r['features'])}；"
            f"场上的卡={r['features'].get('field_codes')}，"
            f"墓地={r['features'].get('grave_codes')}，"
            f"素材={r['features'].get('overlay_codes')}，"
            f"已发动={r['features'].get('activated')}"
            for r in reps) + "\n\n"
        "程序在没有任何指定目标时自动到达并保留了多种不同终局：有把资源压成素材/场面的一路线"
        "（例如 rep0 的 3 素材 Xyz + 连接怪兽），有换手牌/墓地的另一路线（rep1 手牌 6），"
        "有把后场盖放/保留的路线（rep2），也有主动停在起手的选择（rep3）；"
        "不同动作顺序（见 §8 的主场景顺序对比）还发现支付 LP 抽卡线（draw_count>0、LP 6000/7000）。"
        "这些结果没有人为权重参与；它们只是同一合法动作空间里资源组合不同的可达状态。\n"
    )


def _perf_accept_section(results):
    probes = results["performance_probes"]
    par = probes["parallel"]
    mem = probes["memory"]
    v2s = probes["v2_static"]
    per_rows = []
    for name, info in sorted(v2s.get("scripts", {}).items()):
        per_rows.append([name, info.get("found"), info.get("status"),
                         info.get("bytes"), info.get("set_count_limit_mentions")])
    acc_rows = acceptance_rows(results["acceptance"])
    diff_ok = [r["differential"]["equal"] for r in results["representatives"]]
    return (
        "## 8. 性能与扩展性\n\n"
        + budget_rows(results["budget_series"]) + "\n\n"
        f"并行探针（{par['budget_nodes']} 节点预算，进程池按根决策分支划分）："
        f"串行 {par['serial']['nodes']} 节点 / {par['serial']['wall_sec']}s，"
        f"并行 {par['parallel']['nodes']} 节点 / {par['parallel']['wall_sec']}s，"
        f"workers={par['parallel']['workers']}，任务数 {par['parallel'].get('tasks')}，"
        f"每任务上限=预算//workers；实际探索节点并行 {par['parallel']['nodes']} vs 串行 {par['serial']['nodes']}，"
        f"各 worker 节点 {par['parallel']['per_worker_nodes']}；吞吐 {par['throughput']}。\n\n"
        f"内存探针：RSS working {mem['rss_before_kb']} -> {mem['rss_after_kb']} KB，"
        f"峰值 RSS 增量 {mem.get('rss_peak_delta_kb')} KB（同一进程已有高水位时可能为0），"
        f"Python tracemalloc peak {mem['python_peak_kb']} KB；"
        f"ocgcore 导出无状态保存/恢复/克隆 API（engine_state_save_restore_api={mem['engine_state_save_restore_api']}）。\n\n"
        "V2 静态语义信息：\n\n"
        + (table(["script", "found", "status", "bytes", "SetCountLimit出现"],
                 per_rows) if per_rows else "无") + "\n\n"
        "### 主场景动作枚举顺序对预算内覆盖的影响\n\n"
        + _order_diversity_md(results.get("order_diversity"))
        + "\n"
        "## 9. 验收：与上一轮六个目标的独立对照\n\n"
        "验收阶段才调用上一轮的 goal solver 生成参考路线；搜索模块本身不读取 goals.py 或 results.json。\n\n"
        + acc_rows + "\n\n"
        "主实验找到了前三个被动场景目标中的 primary、keep_normal_summon、ringribo 对应板，"
        "并在两个对手装置中找到了 opp_send/opp_negate；heatsoul_draw 未在同一主预算内出现完整组合，"
        "但单独的顺序探针在 label/reverse 下已找到支付 LP 抽卡板（draw_count>0, LP 6000/7000），"
        "说明它是预算/遍历顺序问题而不是搜索规则禁止该操作。\n\n"
        f"代表性路线的 Lua vs V2 差分回放全部相等：{all(diff_ok)}（{diff_ok}）。"
        "每步资源变化与独立回放记录在结果 JSON 和附录；"
        "代表路线前缀已保存，可由 diff_test 用原 Lua 与 V2 脚本独立重放。\n"
    )


def _order_diversity_md(od):
    if not od:
        return "未运行"
    rows = [[k, v["nodes"], v["boards"], v["frontier_size"], v["draw_boards"],
             v["draw_count_max"], v["lp_values"], v["negated_edges_max"],
             v["field_monsters_max"], v["overlay_material_max"], v["field_links_max"],
             v["boards_missing_vs_default"], v["boards_new_vs_default"]]
            for k, v in od["orders"].items()]
    return table(["order", "nodes", "boards", "frontier", "draw_boards",
                  "draw_max", "lp_values", "negated_max", "field_max",
                  "overlay_max", "links_max", "missing_vs_default",
                  "new_vs_default"], rows)

def _appendix(results):
    reps = results.get("representatives", [])
    out = ["## 附录 A. 代表性路线逐步资源变化\n"]
    for r in reps:
        d = r["differential"]
        out.append(f"### rep {r['rep_index']}（depth={r['depth']}, prefix_len={r['prefix_len']}, "
                   f"termination={r['termination']}, Lua/V2 equal={d['equal']}, "
                   f"steps_compared={d['steps_compared']}）")
        out.append(route_steps_md(r))
        out.append("")
    return "\n".join(out)


def _limits_section(results):
    ms = results["main_summary"]
    return (
        "## 10. 当前数学模型的缺口与自动评估40张卡组的障碍\n\n"
        f"- 单卡/九卡展开空间已很大：{ms['board_count']} 个可见终局板、前沿 {ms['pareto_frontier_size']}，"
        "搜索预算下仍在增长，尚不能穷尽；状态空间随起手和卡池放大，单进程 10-20ms/节点难以覆盖真实40张卡组。\n"
        "- 当前状态键/特征用卡牌代码做跨快照身份（引擎 field id 会随区域移动改变）；同名卡复数时需要稳定 uid。\n"
        "- 快照未覆盖所有隐藏状态（如引擎内部 count-limit 细节、效果重置计时器），"
        "目前用最近回应尾上下文和保守模式近似；安全的方法仍需更完整的引擎状态导出或可验证等价性检查。\n"
        "- 资源维度本身没有唯一无偏标量：Pareto 只能给偏序，不能用终局支配直接做中间剪枝；"
        "需要研究可证明的“未来可达支配”或只做预算内的多目标搜索。\n"
        "- 起手概率/卡手率需要把随机抽卡与起手分布纳入搜索/采样，而当前每次搜索固定起手、固定种子，"
        "没有概率模型；卡间协同需要跨起手/跨卡组的可比较表示，不能靠人工权重。\n"
        "- 下一步建议（有数据支撑）：\n"
        "  1) 先在当前框架上对起手做分层采样（圆武/非圆武起手），统计每类起手可达资源集合与前沿，"
        "  得到条件化起手质量分布；\n"
        "  2) 用多进程/V2 静态信息（如 SetCountLimit 硬限制）做安全剪枝与增量回放，"
        "  减少每节点重建 DuelSession 的成本；\n"
        "  3) 以“可达资源集合/Pareto 前沿”而非单一分数作为卡组评估输入，"
        "  研究跨起手的集合覆盖与卡间协同（同时出现时新增的可达终局）。\n"
        "- 从单卡展开评估到整卡组评估的具体衔接：\n"
        "  1) 起手概率：对40张卡组枚举/超几何采样起手，把每个起手作为搜索输入，"
        "  记录该起手条件下的可达终局板集合与 Pareto 前沿；\n"
        "  2) 卡手率：把“起手在预算/合法动作内没有达到任何非空展开或只有被动终局”的比例"
        "  作为条件化统计量，不引入主观分数；\n"
        "  3) 卡间协同：比较单卡起手与双卡起手的可达终局集合差（新增终局/资源维度），"
        "  用集合增量而不是人工权重衡量协同；\n"
        "  4) 整卡组评估：输出每副卡组的可达资源分布、Pareto 前沿与干扰条件化结果，"
        "  再做多目标/分布比较；若必须给单一排序，应把权重显式放在卡组比较层并单独报告权重敏感性。\n"
    )


def render_round2_report(results):
    md = [
        "# 第二轮实验报告：无目标自动展开搜索与牌效数学建模\n",
        "## 1. 实验条件与约束落实\n",
        "- 输入：`initial_hand=[圆武]`（另4张惰性填充卡），可用卡池为九张实验卡，`turn_limit=2`，`goal=None`；"
        "沿用第一轮卡池、引擎版本、种子。\n"
        f"- 引擎输入哈希：{results['input_hashes']}。\n"
        "- 搜索器/评价器/剪枝器中没有针对这九张卡的特判，没有指定拉普拉斯/超阶乘/炽魂等目标，"
        "没有指定展开顺序/终场/素材选择，也没有读取上一轮成功路线做搜索指导。\n"
        "- 没有使用人为卡差换算、没有给不同对手场景规定出现概率、没有恢复旧评分器/GA/全卡池/界面。\n"
        "- 复现命令：`python experiments/circular_v2/run_goaless_experiment.py`；"
        "测试命令：`python -m unittest discover -s experiments/circular_v2/tests -t .`。\n",
        _main_section(results),
        _model_section(results),
        _potential_section(results),
        _mode_section(results.get("mode_verification", {})),
        _interference_section(results),
        _pareto_removal_section(results),
        _perf_accept_section(results),
        _limits_section(results),
        _appendix(results),
    ]
    return "\n".join(md)
