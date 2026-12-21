"""Render Chinese Markdown report from experiment results."""
from .card_data import NINE_NAMES
from .report_notes import (REMOVAL_NOTES, LIMITATIONS_MD, EMPIRICAL_MD,
                           SEARCH_MD, ADVICE_MD, RESOURCE_MD, SUFFICIENCY_MD,
                           MECHANICS_MD)
from .report_format import (card_name as _c, field as _field,
                            event_label as _event_label,
                            interference as _logical_interference)


def _route_md(rec):
    s = rec["stats"]
    m = rec["memory"]
    out = [f"### {rec['name']} ({rec['goal']}) — `{rec['status']}`",
           f"- 规则/策略: opp=`{rec['opp_policy']}`，seed={rec['spec']['seed']}，"
           f"起手={rec['spec']['hand']}，主卡组={rec['spec']['deck_size']}，"
           f"额外={rec['spec']['extra']}，prefix_len={rec.get('prefix_len')}，"
           f"prefix_sha256={rec.get('prefix_sha256', '')[:16]}",
           f"- 搜索统计: nodes={s['nodes_explored']} decisions={s['decisions']} "
           f"fresh_session_replays={s['fresh_session_replays']} "
           f"branches={s['branches_generated']} max_depth={s['max_depth_reached']} "
           f"duplicate_observations={s['duplicate_state_observations']} "
           f"dead_ends={s['dead_ends']} blocked={s['blocked_states']} "
           f"duel_ends={s['duel_end_states']} budget={s['budget']}",
           f"- 剪枝: cycles={s['pruned_cycles']} duplicates={s['pruned_duplicate_states']} "
           f"symmetry={s['pruned_symmetry_options']} filler={s['pruned_filler_options']} "
           f"shuffle={s['pruned_shuffle_options']} battle={s['pruned_battle_options']}",
           f"- 耗时/内存: elapsed_sec={s['elapsed_sec']} "
           f"tracemalloc_peak_kb={m['peak_kb']} (Python heap only)"]
    if rec["status"] != "found":
        out.append(f"- 目标命中: 无；root_status={rec.get('root_status')}")
        return out
    f, rem, d = rec["final"], rec["remaining"], rec.get("differential", {})
    out.extend([
        f"- 目标命中: {rec['goal_hit']}",
        f"- 最终资源(未加权): turn_player={f['turn_player']} turn={f['turn_count']} "
        f"phase={f['phase']} LP={f['lp']} ΔLP={f['lp_delta']} "
        f"手牌净变化={f['hand_net']} 手牌={f['hand']} 非填充手牌={f['hand_non_filler']} "
        f"通召计数={f['normal_summon_activity']}",
        f"- 场上: {_field(f['field'])}；魔陷区: {_field(f['szone'])}；"
        f"墓地: {[_c(x) for x in f['grave']]}；除外: {[_c(x) for x in f['removed']]}；"
        f"素材: { {k: [_c(x) for x in v] for k, v in f['materials'].items()} }",
        f"- 已结算干扰: {_logical_interference(rec['interference'])}",
        f"- 剩余能力: prompt={rem.get('prompt')} player={rem.get('player')} "
        f"chain_active={rem.get('chain_active')} 通召计数={rem['normal_summon_activity']} "
        f"场上={_field(rem['field'])} 非填充手牌={rem['hand_non_filler']} "
        f"engine_choices={rem.get('engine_choices', rem.get('choices_error', []))}",
        "- 已发动效果: " + ", ".join(
            f"{_event_label(e)}(code={e['code']},desc={e['desc_code']},"
            f"idx={e['desc_index']},loc={e['location']},seq={e['sequence']})"
            for e in rec["activated"]),
        f"- 双脚本差异: equal={d.get('equal')} steps={d.get('steps_compared')} "
        f"first_diff={d.get('first_diff')} digest_lua={d.get('digest_lua', '')[:16]} "
        f"digest_v2={d.get('digest_v2', '')[:16]} "
        f"lua_fallbacks={d.get('lua_fallbacks')} v2_fallbacks={d.get('v2_fallbacks')}",
    ])
    return out


def _removal_md(removals):
    out = ["| 移除卡 | 状态 | nodes/decisions | elapsed_s | peak_KB | budget | 观察 |",
           "|---|---|---|---|---|---|---|"]
    for r in removals:
        s, m = r["stats"], r["memory"]
        obs = REMOVAL_NOTES.get(r["card_id"], "")
        if r["status"] == "found":
            obs += f" goal={r['goal_hit']} prefix_len={r['prefix_len']} " \
                   f"activated={[_c(c) for c in r['activated_codes']]}"
        else:
            obs += f" root_status={r.get('root_status')}"
        out.append(
            f"| {r['card']} ({r['card_id']}) | {r['status']} | "
            f"{s['nodes_explored']}/{s['decisions']} | {s['elapsed_sec']} | "
            f"{m['peak_kb']} | {s['budget']} | {obs} |")
    return out


def _dependency_md(deps):
    if not deps:
        return []
    out = ["- 额外依赖检查: "]
    for d in deps:
        s, m = d["stats"], d["memory"]
        out.append(
            f"  - {d['name']}（{d['card']}，目标 `{d['goal']}`）: "
            f"status=`{d['status']}` solution_found={d['solution_found']} "
            f"nodes={s['nodes_explored']} elapsed_s={s['elapsed_sec']} "
            f"peak_KB={m['peak_kb']}；{d['reason']}")
    return out


def _support_md(support):
    out = []
    for item in support:
        obs = "; ".join(
            f"{o['label']} (code={o['code']},desc={o['desc_code']},idx={o['desc_index']},"
            f"routes={','.join(o['routes'])})" for o in item["observed"]) or "未观察到连锁发动"
        out.append(
            f"- **{item['name']}** ({item['id']}): V2 `{item['format_version']}` "
            f"status=`{item['encoder_status']}` unexplained={item['unexplained_ids']} "
            f"functions={item['function_count']} source_sha256=`{item['source_sha256']}` "
            f"generated_sha256=`{item['generated_sha256']}` ({item['generated_bytes']}B)。"
            f"已执行效果: {obs}。未覆盖: {'；'.join(item['uncovered'])}")
    return out


def render_report(results):
    md = ["# 斩机圆武 V2 语义自动展开实验报告",
          f"生成命令：`python experiments/circular_v2/run_experiment.py`；"
          f"固定回放差异：`python experiments/circular_v2/run_experiment.py --diff`；"
          f"自动测试：`{results['metadata']['tests']}`。",
          "## 1. 场景与边界",
          f"- 固定先攻、空场、无干扰；seed={results['metadata']['seed']}，"
          f"起手5张（圆武+4填充），主卡组40张（4张斩机/超阶乘+36填充），"
          f"额外5张（达朗贝尔/飞溅/炽魂/连环/拉普拉斯），turn_limit=2。"
          f"填充卡ID={results['metadata']['filler_ids']}；目标不加权。",
          f"- 输入哈希: `{results['input_hashes']}`；判定状态集合: "
          f"{results['search']['status_values']}。",
          "## 2. 自动搜索路线",
          "每条路线完整逐步差值/事件见 `results.json` 的 `routes[].steps`。",
          RESOURCE_MD]
    for rec in results["routes"]:
        md.extend(_route_md(rec))
    md.append("## 3. 搜索状态数量、耗时、内存与剪枝")
    md.extend(_route_md_summary(results["routes"]))
    md.extend(["## 4. 移除卡牌实验", "主卡被移除时用填充卡补齐；额外卡被移除时从额外删除。"])
    md.extend(_removal_md(results["removals"]))
    md.extend(_dependency_md(results.get("removal_dependencies", [])))
    md.append("\n注：`budget_exhausted` 仅表示节点/时间预算内未找到，不等于穷尽无解；"
              "主目标直接要求某张被移除卡参与的条目仍受目标定义约束。")
    md.extend(["", "## 5. 原 Lua 与 V2 固定响应差异测试", ""])
    md.extend(_diff_md(results))
    md.extend(["", "## 6. 九卡逐张 V2 语义支持情况", ""])
    md.extend(_support_md(results["semantic_support"]))
    md.extend(["", SUFFICIENCY_MD, "## 7. 搜索覆盖、未支持规则与状态识别",
               SEARCH_MD, MECHANICS_MD,
               "### 当前限制与无法支持的规则", LIMITATIONS_MD,
               "### 实测反例与边界", EMPIRICAL_MD,
               "## 8. 后续无人工赋分牌效计算建议", ADVICE_MD])
    return "\n".join(md) + "\n"


def _route_md_summary(routes):
    out = ["| 路线 | 状态 | nodes | decisions | fresh | cycles | dup | sym | "
           "filler | shuffle | elapsed_s | peak_KB | budget |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in routes:
        s, m = r["stats"], r["memory"]
        out.append(
            f"| {r['name']} | {r['status']} | {s['nodes_explored']} | {s['decisions']} | "
            f"{s['fresh_session_replays']} | {s['pruned_cycles']} | "
            f"{s['pruned_duplicate_states']} | {s['pruned_symmetry_options']} | "
            f"{s['pruned_filler_options']} | {s['pruned_shuffle_options']} | "
            f"{s['elapsed_sec']} | {m['peak_kb']} | {s['budget']} |")
    return out


def _diff_md(results):
    out = ["| 路线 | equal | steps_compared | digest_lua[:16] | digest_v2[:16] | first_diff | fallbacks(v2) |",
           "|---|---|---|---|---|---|---|"]
    for r in results["routes"]:
        d = r.get("differential")
        if not d:
            out.append(f"| {r['name']} | 未找到路线 | - | - | - | - | - |")
            continue
        out.append(
            f"| {r['name']} | {d['equal']} | {d['steps_compared']} | "
            f"{d['digest_lua'][:16]} | {d['digest_v2'][:16]} | {d['first_diff']} | "
            f"{d['v2_fallbacks']} |")
    src = results["differential_sources"]
    out.extend([
        f"- 差异复现命令: `{src['reproducer']}`；lua回退={src['lua_fallbacks']}；"
        f"v2回退={src['v2_fallbacks']}。",
        "- 九卡源文本哈希与生成哈希见第6节/JSON `semantic_support`；"
        "固定响应逐步比对选择提示名、提示原始包、快照、消息原始包；"
        "首处差异为空表示两种脚本整条响应序列结果一致。",
    ])
    return out
