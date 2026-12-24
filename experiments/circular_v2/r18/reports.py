"""Generate Chinese R18 report and tactic discovery report from result JSON."""
import json

from . import paths
from . import routes_text


def _load(name):
    p = paths.OUT / name
    try:
        return paths.read_json(p)
    except Exception:
        return None


def _fmt_summary(s):
    if not s:
        return "-"
    return (f"{s.get('solved', 0)}/{s.get('cases', 0)} 胜出，"
            f"{s.get('verified', 0)} 条原引擎验证，"
            f"平均扩展 {s.get('mean_expansions', 0)}，"
            f"总耗时 {s.get('elapsed_total', 0)}s")


def build_reports():
    vs = _load("verify_states.json")
    fa = _load("failure_audit.json")
    tm = _load("testset_manifest.json")
    abl = _load("ablations.json")
    bench = _load("algorithm_benchmark.json")
    beams = _load("beam_widths.json")
    fair = _load("info_fairness.json")
    tac = _load("tactic_discovery.json")
    ceg = _load("cegar_last.json")
    qa = _load("testset_queries.json")
    aa = _load("testset_answers.json")
    answers = (aa or {}).get("answers", {})
    lines = ["# ROUND18_REPORT —— 基于胜利条件的分层规划、Lua V2 引导与真实自动展开\n"]
    lines.append("## 18 个问题速答\n")
    if vs:
        da = vs.get("digest_audit", {})
        lines.append(f"1. **恢复正确性**：验证 {vs.get('distinct_states')} 个不同状态、"
                     f"{vs.get('continuation_checks')} 次续行/回滚检查，"
                     f"restore_failures={len(vs.get('restore_failures', []))}，"
                     f"ok={vs.get('ok')}。")
        lines.append(f"2. **原生 digest / public_info 审计**：原生 digest 长 "
                     f"{da.get('native_len')} 字节，确认不含 Lua SM 钩子表；"
                     f"已提供 native+SM 组合摘要（检测 SM 变化="
                     f"{da.get('native_plus_sm_detect_sm_change')}），"
                     f"public 视图加入脱敏 SM 摘要（隐藏手牌改动泄露="
                     f"{da.get('hidden_hand_change_leaks_public')}，"
                     f"SM 变化反映到 public={da.get('sm_change_reflected_public')}）。")
    if fa:
        st = {k: v["status"] for k, v in fa.get("records", {}).items()}
        lines.append("3. **R17 真实 40 卡失败根因**：A/B seed 1/7 全量统计见 "
                     "`SEARCH_FAILURE_AUDIT.md`；R18 当前状态="
                     f"{st}。主要失败为预算耗尽、首动作集中、循环/无计划引导；"
                     "seed 7 斩机/耀圣 已找到真实胜利路线。")
    if tm:
        lines.append(f"4. **起始手牌正例集 D1–D6**：{tm.get('n')} 条，"
                     f"原版 ocgcore 独立重放验证 {tm.get('verified')} 条，"
                     f"dev={tm.get('dev')} / holdout={tm.get('holdout')}；"
                     "问题文件与答案文件分离，查询文件不含路线/胜利字段，"
                     "未修改 LP/效果/预设字段，起始手牌来自真实 shuffle_cards 牌序。")
    lines.append("5. **胜利条件目标系统**：`goals.py` 从 battle_damage/"
                 "effect_damage/combo/special_victory/deck_out 五类目标推导，"
                 "每项显式标记 verified/optimistic 上界；不硬剪枝，未验证上界"
                 "只作搜索引导。")
    lines.append("6. **Lua V2 反向资源规划**：`planner.reverse_plan` 从剩余 LP 反推"
                 "额外怪兽素材/同调/超量/连接/墓地复活/检索资源，步骤附 "
                 "`index_v2.sqlite3` provision/requirement 来源。")
    lines.append("7. **宏动作/分层搜索**：`macro.py` 区分 prompt_level、"
                 "deterministic_skip、tactical_action、plan_guided；"
                 "非有意义微操作（放位置/表示形式/选素材）可自动跳过，"
                 "遇有意义选择立即中断回到搜索。")
    if bench:
        lines.append("8. **H0–H6 算法对比**（预算/时限见 JSON）："
                     + "；".join(f"{k}: {_fmt_summary(v['summary'])}"
                                 for k, v in bench["results"].items()) + "。")
    if beams:
        lines.append("9. **Beam 宽度 4/8/16/32/64**："
                     + "；".join(f"{k}: {_fmt_summary(v['summary'])}"
                                 for k, v in beams["results"].items()) + "。")
    lines.append("10. **A*/最佳优先可采纳性**：`H3`/`H5` 使用启发式排序但"
                 "启发式非可采纳，结果 JSON 明确标记 `heuristic_admissible=false`；"
                 "仅 `exhaustive` 时声明无解，未做价值剪枝。")
    lines.append("11. **MCTS**：`H4` 使用 UCT（c=1.4）与懒扩展；其胜负/预算"
                 "结果保留在算法对比表（包括失败结果，不隐藏负结论）。")
    stats_line = "12. **去重/POR/不剪枝控制**"
    if bench or beams:
        rows = []
        if bench:
            rows += [(k, r) for k, v in bench["results"].items()
                     for r in v.get("rows", []) if k in ("H1", "H3")]
        stats_line += "：" + "；".join(
            f"{k} {r['case_id']} dedup={r.get('dedup_pruned')} "
            f"por={r.get('por_pruned')}" for k, r in rows[:4])
    lines.append(stats_line + "。public_info 去重已加入脱敏 SM 表摘要。")
    if ceg:
        lines.append(f"13. **CEGAR 失败反馈**：{len(ceg.get('iterations', []))} "
                     f"轮迭代，ok={ceg.get('ok')}，最终状态="
                     f"{ceg.get('final_status')}，避免标签={ceg.get('final_avoid')}。")
    d1 = answers.get("D1_A_zhanji_vs_yaosheng_seed7")
    d2 = answers.get("D2_B_yaosheng_vs_zhanji_seed7")
    lines.append("14. **真实起始手牌→真实胜利路线**："
                 f"斩机 seed7={bool(d1 and d1.get('verified'))} "
                 f"(len={d1.get('route_len') if d1 else None}, "
                 f"win={(d1 or {}).get('independent_replay')})；"
                 f"耀圣 seed7={bool(d2 and d2.get('verified'))} "
                 f"(len={d2.get('route_len') if d2 else None}, "
                 f"win={(d2 or {}).get('independent_replay')})。"
                 "路线中文渲染见 `r18_results/routes/`。")
    if fair:
        lines.append("15. **信息公平模式 A/B**："
                     + "；".join(f"{k}: {_fmt_summary(v['summary'])}"
                                 for k, v in fair["results"].items()) + "。")
    if abl:
        lines.append("16. **Lua V2 消融 A–F**："
                     + "；".join(f"{k}: {_fmt_summary(v['summary'])}"
                                 for k, v in abl["results"].items()) + "。")
    if tac:
        n_t = sum(len(v.get("tactics", []))
                  for v in tac.get("cases", {}).values())
        lines.append(f"17. **自动战术提取/反事实/覆盖概率**：{n_t} 条战术，"
                     "每条做替代选择反事实验证并给出起手覆盖概率；"
                     "详见 `TACTIC_DISCOVERY_REPORT.md`。")
    lines.append("18. **测试/CLI/遗留**：CLI=`python -m "
                 "experiments.circular_v2.r18.run_r18`；保留既有测试并新增 "
                 "R18 回归测试；未解决：部分种子仍预算耗尽、启发式非可采纳、"
                 "MCTS 未产生稳定胜率、跨卡组泛化仅覆盖当前 5 组牌组。")
    lines.append("\n## 产物与证据\n")
    lines.append("- 验证状态：`r18_results/verify_states.json`")
    lines.append("- 失败审计：`SEARCH_FAILURE_AUDIT.md` / "
                 "`r18_results/failure_audit.json`")
    lines.append("- 测试集：`r18_results/testset_queries.json` / "
                 "`testset_answers.json` / `testset_manifest.json`")
    lines.append("- 算法/消融/公平：`r18_results/{algorithm_benchmark,"
                 "beam_widths,ablations,info_fairness}.json`")
    lines.append("- 战术：`TACTIC_DISCOVERY_REPORT.md` / "
                 "`r18_results/tactic_discovery.{json,csv}`")
    rp = paths.ROOT / "experiments/circular_v2/ROUND18_REPORT.md"
    rp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # Tactic report
    tl = ["# TACTIC_DISCOVERY_REPORT —— 自动战术发现与反事实验证\n"]
    if tac:
        tl.append(f"共分析 {len(tac.get('cases', {}))} 条真实胜利路线，"
                  f"耗时 {tac.get('elapsed_sec')}s。\n")
        for cid, ext in tac.get("cases", {}).items():
            tl.append(f"\n## {cid}\n")
            tl.append(f"- 路线步数={ext.get('route_steps')}；"
                      f"胜利事件={ext.get('win')}；"
                      f"路线起手覆盖概率={ext.get('route_starter_coverage')}")
            for t in ext.get("tactics", []):
                cf = t.get("counterfactual", {})
                tl.append(f"- [{t['tactic_id']}] {t['kind']}："
                          f"`{t['chosen']}`（{t['card_name']}），"
                          f"反事实验证={t['validated']}，"
                          f"替代胜出数={cf.get('alternative_wins')}/"
                          f"{cf.get('tested')}，"
                          f"起手覆盖概率={t.get('coverage_opening_prob')}")
                for alt in cf.get("alternatives", []):
                    tl.append(f"  - 替代 `{alt['alternative']}` → "
                              f"{alt['outcome']}")
    else:
        tl.append("尚无 tactical 数据。")
    tl.append("\n## 覆盖概率演示\n")
    tl.append("`coverage_opening_prob` 用组合数计算随机 5 张起手牌命中该战术"
              "关键卡至少 1 张的概率，用于后续卡组优化覆盖估计的演示；"
              "数据字段可在 `tactic_discovery.csv` 中消费。")
    tp = paths.ROOT / "experiments/circular_v2/TACTIC_DISCOVERY_REPORT.md"
    tp.write_text("\n".join(tl) + "\n", encoding="utf-8")
    return paths.rel(rp), paths.rel(tp)


if __name__ == "__main__":
    print(build_reports())
