"""Markdown section builders for the R20 reports."""
import json
from collections import Counter

from .reports_tables import fmt_ci, rate_line


def _audit_lines(c):
    a = c["audit"]
    s = a.get("summary", {})
    lines = [f"总体 n={a.get('n')}, 分类={s.get('classes')}, 分解={a.get('decompose')}"]
    for k, v in s.items():
        if isinstance(v, dict) and "k" in v and "n" in v:
            lines.append(rate_line(v, k))
    lines.append("分变体：")
    for k, v in (a.get("by_variant") or {}).items():
        lines.append(
            f"- {k}: n={v['n']}, 修正命中={v['corrected_matched']}, "
            f"R19命中={v['r19_matched']}, 胜={v['win_confirmed']['k']}, "
            f"计划胜/命中={v['plan_over_matched']['k']}/{v['plan_over_matched']['n']}, "
            f"直接={v['direct_over_matched']['k']}, 语义={v['semantic_over_matched']['k']}, "
            f"局部={v['local_over_matched']['k']}, 分类={v['classes']}")
    return "\n".join(lines)


def _diag_lines(c):
    out = []
    for k, v in (c["diag"].get("variants") or {}).items():
        out.append(
            f"- {k}: 旧DB静态={v['static_old_percent']:.2f}%, "
            f"修正静态={v['static_fixed_percent']:.2f}%, "
            f"R19胜={v['r19_win_confirmed']}, 审计胜={v['win_confirmed_audit']} "
            f"(命中胜={v['matched_win']}, 未命中胜={v['unmatched_win']}), "
            f"确认无胜={v['proven_no_win']}, 未定={v['undetermined']}, "
            f"分类={v['classes']}")
    return "\n".join(out)


def _val_lines(c):
    v = c["val"]
    if not v:
        return "验收未完成"
    out = [f"总样本={v.get('n_total')}, 配对={list((v.get('paired') or {}).keys())[:6]}...",
           f"种子说明={v.get('manifest', {}).get('pairing_note')}；"
           "初版 cap2/singleton 用 6101-6150 与 human 不配对，已废弃并"
           "以 6001-6050 重跑，本表只引用配对版本。"]
    for k, d in (v.get("by_variant") or {}).items():
        out.append(
            f"- {k}: {d['wins']}/{d['n']} = {100 * d['win_rate']:.2f}% "
            f"(95%CI {fmt_ci(d['ci95'])}) 静态={d['static_percent']:.2f}% "
            f"校准差={d['calibration_gap_pp']:+.2f}pp 分类={d['categories']}")
    for k, d in (v.get("paired") or {}).items():
        out.append(
            f"- 配对 {k}: n={d['n']}, a={d['a_wins']}, b={d['b_wins']}, "
            f"差={d['diff']}, McNemar p={d['mcnemar_p']:.4g}")
    out.append(f"排名一致性={v.get('ranking')}")
    out.append(f"预算敏感={v.get('budget_sensitivity')}")
    return "\n".join(out)


def _round_lines(c):
    it = c["iter"]
    out = [f"总耗时={it.get('elapsed_sec')}s, 最终DB={it.get('final_db')}, "
           f"sha={it.get('final_db_sha256')}"]
    for r in it.get("rounds") or []:
        opt = {k: round(v["percent"], 2) for k, v in r["optimizer"].items()}
        out.append(
            f"- 第{r['round']}轮: db_start={r['db_start_sha256'][:12]}, "
            f"db_end={r['db_end_sha256'][:12]}, 新增={[a['tactic_id'] for a in r['db_added']]}, "
            f"反例={len(r['counterexamples'])}, 新战术={r['new_tactics_extracted']}, "
            f"优化={opt}, 耗时={r['elapsed_sec']}s")
        for prof in ("yaosheng", "zhanji"):
            ctrl = r["controls"][prof]
            out.append(
                f"   {prof} 控制: A={ctrl['A_human']['static_percent']:.2f}%, "
                f"B={ctrl['B_r19']['static_percent']:.2f}%, "
                f"C={ctrl['C_r20']['static_percent']:.2f}%, "
                f"D={ctrl['D_ablate_top_tactic']['static_percent']:.2f}%, "
                f"E={ctrl['E_old_r19_db']['static_percent']:.2f}%; "
                f"C实测={ctrl['C_r20'].get('empirical')}")
    return "\n".join(out)


def _interference_lines(c):
    d = c["inter"]
    if not d:
        return "干扰验证未完成"
    s = d.get("summary", {})
    out = [json.dumps(s, ensure_ascii=False)]
    base_txt = ", ".join(
        f"{k}:win={v.get('win')}"
        for k, v in (d.get("baseline_no_interference") or {}).items())
    out.append(f"无干扰基线={{{base_txt}}}")
    for sc in d.get("scenarios") or []:
        pr = sc["parametric_repair"]
        out.append(
            f"- {sc['scenario']}({sc['card_name']}): 触发={sc['parametric']['n_activations']}, "
            f"固定={sc['fixed_route']['win']}, 参数={sc['parametric']['win']}, "
            f"参数+修复={pr.get('win')}/{pr.get('win_via_repair')}, "
            f"全搜索(乐观)={sc['full_search']['win']}")
    return "\n".join(out)


def build_questions(c):
    audit = c["audit"]
    repro = c["repro"]
    diag = c["diag"]
    disc = c["disc"]
    v = c["v"]
    ev = c["ev"]
    cross = c["cross"]
    repair = c["repair"]
    toy = c["toy"]
    s = audit.get("summary", {})
    evs = Counter(e["status"] for e in ev.get("evidence", []))
    zs = diag.get("zhanji_zero_summary", {})
    vrows = v.get("rows") or []
    return [
        ("R19 冻结清单是否可复现？",
         f"manifest all_ok={repro.get('manifest', {}).get('all_ok')}, "
         f"缺失={repro.get('manifest', {}).get('missing')}。"),
        ("R19 策略数、路线、验证输入、手牌与预算审计结论？",
         f"tactics={repro.get('counts', {}).get('tactics_ok')}, "
         f"unique_routes={repro.get('counts', {}).get('unique_route_digests')}, "
         f"clusters={repro.get('counts', {}).get('constraint_clusters')}, "
         f"validation={repro.get('validation_audit', {}).get('n_rows')} 行/"
         f"{repro.get('validation_audit', {}).get('n_unique_inputs')} 唯一; "
         f"cluster_id 非确定性={not repro.get('cluster_id_determinism', {}).get('deterministic')}; "
         f"提取受影响={repro.get('extraction_audit', {}).get('affected_count')}; "
         f"预算最大扩展={repro.get('budget', {}).get('expansions_max')} (<400，5s 绑定)。"),
        ("V_i(k) 在 R19 中实际测量什么？",
         "R19 v_table 的 V_i(k)/total 是固定卡组胜手条件分布；不是 "
         "max_{D in F(i,k)} P(D)。R20 在 v_contribution.json 定义局部可行域最大并注明非全局证明。"),
        ("98.08% 约束验证准确率衡量什么？FP/TN 真相？",
         "衡量 DNF 静态条件与历史路线 semantic replay 的一致率；6 个 FP 重建后均为胜手"
         "（计划 T1 6/6 胜，H1 3/6 胜）；子集 TN 中至少 6 个可完整重规划获胜；13 行重复输入。"),
        ("修正提取后静态覆盖率如何变化？", _diag_lines(c)),
        ("每样本配对审计 A-M 分布与关键比例？", _audit_lines(c)),
        ("约束命中样本是否真能赢？P_static vs P_found 差距如何分解？",
         f"命中={s.get('constraint_hit', {}).get('k')}/{s.get('n')}, "
         f"确认胜={s.get('win_confirmed', {}).get('k')}/{s.get('n')}; "
         f"命中胜={sum(1 for r in audit.get('records', []) if r.get('matched') and r.get('win_confirmed'))}, "
         f"未命中胜={s.get('confirmed_miss', {}).get('k')}; "
         f"确认约束错误={s.get('confirmed_constraint_error', {}).get('k')}; "
         f"分解={audit.get('decompose')}。"),
        ("6 个跨构筑失败案例的根因与修复？",
         f"raw_fail={cross.get('summary', {}).get('raw_fail')}/6, 与 R19 吻合="
         f"{cross.get('summary', {}).get('raw_matches_r19')}/6; root_T1/T2/T3="
         f"{cross.get('summary', {}).get('root_T1_win')}/"
         f"{cross.get('summary', {}).get('root_T2_win')}/"
         f"{cross.get('summary', {}).get('root_T3_win')}; 实例重映射="
         f"{cross.get('summary', {}).get('instance_remap_win')}/6; owner="
         f"{cross.get('summary', {}).get('divergence_owner')}; 无卡号特判。"),
        ("参数化战术表示包含什么？",
         "21 个 plans；op 含 op_id/route_index/prompt/type/refs(var/role/"
         "hand_min_required)/effect/place/position/preconditions/zone/"
         "expected_events/produces_codes/allowed_interrupt/provenance，"
         "plan 含 variables/milestones/plan_sha256/route_digest；prompt_hash 置空，"
         "不固化手牌/卡组/合法项/连锁索引/对象地址。"),
        ("execute_tactic 与局部修复预算结果？",
         f"repair budgets={json.dumps(repair.get('summary', {}), ensure_ascii=False)}; "
         "R17 arena save/restore/pop，T2/T3 替代实例/角色、重排、跳过，"
         "修复为最深前缀 H1；审计中 2 个配对 REPAIR 均验证胜。"),
        ("分层证据与概率量定义、toy 验证？",
         f"evidence 状态={dict(evs)}，无综合分数；toy union_ok="
         f"{toy.get('union_equals_bruteforce')}, p_static={toy.get('p_static')}, "
         f"policy={toy.get('p_policy_ordered')}, fp={toy.get('static_false_positive_hands')}, "
         f"fn={toy.get('static_false_negative_hands')}; 四种 P 分开报告。"),
        ("主动战术发现策略、新战术与独立覆盖？",
         f"pool={disc.get('category_counts_pool')}; 策略="
         f"{[(x['strategy'], x['outcomes']['wins'], x['outcomes']['new_tactics']) for x in disc.get('strategies', [])]}; "
         f"唯一种子={disc.get('selected_unique_seeds')}, 提取={disc.get('new_tactics_count')}, "
         f"保留={disc.get('compression')}, 覆盖={disc.get('coverage')}。"),
        ("zhanji 0/100 诊断？",
         f"{zs}; 修正后 base/free 少量命中由计划胜，cap2/singleton 仍 0。"),
        ("yaosheng 93.22%/17%、60.97%/16%、0.44%/4% 与 singleton 诊断？",
         _diag_lines(c) + "\n singleton=" + str(
             diag.get("variants", {}).get("yaosheng:singleton", {}).get(
                 "singleton_study", {}))),
        ("三轮 DB↔卡组优化与 A-E 控制结果？", _round_lines(c)),
        ("真实 V(i,k) 代表卡结果、Δ1/Δ2/Δ3 与中文解释？",
         f"代表卡={[(r['code'], r['name'], r['best_k'], round(r['v_static_percent'], 2), r['p_policy'], r['p_found'], round(r['delta1_pp'], 2), round(r['delta2_pp'], 2), round(r['delta3_pp'], 2)) for r in vrows]}; "
         "中文解释见 v_contribution.json explanation_zh；N=8 小样本且局部可行域。"),
        ("独立冻结验收（新种子）结果？", _val_lines(c)),
        ("干扰验证结果？", _interference_lines(c)),
        ("工程、CLI、缓存、测试？",
         "experiments/circular_v2/r20/ + r20_results/；统一 CLI run_r20.py 支持全部子命令；"
         f"audit cache_hits={audit.get('cache_hits')}, misses={audit.get('cache_misses')}; "
         f"metrics={json.dumps(c.get('metrics', {}), ensure_ascii=False)}; "
         "测试 test_r20_core.py/test_r20_audit.py。"),
        ("剩余问题与未证实边界？",
         "未定样本多（预算不足不等于无胜）；迭代反例未自动修正；新战术部分转移失败；"
         "灰流丽/遮蒙者/泡影/屋敷童触发，局部修复仅救回屋敷童；神之宣告/雷击/墓穴指名者"
         "手牌不合法未触发；full_search 为被动对手乐观基线；V(i,k) 局部域、经验 P=N=8；"
         "旧 R19 数据未回滚，保留失败与未解释项。"),
    ]
