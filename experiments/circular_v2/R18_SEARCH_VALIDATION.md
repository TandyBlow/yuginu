# R18_SEARCH_VALIDATION —— 冻结 R18 搜索器独立复核

R18 源码与测试集在搜索前冻结（`r18_freeze.json`）；正式搜索只读取 query 文件（不含路线/胜利），不读取 R18 answer 中的操作顺序或终场。

## 1. 复核矩阵与总体结果

| 配置 | 预算/时限 | 拆分 | n | 发现 | 原引擎验证 | 平均扩展 | 平均耗时s | 不同路线 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| H1_default_v2_heur | 80/2.0s | all | 21 | 2 | 2 | 36.6 | 2.026 | 0 |
| H1_default_v2_heur | 400/5.0s | all | 21 | 20 | 20 | 46.3 | 3.173 | 0 |
| H1_default_v2_heur | 1500/15.0s | all | 21 | 21 | 21 | 47.2 | 3.393 | 0 |
| H1_engine_order | 80/2.0s | all | 21 | 0 | 0 | 32.2 | 2.012 | 0 |
| H1_engine_order | 400/5.0s | all | 21 | 1 | 1 | 65.7 | 4.992 | 1 |
| H1_engine_order | 1500/15.0s | all | 21 | 1 | 1 | 156.9 | 14.525 | 1 |
| H1_no_v2_order_r16 | 80/2.0s | all | 21 | 0 | 0 | 32.7 | 2.014 | 0 |
| H1_no_v2_order_r16 | 400/5.0s | all | 21 | 0 | 0 | 61.0 | 5.016 | 0 |
| H1_no_v2_order_r16 | 1500/15.0s | all | 21 | 0 | 0 | 145.1 | 15.017 | 0 |
| H1_v2_order | 80/2.0s | all | 21 | 3 | 3 | 38.2 | 2.036 | 0 |
| H1_v2_order | 400/5.0s | all | 21 | 20 | 20 | 46.4 | 3.253 | 0 |
| H1_v2_order | 1500/15.0s | all | 21 | 21 | 21 | 47.2 | 3.212 | 0 |
| H1_v2_order | 5000/60.0s | all | 21 | 21 | 21 | 47.2 | 3.993 | 0 |
| H2_beam8 | 400/5.0s | all | 21 | 0 | 0 | 68.5 | 5.016 | 0 |
| H3_best_first | 400/5.0s | all | 21 | 0 | 0 | 61.2 | 5.014 | 0 |
| H4_mcts | 400/5.0s | all | 21 | 0 | 0 | 58.4 | 5.011 | 0 |
| H5_plan_best_first | 400/5.0s | all | 21 | 0 | 0 | 58.9 | 5.015 | 0 |
| raw_dfs | 80/2.0s | all | 21 | 0 | 0 | 34.0 | 2.01 | 0 |
| raw_dfs | 400/5.0s | all | 21 | 0 | 0 | 71.7 | 5.014 | 0 |
| raw_dfs | 1500/15.0s | all | 21 | 0 | 0 | 192.1 | 15.011 | 0 |
| raw_dfs | 5000/60.0s | all | 21 | 0 | 0 | 656.8 | 60.011 | 0 |

### 按开发集 13 / 留出集 8 拆分（最高预算 1500/15s 与 extended）

| 配置 | 预算 | dev | holdout | 平均扩展(dev/holdout) |
|---|---|---:|---:|---|
| H1_default_v2_heur | 1500 | 13/13 | 8/8 | 47.2/47.1 |
| H1_engine_order | 1500 | 1/13 | 0/8 | 151.5/165.6 |
| H1_no_v2_order_r16 | 1500 | 0/13 | 0/8 | 139.8/153.9 |
| H1_v2_order | 1500 | 13/13 | 8/8 | 47.2/47.1 |
| H1_v2_order | 5000 | 13/13 | 8/8 | 47.2/47.1 |
| raw_dfs | 1500 | 0/13 | 0/8 | 186.7/201.0 |
| raw_dfs | 5000 | 0/13 | 0/8 | 628.5/702.6 |

## 2. 21 个案例逐项结果

| case | split | 任意配置发现 | 原引擎验证 | 最早预算 | 不同路线配置 |
|---|---|---:|---:|---:|---|
| D1_A_zhanji_vs_yaosheng_seed3 | dev | True | True | 1500 | - |
| D1_A_zhanji_vs_yaosheng_seed37 | dev | True | True | 400 | - |
| D1_A_zhanji_vs_yaosheng_seed7 | dev | True | True | 400 | - |
| D2_B_yaosheng_vs_zhanji_seed2 | holdout | True | True | 400 | - |
| D2_B_yaosheng_vs_zhanji_seed26 | dev | True | True | 400 | - |
| D2_B_yaosheng_vs_zhanji_seed3 | holdout | True | True | 400 | - |
| D2_B_yaosheng_vs_zhanji_seed7 | dev | True | True | 400 | - |
| D3_C_r10_vs_zhanji_seed17 | holdout | True | True | 400 | - |
| D3_C_r10_vs_zhanji_seed18 | holdout | True | True | 400 | - |
| D3_C_r10_vs_zhanji_seed28 | dev | True | True | 400 | - |
| D3_C_r10_vs_zhanji_seed7 | dev | True | True | 80 | - |
| D4_C_r10_vs_zhanji_seed30 | dev | True | True | 400 | - |
| D4_C_r10_vs_zhanji_seed37 | dev | True | True | 400 | - |
| D4_C_r10_vs_zhanji_seed42 | holdout | True | True | 400 | - |
| D4_C_r10_vs_zhanji_seed57 | holdout | True | True | 400 | - |
| D5_D_r11_vs_yaosheng_seed14 | dev | True | True | 400 | - |
| D5_D_r11_vs_yaosheng_seed15 | dev | True | True | 400 | - |
| D5_D_r11_vs_yaosheng_seed3 | dev | True | True | 400 | - |
| D6_D_r11_vs_yaosheng_seed17 | holdout | True | True | 80 | - |
| D6_D_r11_vs_yaosheng_seed22 | holdout | True | True | 400 | - |
| D6_D_r11_vs_yaosheng_seed51 | dev | True | True | 80 | H1_engine_order |

## 3. H1 排序规则审计

- 静态扫描模块：search_runner.py, engine.py, engine_expand.py, engine_lookahead.py, algo_dfs.py, algo_beam.py, algo_best.py, algo_mcts.py, ordering.py, ordering_idle.py, heuristic.py, heuristic_util.py, v2_features.py, planner.py, macro.py, goals.py, goals_extra.py, info.py
- 发现卡号字面量/中文卡名字面量规则：True (literal_findings=2)
- 结论：No card-code/card-name literal branches were found in the scanned H1 search modules; however the ordering/utility rules are hand-authored generic heuristics with several numeric thresholds and positional/extra-deck preferences. These are not card-id special cases, but they were shaped on the same archetypes used by the 21 cases and therefore carry implicit tactical preferences. The R18 dev/holdout split is by case index, not by deck/archetype, so it does not measure cross-deck generalization.

人工规则清单（通用启发式，非卡号特判）：
- `ordering.py`：_place_rank: own monster zone seq 2 (center) first, EMZ 5/6 next, then 1/3, 0/4; opponent place ascending。positional bias tuned for extra-deck / zone-dependent combos。
- `ordering.py`：_card_rank cost selection: +5000 for center seq 2 monster with special_summon/revive。assumes center monster recurs; generic V2 feature test。
- `ordering.py`：_card_rank: deck targets add 1500*_enables_extra, grave targets add 800*_enables_extra。extra-deck enable bonus from V2 features + own extra。
- `ordering.py`：USEFUL_EFFECT set / chain rank -50 for special_summon/search/to_hand/draw/place_field/recover/destroy/banish/negate_effect/negate_activation; hand chain_negate +50。provision-name heuristics。
- `ordering_idle.py`：to_bp only if field atk >= opp LP (-50) else 40; to_ep 90; extra link base -15; link lv2-3 ss/revive -30; atk>=2000 with negate -20; synchro -70; xyz/fusion -35。hard-coded thresholds/preferences; archetype-agnostic but tuned to current extra decks。
- `ordering_idle.py`：pendulum hand activate +35; place_field -70; search/draw -45。generic effect-name ranking。
- `ordering.py`：_yesno_rank declines level_change-only effects; SELECT_EFFECTYN prefers no。generic。
- `heuristic_util.py`：choice_utility weights: monster 0.6*atk, self_ss +600, revive +450, be_material +250, search +200, draw +180, negate +60, ss_restrict -80, extra -40。hand-authored linear utility over V2 features/stats。
- `heuristic.py`：score_state: 0.95*field_atk + 0.2*hand_atk + 0.5*extra_gain + hand/board/gy bonuses - restriction penalty; resource bonuses capped per feature count。non-admissible heuristic; only used for H3/H5/H2, not H1 child order。
- `planner.py`：reverse_plan ranks extra targets by atk and material feasibility; plan_choice_bonus +500 to_bp, +120 summon, +90 activate。only used by H5/H6/plan_guided。

## 4. 泛化风险与局限

- 21 个正例只覆盖 4 套实际卡组（原神/耀圣/R10 expanded/R11 候选，其中 R10 expanded 与 R11 候选主卡相同）与两个体系；dev/holdout 按案例序号划分而非按卡组/体系划分，留出集不是跨体系泛化测试。
- 搜索使用固定牌序存在性模式；搜索结果不能直接当作在线策略胜率（详见 ROUND19_REPORT 信息公平与基线章节）。
- H1 的排序与启发式来自 R18 开发过程，含人工阈值/位置偏好；虽无卡号特判，仍存在隐含战术偏好。

