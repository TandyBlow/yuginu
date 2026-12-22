# ROUND8 报告：独立搜索、语义扩展、目标扩展与迁移实验

分支：`experiment/circular-v2-solver`，基线提交：`6bb2be2`，前置实现提交：`952374d`。
未合并 `master`。

## 一、先回答的 7 个问题

标记含义：**[实测]** 真实 ocgcore 引擎验证；**[抽象]** 仅抽象规划模型；**[推导]** 代码/数学直接推出；**[未验证]** 本文未测或未证明。

1. **不知道玩家终场时，能否自主发现小红完整 combo？**
   **[实测] 可以。** 通用搜索只从卡组 `extra` 枚举 15 个额外怪兽目标（单卡 15 / 双卡 105 / 三卡 455），不含卡号特判；先用卡牌语义自动生成候选终场资源（前场表侧魔陷候选 `[24092792, 64491754]`、手牌保留候选 11 张），再在“双额外目标”上分阶段扩展：阶段 1 对 25 个已由引擎验证的额外怪兽对加全部 2 张表侧魔陷候选，20 个目标引擎通过；阶段 2 再做 220 个“双额外 + 双魔陷 + 单张手牌候选”目标，其中 `[50954680, 84815190] + [24092792, 64491754] + 手牌 56651978` 引擎验证成功（15 步，最终前场 `[50954680, 84815190]`、表侧魔陷 `[24092792, 64491754]`、手牌含 `56651978`、`normal_used=true`）。证据：`experiments/circular_v2/r8_results/r8_extension_pairs/pairs_extension.json`。目标条件本身来自独立卡组枚举 + 语义候选生成，不来自 `r6_acceptance/cases.json`。
   另有一条带额外怪兽 `85976588` 的 15 步路线（`r8_routes/routes.json`）也由同一通用执行器通过真实引擎，但它是定向目标实验，不拿来代替独立分阶段结论。

2. **自动生成并跑完双额外 combo 要多久？**
   - 目标生成：15 个额外怪兽的双卡组合 105 组，`generation_sec` 实测 `0.0543s`（`elf_s12/summary.json`；单额外+双额外 120 组共 `37.6341s` CLI 墙钟，其中求解 `elapsed_sec=36.0096s`）。三次独立测量里纯枚举耗时 `0.002–0.006s`（`r8_performance/performance.json`）。
   - 完整求解（120 个 1/2 目标，greedy goal_count，1500 expansions / 6s 每目标）：**[实测]** 35 个真实引擎通过、85 个搜索预算耗尽，墙钟 `36.0s`。逐目标耗时之和约 `270s`，说明当时用了多进程；`summary.json` 的 `cfg` 没记录 worker 数，这是复现元数据缺口，复现时需显式设 `--workers`。
   - 全量三额外：455 个目标（1000 expansions / 3s），**[实测]** 9 个引擎通过、446 个预算耗尽，墙钟 `110.9s`。`r8_independent/elf_s3/summary.json`。

3. **能否发现玩家此前没给过的合法战术？**
   **[实测] 能。** 例如：额外怪兽 `[22850702]`（混沌之双翼）9 步、`[87188910]`（饥鳄龙 古鱼龙）10 步、`[98506199]`（风飞马@火灵天星）4–12 步、`[5559570]` 5 步、`[73580471]` 单卡/双卡路线、`[42302563]` 相关组合；斩机侧 15 个额外怪兽单卡 13 个引擎通过（含 `[64211118]`、`[39138610]`、`[68934651]`、`[13203964]`、`[30342076]`、`[24842059]` 等）；nine 环境验证了三卡终场 `[24842059, 59859086, 85692042]`（9 步）。还发现自动扩展组合如 `[98506199] + [24092792]`、`[50954680] + [64491754]`、`[84815190] + [24092792]`、`[84815190] + [64491754]` 以及若干双额外+双魔陷+手牌 56651978 路线。全部证据在 `r8_independent/`、`r8_routes/routes.json`、`r8_extension/`、`r8_extension_pairs/`。

4. **规划器能否迁移到斩机？**
   **[实测+推导] 通用规划/执行框架能直接处理斩机；但“把耀圣战术模板迁移到斩机”没有成功，也不能宣称已迁移。**
   - 通用模块 `planner.py`、`semantics.py`、`actions*.py`、`executor*.py`、`filters.py` 中没有任何卡号/卡名/字段特判（隔离检查 `r8_results/isolation_report.json`：命中 0），同一套代码在 `原神_candidate.ydk` 上跑出 13/15 个单额外真实引擎路线。
   - 另一方面，跨起手模板复用实验（§12）在同一个卡组内都只做到“47/47 条模板条目被消费但终场缺 `50954680`”，`template_plus_replan` 也全部失败；所以本轮的模板不是可迁移的可靠单元，斩机没有从耀圣模板迁移得到的战术。

5. **Lua V2 是否有独立可测量贡献？**
   **[实测+抽象] 在本次测试范围内没有测到正贡献。** 三种语义来源 `raw_lua_only`、`v2_only`、`hybrid` 独立运行，都能把测试目标解到真实引擎通过（耀圣双目标/完整目标，斩机 88021907/64211118 各 2 个目标）。V2-only 单独能完成小红完整 combo 搜索，但抽取效果数更少（耀圣 85 vs 87，斩机 77 vs 84）、缺源卡更多（5 vs 4，6 vs 4）、抽取更慢更占内存（详见 §9）；本轮没有发现“只有 V2 才能拿到”的独有信息；hybrid 相对 raw 在效果覆盖上没有提升，耗时/内存更高。不能据此推导所有卡池都无贡献，只能陈述本轮数据集和这些目标上的实测结果。

6. **一个 tactic 能否自动抽成可复用的组卡约束？**
   **[实测+限制] 能抽出结构化 tactic 库，但还不能当作严格、可复用的组卡硬约束。**
   已自动抽取 83 条 tactic（`r8_tactics/tactic_library.json`），字段含 `opening_requirements / generic_costs / deck_requirements / extra_requirements / normal_summon_rights / special_summon_count / zone_requirements / activation_count_limits / restrictions / action_sequence / resulting_state / available_effects`；并做了删牌/降副本/去额外依赖分析。结论只到“当前抽象模型内证明必要”或“预算内未知/发现替代解”，且 4 个被分析战术都没有在预算内发现多套等价依赖集；真实引擎未逐一验证所有约束。模板复用实验也显示当前复用/迁移能力不可靠（§11）。因此可作为候选约束导出，不可直接当作严格 deckbuilding 约束。

7. **当前算法是否适合开始卡牌副本数优化？**
   **[实测+推导] 现在不适合直接开。** 455 个三额外目标里 446 个是搜索预算耗尽；修复后单额外/双额外也只有 32/120 个引擎通过；部分语义仍缺（`92422871` 融合流程、LP 限制快速效果等）；迁移模板复现失败；依赖分析很多是 `unknown_within_budget`。建议先把语义补全、搜索预算/启发式优化到覆盖率稳定，再拿批处理搜索作为副本数优化的适应度评估器。

---

## 二、隔离与冻结

- 独立搜索的通用模块清单在 `experiments/circular_v2/r8/isolation.py` 的 `GENERIC_MODULES`；静态检查扫描：是否读取 `r6_acceptance` / `r7_lucina_replay` / `r7_results` / `cases.json` / `lucina`，是否出现禁止卡号，是否出现 CJK 卡名。结果：`acceptance_reads=[]`、`card_code_hits=[]`、`cjk_name_hits=[]`、`isolated=true`，保存在 `experiments/circular_v2/r8_results/isolation_report.json`。
- 实验脚本（`experiment_*.py`、`sweep_cli.py`）用于具体实验目标/验收目标，不属于通用搜索模块；通用 searcher 中没有卡号/卡名分支，也没有配置间接泄漏。
- **先冻结后加载验收目标**：`experiments/circular_v2/r8/provenance.py` 在独立实验结束后写入 `experiments/circular_v2/r8_results/freeze_manifest.json`，冻结了 `r8/*.py` 的逐个 SHA-256、源码版本哈希、规格哈希、配置、种子和 1492 个结果 JSON 哈希。
  - manifest SHA-256：`daf8c2b5ff290a435782d3c3130d193554d97d2ba98e0abf6f7e763e1742d505`
  - source_version：`658589697d0103c51344bc2e28fe2a810d78050021a39b1787deea89f92a6b35`（冻结后未再改 `r8/*.py`）
- 冻结之后才运行 `acceptance_runner` 加载 `r6_acceptance/cases.json` 和 `r7_lucina_replay.json`，验收结果单独写入 `r8_acceptance_results/targeted.json`，没有回流到独立搜索。验收运行前 `verify()` 检查通过（`manifest_check.ok=true`，`source_version` 和全部结果哈希一致）。

### 冻结后定向验收结果

`r8_acceptance_results/targeted.json` 共 26 个条件：**full 20、budget_exhausted 6**，无虚假通过条件（每个 full 都经过真实引擎执行 + 快照条件检查 `snapshot_check.satisfied=true`）。

- 与 `r7_lucina_replay` 的 `expected`（前场 `[50954680, 84815190]`、表侧后场 `[64491754, 24092792]`、手牌含 `56651978`、`normal_used=true`）对应的验收项 `elf_lucina_full` 为 **full**，495 次扩展、真实引擎快照条件全满足。
- full 的 20 项包括：`elf_base`、`elf_lucina_full`（鲜花+水晶翼+红阵+绿阵+小绿手牌+通召已用，495 次扩展）、`elf_hana`、`elf_crystal`、`elf_both`、`elf_both_red`、`elf_both_red_green_greenhand`、`elf_equation`、`case_elf_base`、`case_*_play_around`（4 个）、`case_97556336_variant`、`case_70488851_variant`、`case_25661743_variant`、`math_set`、`math_opponent_xyz`、`math_optional_0_link`、`math_optional_1_field`。
- budget_exhausted 的 6 项：`elf_hongguang`（目标 `[79606837]`，2500 次扩展后 expansion_limit）、4 个 `case_*_unprotected`（同一 `[79606837]` 目标）、`math_field`（同时目标 `[64211118, 39138610]`，2500 次扩展耗尽；两个单独目标均通过）。这些是搜索预算内未找到真实路线，**不等于证明不可达**。
- 独立实验里 `[79606837]` 未列在 elf_s12 的 35 个 engine_verified 中，验收与独立结果一致。

---

## 三、规划器：保留贪心、实现 A* 与启发式比较

### 实现

- 保留 R7 风格 `greedy` best-first 的实现，输出准确标签 `greedy_best_first_goal_count`，没有在报告里把它叫 A*。
- 新增标准 A*：`f = g + h`，`g` 是动作代价累加（默认每步代价 `1.0`，支持 `step_cost`），堆按 `(f, g, id)`；维护 `best_g`，允许 lower-cost re-entry，重开计数 `reopened_lower_g`，过期节点跳过计数 `stale_skipped`；同时输出 `expansions/generated/stop_reason/plan_cost/best_h/heuristic_info` 等。代码：`r8/planner.py`。
- 启发式：
  - `goal_count`：未满足目标数（R7 基线）。
  - `h_add`：delete-relaxed 规划超图上的 additive 代价；对每个目标子代价求和，共享动作会被重复计入。
  - `h_max`：同一 delete-relaxed 超图上的 max 聚合，取子目标代价最大值。
  - 已研究和对照的概念：HAdd/HMax（Bonet & Geffner 2001，delete relaxation）、FF（Hoffmann & Nebel 2001，relaxed plan/helpful actions）、planning graph（Blum & Furst 1997 Graphplan）、regression planning；实现只落地了上述两个非平凡 delete-relaxed 启发式，FF 的 helpful action 和 planning graph/regression planner **未落地**，本文不把它们当成已实现。
- **下界性质**：`goal_count` 不是已证明可采纳下界（一个动作可能同时推进多个目标），`h_add` 因重复计数不是可采纳启发式；`h_max` 在标准 delete-relaxation 条件下通常偏保守，但本实现还叠了抽象状态近似，未证明对所有引擎语义都是严格下界。下面的比较是经验实测，不是“A* 保证最优”的证明。

### 规划器对比（每格：抽象扩展/墙钟，是否真实引擎通过；预算 1200 扩展 / 8s）

| case | greedy goal_count | A* goal_count | A* h_add | A* h_max |
|---|---|---|---|---|
| elf_pair | 203 / 0.07s / **[实测] 通过** | 1200 / 0.51s / 未解 | 1200 / 6.75s / 未解 | 737 / 8.02s / 超时 |
| elf_full | 478 / 0.51s / **[实测] 通过** | 1200 / 1.69s / 未解 | 250 / 5.63s / **[抽象] 解出，引擎失败** | 822 / 8.03s / 超时 |
| elf_22850702 | 1200 / 1.93s / 未解 | 1200 / 1.89s / 未解 | 310 / 5.96s / **[实测] 通过** | 734 / 8.01s / **[实测] 通过** |
| elf_87188910 | 1200 / 1.62s / 未解 | 1200 / 1.64s / 未解 | 708 / 7.00s / **[抽象] 解出，引擎失败** | 904 / 8.02s / 超时 |
| math_88021907 | 378 / 0.46s / **[实测] 通过** | 625 / 0.85s / **[实测] 通过** | 165 / 1.58s / **[抽象] 解出，引擎失败** | 435 / 3.14s / **[抽象] 解出，引擎失败** |
| math_64211118 | 1200 / 1.79s / 未解 | 1200 / 1.70s / 未解 | 144 / 1.59s / **[抽象] 解出，引擎失败** | 1082 / 8.05s / 超时 |

说明与诚实结论：

- A* + h_add 在 greedy 失败的 `elf_22850702`、`elf_87188910`、`math_64211118` 上扩展数显著减少，但其中 `elf_87188910`、`math_64211118` 的抽象路线被真实引擎判失败；`math_88021907` h_add/h_max 也是抽象解出但引擎失败。检查示例发现抽象路线走了另一张卡/另一条检索顺序，执行到实际提示时目标卡选择不可用/步骤语义不一致（如 `card_selection_target_unavailable`），说明抽象模型过近似仍导致规划器选出执行不可行的路线。
- 也有 A* 成功的案例：`elf_22850702` h_add/h_max 真实引擎通过，`math_88021907` A* goal_count 真实引擎通过；但 A* 不确保更快/更稳（`elf_pair` 贪心 0.07s 通过，A* 全部失败），符合任务中“不要求 A* 一定胜贪心”。
- 代码与完整数据：`r8/planner.py`、`r8/heuristics.py`、`r8_planner_compare/planner_compare.json`。

---

## 四、语义覆盖与通用修复

涉及文件：`semantics.py`、`semantics_lua.py`、`semantics_effects.py`、`plan_ops.py`、`plan_state.py`、`plan_effects.py`，以及抽取/解析/动作/执行支撑模块 `effect_common.py`、`effect_parse.py`、`effect_support.py`、`filters.py`、`filter_parse.py`、`procedure.py`、`mix_rules.py`、`semantics_merge.py`、`lua_v2.py`、`v2_text.py`。没有卡号/卡名特判。

已核查并覆盖（有测试或引擎路线证据）：

| 语义类别 | 代码处理 |
|---|---|
| 素材类型/种族/属性/等级/本家 setcode 过滤 | `filters.py` 解析并执行 `any_of`、`not_codes`、`setcards`、属性位、等级、攻击/守备、`normal_summoned` 等；Link/Xyz 不能当有等级素材（`has_level`） |
| 调整/非调整、同调素材类型 | `procedure.py` 与 `actions_extra.py`、`mix_rules.py`：tuner/non_tuner、额外卡组/主卡组怪、`AddSynchroMixProcedure` slot filters、`min_materials/max_materials`、混合/额外素材 OR |
| 连接召唤/连接值/区域 | Link 需要连接值合计且不同属性（`distinct_link_attributes`）；Link 不能表侧守备表示特召；EMZ/主怪兽区位置约束 |
| 等级变化、原等级/当前等级 | 抽象状态更新等级并用于素材检查；路线含 `level_change`（如 13597785、85976588）。原始等级与当前等级的未测边界记录为未覆盖，不宣称全覆盖 |
| 普通召唤/上级召唤/通召权/特召限制 | `normal_used`、`normal_summon_rights`、自锁/本回合额外卡组限制、释放/解放动作、`can_ss` 状态；测试与路线覆盖 |
| 发动次数限制/同名限制/自身排除 | 共享 `count_limit_group` 与 `trigger_exclude_self`、`trigger_self_only`；卡片效果 ID 计数限制进入状态/动作过滤 |
| 代价 | `ReleaseGroup`（可选自身、默认怪兽区）、送墓、除外、卡组代价（同卡号）、回手/丢弃、LP gate、EMZ 空条件、`cost_detach` 超量去素材（从实际叠放素材移除） |
| 触发条件 | 召唤/特召事件、`BE_MATERIAL`（融合/同调/超量/连接类型掩码）、攻击力阈值、种族/setcode 过滤、自身单卡条件、阶段/连锁事件拒绝 |
| 后场/墓地/除外资源 | 表侧魔陷 `faceup_szone`、盖放 `set_szone`、发动/放置/盖卡；墓地回收/特召、除外区计数、手牌/卡组计数 |
| 超量/连接行动 | 超量召唤与去素材、连接召唤与素材/区域；`set`/`activate`/`place` 行动 |
| 自锁/持续时间 | `locks.py` 维持通常召唤/特召/发动锁定，区分 permanent/turn（状态/路线输出中保留） |

已确认的未知/不完整语义（标为 `semantics_unsupported` 或跳过/过近似，不伪造成功）：

- `92422871`（电子界无效亚龙）的融合程序在 `math_36521307` 中直接分类 `semantics_unsupported`，未生成假路线。
- `61245672`（解码语者·炽热之魂）的 LP 门槛快速特召通过 `lp_gate` 标记为未知/跳过，避免抽象过近似；nine 环境里 3 个抽象可达但引擎未通过的目标都与它或目标缺口有关。
- 源文件缺失：耀圣语义 scope 38 张卡中 4 张 `cards_missing_source`（2971090、4035199、4179849、4392470），斩机 scope 也有 4 张缺源；不代表失败，但限制了这些副卡的效果覆盖。
- 原始等级 vs 当前等级、部分连锁/阶段触发、某些条件分支只取合并后的过滤条件；`_sel_score` 现在偏向较少过滤键避免 V2 合并过约束，但仍标记为近似路径。
- 未从语义缺席断言“不可达”；本报告里的失败分三类：抽象模型找不到、抽象可达但引擎失败、预算耗尽。

本轮通用修复摘要（均在冻结前完成并有测试覆盖）：

1. `effect_parse.resolve_text` 递归展开（深度 3 + visited），`slice_labeled` 支持 V2 圆括号 `if (ct == N) then`，`overlay_cost` 从块标签解析 `RemoveOverlayCard(tp, ct, ct, ...)` 数量；raw/V2 标签捕获与合并。
2. `lua_v2` 文本生成 `UnOp(not)` 输出加空格，修复 `not c:IsCode(...)` 解析；`semantics_merge` 合并 `cost_detach`/布尔标记并按过滤键数量选择较宽松分支。
3. 过滤器补 `any_of`、`sequence_eq/ne`、`is_not_tuner/requires_non_tuner`、攻击/守备比较、`GetBaseAttack` 阈值、`summon_type_normal`、`IsCode` 取反、Link 无等级处理。
4. 程序/动作：混合同调素材槽过滤与数量边界；连接不同属性检查；Link 表侧守备拒绝；Xyz 素材等级 `has_level` 限制；`Duel.SendtoDeck(... LOCATION_EXTRA)` 自身回额外卡组；超量去素材代价 `cost_detach`。
5. 触发：`EVENT_BE_MATERIAL` 事件携带 `(event, material, result)` 并在当前事件上核对自身单卡/结果过滤；`requires_emz_empty`、`lp_gate`、`trigger_exclude_self` 等。
6. 代价与限制：释放选择组允许自身、墓/卡组/手牌代价来源、共享发动次数组、EMZ/LP 条件；`select_candidates`、超量素材/等级/状态键同步。
7. 目标与执行器：目标扩展 `set_szone`/`backrow`；执行器未来连锁不抢当前 `SELECT_IDLECMD` 的快速效果，`SELECT_OPTION` 默认首项，`PlanExecutorBase` 拆分公共处理；见 `executor.py`、`executor_base.py`、`executor_select.py`。
8. 自动测试：新增 15 个 R8 测试，覆盖过滤/程序/触发/代价/V2/A* fields+engine/目标枚举/修理/连锁/战术/隔离/冻结/条件检查/扩展/迁移；原 82 个回归 + 15 新测试 = 97 个全部通过（142.8s），拆分测试文件后 R8 15 个单独复跑通过。

---

## 五、反例修复流程

实现：`r8/repair.py` → 抽象规划 → 候选计划 → 真引擎逐步执行 → 记录第一个失败 `position/reason/expected_step/available` → `analyze_failure` 分类 → `ConstraintSet` 添加局部失败约束（不写卡号特判）→ 重新规划并再次执行，最多 `max_repairs` 次。失败的局部约束只在当前目标/尝试内使用，不外推到语义规则；能证明的通用规则才回写语义模块。计数器输出 `repairs`、每次 `attempt`、诊断类别、约束列表。

实测（同一 `elf_candidate`、starter `64491754`、120 个 1/2 目标，1000 扩展 / 4s / 最多 2 次修理）：

| 设置 | 引擎通过 | 抽象可达但引擎失败 | 预算耗尽 | 耗时 |
|---|---:|---:|---:|---:|
| 关闭 repair (`r8_independent/elf_64491754`) | 19 | 13 | 88 | 20.81s |
| 开启 repair (`r8_repair_elf_64491754`) | **32** | **0** | 88 | **23.15s** |

- 13 个修复成功的行全部是 1 次修理即可成功：初始计划在步骤 5/6 的 `SELECT_IDLECMD` 需要 `recover actor=56651978 effect=e4`，但引擎可用动作只有 `summon/mset c12375297` 或 `to_ep`；诊断 `action_not_available_at_engine`，约束屏蔽该具体步骤后重新规划得到 9–12 步计划并通过真实引擎。时间代价 +2.34s（20.81→23.15s），通过率从 32/120（只算 engine_verified 为 15.8%；含 abstract-only 为 26.7%）提升到 32/120 engine_verified（26.7%）。
- 同一流程对 `math_candidate` 15 个单额外目标：关闭时 13 verified /1 budget /1 semantics_unsupported，约 2.0s；开启 repair 仍 13/1/1，3.13s，无新增修理成功；说明修复流程通用但取决于抽象过近似导致的失败类型。
- 失败类别覆盖：`no_matching_action_at_step`（动作不可用）、`card_selection_target_unavailable`（选择目标不可用）、`plan_exhausted_goal_missing`（计划执行完目标缺卡）、`expected_selection_not_found`（模板/动作选择找不到）、`too_many_steps`、`expansion_limit`、`frontier_exhausted`、`semantics_unsupported`。资源/区域/素材/自锁等失败通过计划约束和语义修复混合处理，未用卡片特判绕过。

---

## 六、自动额外怪兽目标与扩展资源

### 目标枚举

- `targets.enumerate_targets` 使用卡组额外卡组多重集合计数，生成大小为 1/2/3 的组合时尊重副本数，重复卡在同组合内按副本上限生成，不永久排除任何卡。
- 15 个额外怪兽全列表（对应 `elf` 候选卡组额外卡组）：`5559570` 高傲自豪之耀圣诗-耀圣之诗、`5914858` 调狱神 朱诺拉、`22850702` 混沌之双翼、`33158448` 方程式运动员 电光赛道名将、`37675907` 加速同调士、`42302563` 狱花之大耀圣 鹤望兰、`50954680` 水晶翼同调龙、`60465049` 念力终结处刑者、`73580471` 黑蔷薇龙、`78693036` 咒雷神 折罗、`79606837` 虹光之宣告者、`84815190` 鲜花女男爵、`87188910` 饥鳄龙 古鱼龙、`93125329` 金云兽-马龙、`98506199` 风飞马@火灵天星。
- 组合数校验（单元测试）：15 个不同额外怪兽 -> 单卡 15、双卡 105、三卡 455；含重复副本测试验证 `(1,1)`、`(1,1,2)` 等组合保留、`(2,2)` 不发生超副本。

### 逐起点/逐目标结果（独立实验，hybrid 语义，greedy goal_count）

| sweep | 目标数（1/2/3） | 真实引擎通过 | 抽象可达但引擎失败 | 预算耗尽 | 其他 | 墙钟 |
|---|---:|---:|---:|---:|---:|---:|
| `elf_s12`（13597785，1+2） | 15/105/0 | 35 | 0 | 85 | 0 | 36.01s |
| `elf_s3`（13597785，3） | 0/0/455 | 9 | 0 | 446 | 0 | 110.94s |
| `elf_59581480`（1+2） | 15/105/0 | 36 | 0 | 84 | 0 | 20.0s |
| `elf_56651978`（1+2） | 15/105/0 | 0 | 0 | 0 | 120 abstract_model_not_found | 2.0s |
| `elf_64491754`（1+2） | 15/105/0 | 19 | 13 | 88 | 0 | 20.81s |
| `elf_64491754` + repair | 15/105/0 | **32** | **0** | 88 | 0 | 23.15s |
| `elf_97556336`（1+2） | 15/105/0 | 0 | 1 | 0 | 119 abstract_model_not_found | 2.03s |
| `elf_70488851`（1+2） | 15/105/0 | 0 | 0 | 0 | 120 abstract_model_not_found | 2.01s |
| `elf_25661743`（1+2） | 15/105/0 | 0 | 0 | 0 | 120 abstract_model_not_found | 2.34s |
| `math_36521307`（1） | 15/0/0 | 13 | 0 | 1 | 1 semantics_unsupported | 2.0s |
| `nine`（1/2/3） | 5/10/10 | 8 | 3 | 14 | 0 | 4.22s |

注：三额外的完整 455 全跑只对核心起点 13597785 做了；其余 6 个起点只跑了完整 1+2（各 120 个目标），三额外对它们**未覆盖**，列为未完成范围。每目标完整结果（目标码、计划、执行轨迹、失败位置、最终快照）都在 `r8_results/r8_independent/<sweep>/targets/*.json`，汇总在 `summary.json`。分类定义与结果对象字段在 `r8/targets.py` 和 `r8/runner.py`。

- `math_36521307`：单目标 13/15 通过：`88021907` 块斩机 算子拉普拉斯、`85692042` 块斩机 算子达朗贝尔、`68934651` 防火龙·暗流体、`64211118` 防火龙·暗流体-新电磁泄密风、`61668670` G石人·水晶心、`60303245` 转生炎兽 独角兔、`59859086` 飞溅闪屏法师、`52698008` 电子界小男巫、`46947713` 转码语者、`39138610` 协心代码语者@火灵天星、`30342076` 连接解码员、`24842059` 连环栗仔球、`13203964` 完美电子多元驱动蛇·神龙；`92422871` 电子界无效亚龙 → `semantics_unsupported`；`16926971` 防火剑刃龙 → `search_budget_exhausted`。
- `nine`：5 个单卡全部通过（`88021907`/`85692042`/`61245672` 炽魂/`59859086`/`24842059`）；双卡通过 `24842059+85692042`、`24842059+59859086`；三卡通过 `24842059+59859086+85692042`；3 个抽象可达但引擎失败（都涉及 `61245672`，失败 `plan_exhausted_goal_missing`），其余 14 个预算耗尽。超阶乘准备路线 `math_set_fact`（盖放 `87804365`，5 步，前场 `85692042`）引擎通过。

### 非额外终场资源自动扩展

- `targets.extension_resources(facts, scope)` 从语义层的表侧魔陷/通常魔法、手牌保留效果/连锁资源推导候选，不硬编码卡名：对耀圣 scope 得到 `faceup_szone_candidates=[24092792, 64491754]`，`hand_keep_candidates` 11 张（`13597785,14558127,23434538,42141493,56651978,59438930,59581480,70088809,85976588,94145021,97268402`）。
- 单额外后扩展（`r8_extension/extension.json`）：10 个引擎通过的自动单目标 × 4 个资源假设 = 40 个目标，**23 个引擎通过**；记录 23 个资源签名与 22 个 Pareto 签名（资源集合包含/后续可用效果过滤，不把“卡数更多”直接当成更强或卡差）。样本通过：`98506199+24092792`、`98506199+64491754`、`98506199+手牌13597785`、`84815190+24092792`、`84815190+64491754`、`84815190+手牌13597785`、`50954680+24092792`、`50954680+64491754`、`50954680+手牌13597785` 等；测试中手牌 `14558127` 样本均未通过。
- 双额外后扩展（`r8_extension_pairs/pairs_extension.json`）：自动 25 个已验双额外目标上，阶段 1 全部 25 个“双额外 + 2 张表侧魔陷”目标 **20 个引擎通过、5 个 expansion_limit**；对通过的 20 个目标再逐一加 11 个手牌保留候选（220 个目标）**3 个引擎通过、3 个抽象可达但引擎失败、214 个 expansion_limit**。通过的行包括完整 `[50954680, 84815190]+[24092792,64491754]+手牌56651978`（15 步）以及 `[42302563,98506199]`、`[42302563,73580471]` 加双魔陷+手牌 56651978（各 16 步）。
- 局限：单额外扩展只抽了 4 个资源假设（2 个魔陷 + 2 个手牌示例），不是 11×2 全笛卡尔积；对 6 个非 13597785 起点未跑双额外扩展；持续保留/冲突回溯只实现了阶段化的目标包含验证，没有通用完整“先冻结部分资源再继续扩展”的增量约束求解器。

---

## 七、耀圣：按起点记录的独立发现

`r8_starters/starters.json`，卡组 `耀圣_candidate.ydk`；初始合法动作由真实引擎 starter 快照（`p0_legal_choices`）产生；每行摘要为经过验证的 1/2/3 目标数、从已验证路线快照统计的共保留表侧魔陷/手牌/墓地资源数、可继续使用效果数；代表路线在 JSON 中。

| 起点 | 初始合法动作（真实引擎） | 验证 1/2/3 目标 | 共保留魔陷（验证样本） | 共保留手牌 | 代表可用效果数 | 失败/未发现原因 |
|---|---|---|---:|---|---:|---|
| 13597785 小红（耀圣之花诗 卢西娜） | `spsummon:c13597785:2:0`, `to_ep` | 10 / 25 / 9 | `{64491754:2}` | `{}` | 6 | 有完整路线；其余预算内未发现 |
| 59581480 小蓝（耀圣之波诗 狄娜） | `spsummon:c59581480:2:0`, `to_ep` | 9 / 27 / 0 | `{64491754:8}` | `{}` | 7 | 三额外未跑；其余预算内未发现 |
| 56651978 小绿（耀圣之风诗 蕾吉娜） | 仅 `to_ep` | 0 / 0 / 0 | `{}` | `{}` | 0 | `abstract_model_not_found` 120/120；当前抽象语义不能从小绿单卡起手启动 |
| 64491754 绿阵（耀圣之诗～回乡之平行体～） | `sset:c64491754:2:0`, `activate:c64491754:2:0:d0`, `to_ep` | 7 / 12 / 0（repair 开启后总 32 引擎通过） | `{64491754:7}` | `{}` | 8 | 无 repair 时 13 个双目标抽象可达但引擎失败；repair 后全部变为引擎通过 |
| 97556336 无垢者 米底乌斯 | `summon:c97556336:2:0`, `mset:c97556336:2:0`, `to_ep` | 0 / 0 / 0 | `{}` | `{}` | 0 | 119 `abstract_model_not_found`，1 抽象可达未通过 |
| 70488851 混绝狱神 比托利姆 | `activate:c70488851:2:0:d1160`, `to_ep` | 0 / 0 / 0 | `{}` | `{}` | 0 | `abstract_model_not_found` 120/120 |
| 25661743 绝解的狱神门-忒耳弥诺斯 | `sset:c25661743:2:0`, `activate:c25661743:2:0:d410587888`, `to_ep` | 0 / 0 / 0 | `{}` | `{}` | 0 | `abstract_model_not_found` 120/120 |

- 小绿单卡对照：`56651978` 单卡起手在真实引擎初始只有 `to_ep`（无怪兽/无效果启动），抽象规划也没有路线；因此与 13597785/59581480/64491754 等双卡/完整起点对照时，不能把“小绿不在手”与“小绿在手”的差异归因于隐藏代价，当前模型直接显示其单卡无启动。
- 所有被声明为通过的终场条件都取自同一路线、同一稳定时间点的真实引擎快照，`exec` 中保存 witness entries/trace；没有把分时点或未执行条件拼成终场。完整快照条件见 `r8_acceptance_results/targeted.json` 和独立 target JSON。

---

## 八、斩机与 nine 环境：通用性验证

- 真实卡组 `原神_candidate.ydk`，主线 `36521307` 圆武单卡起手：单卡额外目标 13/15 真实引擎通过，1 个预算（防火剑刃龙），1 个语义不支持（电子界无效亚龙融合程序）；没有斩机专用 searcher 代码。
- 已验证路线（`r8_routes/routes.json` / independent targets）：
  - `math_88021907`：圆武自跳检索西格马 → 西格马自跳 → 超量 `85692042` 达朗贝尔 → 去 2 素材检索 `17946349` 径武 → 通召径武 → 径武自跳复活西格马 → 达朗贝尔释放自身特召圆武 → 超量 `88021907` 拉普拉斯；8 步，引擎通过。
  - `math_64211118` 彩流体（防火龙·暗流体-新电磁泄密风）：9 步，引擎通过；同一 `math_36521307` 路径外另有 `[39138610]` 协心代码语者 9 步、`[68934651]` 暗流体 9 步、`[13203964]` 驱动龙 7 步、`[59859086]` 飞溅闪屏法师 3 步、`[24842059]` 连环栗仔球 2 步、`[46947713]` 转码语者 5 步。
  - 超阶乘准备 `math_set_fact`：真实引擎 5 步，前场 `85692042`，后场盖放 `87804365`；验收 `math_set` 也通过。
- nine 卡环境（`card_data.NINE` 九卡，`core.nine_spec`）先验证小规模：5 个额外目标 1/2/3 三元组合共 25 个，8 个真实引擎通过（含 `61245672` 炽魂单卡和 3 卡终场 `[24842059,59859086,85692042]`），3 个抽象可达未通过，14 个预算耗尽；具体 failed rows 在 `r8_independent/nine/targets/*.json`。
- 通用语义/算法迁移贡献：从耀圣到斩机只增加了通用机制：超量素材 `cost_detach`、超量素材 `has_level`、连接不同属性/连接值/表侧守备限制、self-to-extra、LP/EMZ/释放组代价、共享次数限制、事件触发过滤、目标扩展 `set_szone`/`overlays_contains` 等；没有为斩机卡号添加 searcher 分支。如果后续要求某些指定额外卡必须覆盖，目前 `92422871` 需要补融合程序语义、`16926971` 需要更高搜索预算/启发式，而不是加卡片特判。

---

## 九、Lua V2 独立贡献对照

三种模式完全独立运行，语义来源相互隔离：`raw_lua_only` 只读 raw Lua，`v2_only` 只读 V2 文档，`hybrid` 同时使用；`raw` 不读取 V2 文档，`v2` 不读取 raw Lua 作为语义补充；比较时都没有隐式回退（求解器执行 shell 统一使用真实引擎 raw Lua，这是执行源不是语义源）。`r8_v2_modes/v2_modes.json`。

| 模式/卡组 | 抽取耗时 | 峰值内存 | 效果数 | 含动作/条件/代价/目标过滤/次数限制 | 缺源卡 | 未知效果 | 抽象初始动作 | 测试目标引擎结果 |
|---|---:|---:|---:|---|---:|---:|---:|---|
| raw_lua_only / 耀圣 | 0.485s | 684 KB | 87 | 44/45/20/19/52 | 4 | 19 | 1 | 2/2 目标均通过（203、478 exp） |
| v2_only / 耀圣 | 0.741s | 5874 KB | 85 | 42/43/20/18/51 | 5 | 20 | 1 | 2/2 目标均通过（203、478 exp） |
| hybrid / 耀圣 | 1.285s | 6220 KB | 87 | 44/45/20/19/52 | 4 | 19 | 1 | 2/2 目标均通过（203、478 exp） |
| raw_lua_only / 斩机 | 0.490s | 721 KB | 84 | 50/49/27/26/55 | 4 | 12 | 6 | 2/2 目标均通过（378、1924 exp） |
| v2_only / 斩机 | 0.781s | 6297 KB | 77 | 49/46/27/25/53 | 6 | 10 | 6 | 2/2 目标均通过（378、1921 exp） |
| hybrid / 斩机 | 1.191s | 6673 KB | 84 | 50/49/27/26/55 | 4 | 12 | 6 | 2/2 目标均通过（378、1924 exp） |

结论：

- **[实测] V2 能单独支撑测试中的小红完整 combo 和斩机目标**：`v2_only` 三个模式中同样抽象解出并真实引擎通过，不存在“只能靠 raw 兜底才解出”的结果。
- **[实测] V2-alone 抽取效果更少**（耀圣少 2 个、斩机少 7 个），缺源卡更多，未知效果数量因缺源减少不能简单解释为覆盖更好（斩机未知 10 但效果 77，raw 未知 12 效果 84）。V2 解析耗时约为 raw 的 1.5–1.6 倍，峰值内存约为 6–9 倍（内存测量为 Python tracemalloc，不代表原生 Lua 引擎总内存）。
- **[实测] 本轮没有测到 V2 独有的可测量信息增量**；hybrid 在效果/条件/代价/过滤覆盖上与 raw 等价，规划和引擎结果相同，但抽取时间和内存更高。报告不据此断言 V2 在其他卡池无价值；只能回答本次实验范围内独立贡献未被证实。
- 未测/未证明：所有 14810 张全池抽取、V2 对 raw 的逐卡条件差异全集、复杂多 effect 合并边界；已在 `r8_v2_modes` 中保留每种模式自己的语义指标与搜索轨迹。

---

## 十、自动 tactic 依赖抽取

- 统一入口 `r8/tactics.py:extract_tactic(goal, spec, plan, exec_res, facts)`，输出：目标、开局需求（手牌/卡组/额外）、通用代价（从手牌/卡组/怪兽区支付、去素材、LP/解放等）、卡组需求与副本数、额外怪兽需求与召唤方法、通常召唤权消耗、特召次数、区域/位置需求、发动次数限制、自锁/回合限制、动作序列、结果状态、结果后仍可用效果。
- `r8_tactics/tactic_library.json` 已对全部独立实验 `engine_verified` 目标抽取 **83 条 tactic**；每条带 `source_dir`、`target_id`，可从路线自动复盘。
- 依赖分析（`r8/tactics_deps.py`）：通过移除手牌/额外卡、减少卡组副本、移除关键额外来重新搜索并执行，分类为 `alternative_discovered`（发现替代解并在引擎通过）、`abstract_only_alternative_engine_failed`、`proven_necessary_within_abstract_model`（在给定抽象模型和预算下穷尽 frontier 失败）、`unknown_within_budget`。四个被分析路线：

| 路线 | 测试变化数 | 结果摘要 |
|---|---:|---|
| `elf_full` | 7 | `12375297` 2→1 发现替代解且引擎通过；`64491754` 2→1 发现替代解且引擎通过；`12375297` 2→0 抽象模型内证明必要；`64491754` 2→0、移除额外 `42302563/50954680/84815190` 均为预算内未知 |
| `elf_22850702` | 5 | `12375297` 2→0 抽象模型内证明必要；其余 4 个变化预算内未知 |
| `math_88021907` | 5 | 移除起始圆武、移除卡组西格马、移除额外达朗贝尔 在抽象模型内证明必要；径武移除/拉普拉斯额外移除预算内未知 |
| `math_set_fact` | 4 | 移除圆武、移除卡组西格马、移除达朗贝尔额外 在抽象模型内证明必要；超阶乘卡组副本 1→0 预算内未知 |

- 当前局限：只有 4 条路线做了依赖分析；`multiple_dependency_sets=false` 只因预算内没有找到第二套等价依赖集，不能证明唯一；`proven_necessary_within_abstract_model` 是抽象模型的穷尽结论，不等于真实引擎所有可能的必要（抽象模型漏掉的引擎效果无法被发现）；没有自动把依赖约束写回组卡生成器。可作为结构化 deckbuilding 候选约束，尚未验证为严格约束。

---

## 十一、跨起手迁移与模板复用

- 从 R8 独立路线 `elf_full` 的 15 步、47 个实际引擎 prompt 条目自动提取模板：提取 `template_count=42`、`unit_count=15`、选中模板 `C0` 47 条，提取耗时约 `0.0887s`（`r8_migration/migration.json`）。
- 变体由 `migration.make_variants` 自动生成：同起点换手牌、首个卡组需求 `12375297` 副本 2→1/0、倒序卡组、中心怪兽区占用、更换种子顺序、原始卡组。每个变体比较四种方法：`full_route_replay`（完整抽象计划重放）、`local_template_reuse`（模板条目执行）、`template_plus_replan`（模板后从真实快照反推抽象状态续规划）、`full_research`（全量重搜）。全部真实引擎执行。

| 变体 | full route replay | local template reuse | template+replan | full research |
|---|---|---|---|---|
| 同起点换手牌 | 失败步 9 `card_selection_target_unavailable` 0.05s | 失败，21/47 条目 `expected_selection_not_found` | 失败，续规划首步 `card_selection_without_pending_step` | **通过 17 步** 0.23s |
| `12375297` 2→0 | 失败步 2 `card_selection_target_unavailable` | 失败，3/47 条目 | 失败（frontier_exhausted） | 失败（同预算 frontier_exhausted） |
| `12375297` 2→1 | **通过 15 步** 0.078s | 执行完 47/47 但目标缺 `50954680`（0.023s） | 失败，续规划 800 扩展耗尽 | **通过 15 步** 0.186s |
| 倒序卡组 | **通过 15 步** 0.080s | 47/47 但目标缺 `50954680` 0.027s | 失败，800 扩展耗尽 | **通过 15 步** 0.752s |
| 中心区占用 | 失败步 0 `no_matching_action_at_step` | 失败 0/47，`too_many_steps` | 失败，800 扩展耗尽 | 失败步 0（同原因，抽象计划未适配占用） |
| 换种子顺序 | **通过 15 步** 0.260s | 47/47 但目标缺 `50954680` 0.062s | 失败，800 扩展耗尽 | **通过 15 步** 0.711s |
| 原始卡组 | **通过 15 步** 0.235s | 未运行（原实验只对变体跑模板） | 失败，800 扩展耗尽 | **通过 15 步** 0.637s |

- 关键发现：模板执行在多个变体上“47/47 条目全部消费”但最终前场只有 `[84815190, 85976588]`，缺少 `50954680`（该卡不在最终前场/墓地/除外/手牌），说明模板条目匹配只保证前缀//pt/编码命中，不能保证每步执行了原语义动作，模板复用目前不能当作可靠缓存单元。
- `template_plus_replan` 全部失败：模板阶段快照反推抽象状态后，保留未达成目标再搜仍为 800 扩展耗尽；`same_starter_diff_hand` 则在续跑第一步遇到 `SELECT_CARD` 无待执行步骤，提示模板前缀后的引擎提示与抽象继续协议未对齐。
- **未实现/未覆盖变体**（诚实列出）：`normal_used` 初始已用通召状态、`extra_optional_chain` 额外可选连锁、按指名组件/检索目标提前上手和缺组件的细分变体、卡组副本 3→2（本模板只消耗 2 张同名卡）。所以 §12 的变体矩阵只完成“换了手牌、首个组件副本 2→1/0、倒序、中心占用、换种子、原卡组”七类，模板/迁移结论限定在这七类。

---

## 十二、性能与规模

`r8_performance/performance.json`（抽象规划阶段与真实引擎阶段分开计时；均为本机单线程测时）：

| case | 语义抽取 | 目标生成 | 初始抽象动作生成 | 抽象预算网格（1000/5000/30000 × 1/10/30/60s） | 引擎节点预算网格（100/300/1000） |
|---|---:|---:|---:|---|---|
| elf_pair | 0.267s | 0.0027s | 0.00028s | 12/12 解出；例如 1000 exp × 1s 0.074s/183 exp | 三档均通过，prompt 数 79、步骤 12 |
| elf_87188910 | 0.229s | 0.0023s | 0.00016s | 6/12 解出；1000 exp 全 grid 因 expansion_limit 失败，5000/30000 在 1s 限时内 time_limit 失败，30/60s 成功 | 三档均通过，prompt 68、步骤 10 |
| math_88021907 | 0.657s | 0.0063s | 0.00099s | 12/12 解出；典型 0.1–0.7s | 三档均通过，prompt 56、步骤 8 |

- 目标生成成本很低（120 个目标约 `0.002–0.006s`；`elf_s12` 实测生成 `0.054s`），主要成本在规划扩展和真实引擎执行；`elf_s12` 多进程墙钟 36s，三额外 455 个（110.9s）是当前最大单次目标 sweep。
- 已实现：`runner.run_sweep` 支持 `workers>1` multiprocessing、逐目标 JSON 缓存与 `--force` 重算、resume（已存在目录跳过已完成 target），失败结果也保留；`plan_search` 输出抽象/墙钟时间与统计，`PlanExecutor` 输出执行时间、prompt/步骤数。
- 未测/未完成范围：没有跑全部 7 个起点 × 455 三额外（只有 13597785 全跑）；没有对 30k×60s 全组合做更大规模并行基准；没有把缓存序列化到外部存储之外；当前抽象搜索和真实引擎执行是两阶段串行，engine fallback/repair 只在修复实验中分开计时，未做在线混合调度。

---

## 十三、复现命令

所有命令在 worktree 根目录 `D:\others\yuginu\build\circular-v2-solver` 执行；`PYTHONPATH=.`，如 Windows 编码异常加 `PYTHONIOENCODING=utf-8`。MDPro3 只读使用 `D:/software/MDPro3`，不修改原安装和原卡组。

```bash
# 1) 独立目标 sweep（示例；多进程 worker 数当时未写入 summary，可用 --workers 8）
PYTHONPATH=. python -m experiments.circular_v2.r8.sweep_cli \
  --deck elf_candidate --starter 13597785 --sizes 1,2 \
  --out r8_independent/elf_s12 --mode hybrid --algorithm greedy \
  --heuristic goal_count --max-expansions 1500 --time-limit 6 --workers 8 --force

# 三额外全量
PYTHONPATH=. python -m experiments.circular_v2.r8.sweep_cli \
  --deck elf_candidate --starter 13597785 --sizes 3 \
  --out r8_independent/elf_s3 --mode hybrid --algorithm greedy \
  --heuristic goal_count --max-expansions 1000 --time-limit 3 --workers 8 --force

# repair 对比
PYTHONPATH=. python -m experiments.circular_v2.r8.sweep_cli \
  --deck elf_candidate --starter 64491754 --sizes 1,2 \
  --out r8_repair_elf_64491754 --repair --max-repairs 2 \
  --max-expansions 1000 --time-limit 4 --force

# 斩机真实卡组 / nine 九卡环境 / 验收条件
PYTHONPATH=. python -m experiments.circular_v2.r8.sweep_cli \
  --deck math_candidate --starter 36521307 --sizes 1 \
  --out r8_independent/math_36521307 --max-expansions 2000 --time-limit 8 --force
PYTHONPATH=. python -m experiments.circular_v2.r8.sweep_cli \
  --deck nine --sizes 1,2,3 --out r8_independent/nine \
  --max-expansions 2500 --time-limit 8 --force

# 2) 路线/扩展/比较/战术/迁移/起点/性能
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_routes
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_extension
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_extension_pairs
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_compare
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_tactics
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_migration
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_starters
PYTHONPATH=. python -m experiments.circular_v2.r8.experiment_perf

# 3) 冻结后验收（manifest 先由 provenance.freeze 生成；冻结后不改 r8 源码）
PYTHONPATH=. python -m experiments.circular_v2.r8.acceptance_runner \
  experiments/circular_v2/r8_results/freeze_manifest.json

# 4) 测试
python -m unittest discover -s experiments/circular_v2/tests -t . -p 'test_*.py'
PYTHONPATH=. python -m unittest \
  experiments.circular_v2.tests.test_r8_semantics_planner \
  experiments.circular_v2.tests.test_r8_planner \
  experiments.circular_v2.tests.test_r8_pipeline
```

## 十四、交付文件与结论边界

- 主要结果：`experiments/circular_v2/r8_results/` 下 `r8_independent/`（全部逐目标 JSON、summary）、`r8_routes/routes.json`、`r8_extension/extension.json`、`r8_extension_pairs/pairs_extension.json`、`r8_starters/starters.json`、`r8_tactics/tactic_library.json`、`r8_migration/migration.json`、`r8_performance/performance.json`、`r8_planner_compare/planner_compare.json`、`r8_v2_modes/v2_modes.json`、`r8_repair_elf_64491754/`、`r8_repair_math/`、`r8_acceptance_results/targeted.json`、`freeze_manifest.json`、`isolation_report.json`。
- 未宣称：完全语义覆盖、三额外对所有起点全跑、V2 在全池独立贡献、模板复用的可靠性、A* 启发式的最优下界证明、卡牌副本数优化的可直接投产。真实引擎通过的所有条件都来自 `exec` 快照和 `snapshot_check`；抽象结果单独标记，未混写为实测通过。
