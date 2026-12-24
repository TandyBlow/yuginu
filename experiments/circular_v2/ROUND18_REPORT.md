# ROUND18_REPORT —— 基于胜利条件的分层规划、Lua V2 引导与真实自动展开

## 18 个问题速答

1. **恢复正确性**：验证 1766 个不同状态、10268 次续行/回滚检查，restore_failures=0，ok=True。
2. **原生 digest / public_info 审计**：原生 digest 长 136 字节，确认不含 Lua SM 钩子表；已提供 native+SM 组合摘要（检测 SM 变化=True），public 视图加入脱敏 SM 摘要（隐藏手牌改动泄露=False，SM 变化反映到 public=True）。
3. **R17 真实 40 卡失败根因**：A/B seed 1/7 全量统计见 `SEARCH_FAILURE_AUDIT.md`；R18 当前状态={'A_zhanji_vs_yaosheng_seed1': 'BUDGET_EXHAUSTED', 'A_zhanji_vs_yaosheng_seed7': 'FOUND_LETHAL', 'B_yaosheng_vs_zhanji_seed1': 'BUDGET_EXHAUSTED', 'B_yaosheng_vs_zhanji_seed7': 'FOUND_LETHAL'}。主要失败为预算耗尽、首动作集中、循环/无计划引导；seed 7 斩机/耀圣 已找到真实胜利路线。
4. **起始手牌正例集 D1–D6**：21 条，原版 ocgcore 独立重放验证 21 条，dev=13 / holdout=8；问题文件与答案文件分离，查询文件不含路线/胜利字段，未修改 LP/效果/预设字段，起始手牌来自真实 shuffle_cards 牌序。
5. **胜利条件目标系统**：`goals.py` 从 battle_damage/effect_damage/combo/special_victory/deck_out 五类目标推导，每项显式标记 verified/optimistic 上界；不硬剪枝，未验证上界只作搜索引导。
6. **Lua V2 反向资源规划**：`planner.reverse_plan` 从剩余 LP 反推额外怪兽素材/同调/超量/连接/墓地复活/检索资源，步骤附 `index_v2.sqlite3` provision/requirement 来源。
7. **宏动作/分层搜索**：`macro.py` 区分 prompt_level、deterministic_skip、tactical_action、plan_guided；非有意义微操作（放位置/表示形式/选素材）可自动跳过，遇有意义选择立即中断回到搜索。
8. **H0–H6 算法对比**（预算/时限见 JSON）：H0: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 6.93s；H1: 2/2 胜出，2 条原引擎验证，平均扩展 49.5，总耗时 4.17s；H2: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 6.85s；H3: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 7.66s；H4: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 6.56s；H5: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 7.52s；H6: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 7.2s。
9. **Beam 宽度 4/8/16/32/64**：beam_4: 0/2 胜出，0 条原引擎验证，平均扩展 75.5，总耗时 6.11s；beam_8: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 6.99s；beam_16: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 7.27s；beam_32: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 7.33s；beam_64: 0/2 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 7.56s。
10. **A*/最佳优先可采纳性**：`H3`/`H5` 使用启发式排序但启发式非可采纳，结果 JSON 明确标记 `heuristic_admissible=false`；仅 `exhaustive` 时声明无解，未做价值剪枝。
11. **MCTS**：`H4` 使用 UCT（c=1.4）与懒扩展；其胜负/预算结果保留在算法对比表（包括失败结果，不隐藏负结论）。
12. **去重/POR/不剪枝控制**：H1 D1_A_zhanji_vs_yaosheng_seed7 dedup=0 por=0；H1 D2_B_yaosheng_vs_zhanji_seed7 dedup=0 por=0；H3 D1_A_zhanji_vs_yaosheng_seed7 dedup=56 por=0；H3 D2_B_yaosheng_vs_zhanji_seed7 dedup=16 por=0。public_info 去重已加入脱敏 SM 表摘要。
13. **CEGAR 失败反馈**：3 轮迭代，ok=True，最终状态=FOUND_LETHAL，避免标签=['activate:c89558743:2:4:d0', 'activate:c89558743:2:5:d0', 'no_chain', 'place:1/4/2', 'place:1/8/0', 'summon:c17946349:2:1']。
14. **真实起始手牌→真实胜利路线**：斩机 seed7=True (len=144, win={'ok': True, 'win': {'status': 'WIN_SELF', 'winner': 1, 'reason': 1}, 'reason': None, 'final_lp': [0, 8000]})；耀圣 seed7=True (len=125, win={'ok': True, 'win': {'status': 'WIN_SELF', 'winner': 1, 'reason': 1}, 'reason': None, 'final_lp': [-1900, 8000]})。路线中文渲染见 `r18_results/routes/`。
15. **信息公平模式 A/B**：A_fixed_order_existence: 6/6 胜出，6 条原引擎验证，平均扩展 44.3，总耗时 11.28s；B_public_info_strategy: 6/6 胜出，6 条原引擎验证，平均扩展 44.3，总耗时 11.26s。
16. **Lua V2 消融 A–F**：A_baseline_no_v2: 0/6 胜出，0 条原引擎验证，平均扩展 80.0，总耗时 23.72s；B_v2_ordering_only: 6/6 胜出，6 条原引擎验证，平均扩展 44.3，总耗时 12.23s；C_v2_heuristic_only: 0/6 胜出，0 条原引擎验证，平均扩展 79.3，总耗时 25.43s；D_v2_heuristic_ordering: 6/6 胜出，6 条原引擎验证，平均扩展 44.3，总耗时 11.61s；E_v2_plus_reverse_plan: 1/6 胜出，1 条原引擎验证，平均扩展 75.5，总耗时 19.6s；F_full_v2_plan_macro: 1/6 胜出，1 条原引擎验证，平均扩展 76.0，总耗时 18.88s。
17. **自动战术提取/反事实/覆盖概率**：8 条战术，每条做替代选择反事实验证并给出起手覆盖概率；详见 `TACTIC_DISCOVERY_REPORT.md`。
18. **测试/CLI/遗留**：CLI=`python -m experiments.circular_v2.r18.run_r18`；保留既有测试并新增 R18 回归测试；未解决：部分种子仍预算耗尽、启发式非可采纳、MCTS 未产生稳定胜率、跨卡组泛化仅覆盖当前 5 组牌组。

## 产物与证据

- 验证状态：`r18_results/verify_states.json`
- 失败审计：`SEARCH_FAILURE_AUDIT.md` / `r18_results/failure_audit.json`
- 测试集：`r18_results/testset_queries.json` / `testset_answers.json` / `testset_manifest.json`
- 算法/消融/公平：`r18_results/{algorithm_benchmark,beam_widths,ablations,info_fairness}.json`
- 战术：`TACTIC_DISCOVERY_REPORT.md` / `r18_results/tactic_discovery.{json,csv}`
