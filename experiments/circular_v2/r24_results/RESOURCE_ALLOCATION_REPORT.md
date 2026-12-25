# R24 五卡手牌资源分配与联合求解报告

实现：`solver.py`、`capability_set.py`、`dominance.py`、`predicates.py`、`usage.py`、`routes.py`、`routes_util.py`、`interference.py`、`interference_ops.py`、`virtual_scenarios.py`、`virtual_experiments.py`、`user_hands.py`、`real_hands.py`。

## 1. 求解范围（已声明）

- 输入：主卡组 40 张左右 + 额外卡组 + 指定 5 张手牌（虚拟卡组或真实 YDK），初始通常召唤名额 1、无场面（或 `opp_field` 对手窗口）。
- 抽象层：R23/R23.1 语义（`patches._semantics`）逐动作枚举 + `r24` 的 `patch_r24` 补充通常召唤与 emz 终端；深度 ≤4（虚拟默认 4，真实手牌默认 2/3）、节点预算 ≤100、`choice_cap` 1–2。
- 不使用任何已知路线、不走 scorer、不训练、不算胜率；已知卡线只用于验收（见 `frozen/acceptance_spec.json` 的 `known_legal_lines`）。

## 2. 求解器（BFS 基线 + 改进 DFS）

`Solver`（`solver.py`）：

- **BFS 基线** `bfs(start, depth, budget)`：按深度队列扩展，`canon_sig` 去重（已见且深度不更大则跳），记录每条新状态的能力集、动作序列、`trace`（含每步 diff/events）、`path_stochastic`。
- **改进 DFS** `dfs(...)`：
  - 动作优先级：`trigger` 0 → `extra_summon` 1 → `activate` 2 → `activate_place` 3 → `normal_summon` 4 → `tribute_summon` 5 → `set_trap` 6 → `skip_pending` 7，同级按 `cid/eid` 稳定排序；
  - POR：仅当「当前动作与上一步都是 `set_trap`、cid 不同、且排序键逆序」时跳过，并且若场上有响应 SET 的触发卡则关闭 POR（`_set_triggers_exist`）；
  - 转置表：`canon_sig`，已见状态若深度 ≤ 新深度则跳过；
  - 展开缓存：`(canon_sig, phase, turn_player, choice_cap)` → 去重后的动作列表，跨调用共享（`Solver` 实例内）。
- 同 cid 可互换实体在展开时按 `transition.dedup_key` 折叠：同 cid 的通常召唤/发动/额外召唤只保留一个代表，但多份同名实体在初始手牌仍各自保留 uid（`instance_id`），冲突分析从原始 `AC.enumerate_actions` 读所有实例，避免同名多个初动被折叠掉。

### 方法 A/B/C/D 对比（按要求逐项说明）

| 方法 | 状态 | 证据 / 说明 |
| --- | --- | --- |
| A 直接枚举 | 已实现（BFS、DFS） | 虚拟 23 情景 + 真实 340 手牌；5 副手牌上 DFS 与 BFS 签名集合 5/5 相同、节点 25.4 相同、耗时 33.0 vs 32.5ms |
| B 需求-供给候选生成 | **未实现为独立求解器** | 当前以 `enumerate_actions` 全量枚举 + `dedup_key` + 优先级排序替代。没有把需求/供给做前瞻匹配剪枝；负面含义：真实复杂手牌可能枚举大量无关动作（实测均值 23 节点、最大 64.6 节点在 depth3 下仍很小，故暂未成为瓶颈） |
| C 分配后定时（先分配资源再排时序） | **未实现** | 时序冲突已用 `conflicts_cost.order_conflicts`（比较 A→B 与 B→A 合法性）单独分析；求解器直接按动作序搜索，未做两阶段分解 |
| D 抽象 + 引擎反例精化 | 部分（单点） | `engine_validation_r24` 17 探针 + `engine_replay` 11 手回放作为抽象计划的引擎验证；发现的真实分歧：重型电子人 92895501 抽象枚举 0 动作而引擎 V5；回放 23 个计划动作匹配 18、缺 5（原因见 HAND_ENGINE_VALIDATION.md）。未形成自动“引擎反例→修抽象语义→重跑”的闭环 |

## 3. 用户 5 类手牌（虚拟卡 G 组）

`virtual_scenarios.USER_HAND_SPECS` 10 个手牌，`user_hands.run` 以 depth=4、budget=100、choice_cap=2 求解并做冲突/用途/反事实。结果（`user_hands_r24.json`）：

| 手牌 | 组成 | 最大场面 | 最大保留手坑 | 最大可用手 | 最大通召名额 | 冲突类型 |
| --- | --- | --- | --- | --- | --- | --- |
| G_A | 1 初动 + 4 不同手坑 | 1 | 4 | 5 | 1 | 顺序冲突、同卡代价/保留 |
| G_B | 1 初动 + 4 同款补点 | 2 | 0 | 5 | 1 | 无 |
| G_C | 5 个不同 1 卡初动 | 4 | 0 | 4 | 1 | 通召竞争、额外通召竞争、空场冲突、顺序冲突 |
| G_D | 1 初动 + 2 补点（场地/自由自跳）+ 2 手坑 | 3 | 2 | 5 | 1 | 顺序冲突、同卡代价/保留 |
| G_E | 1 初动 + 保护辅助 + 追加通召 + 2 手坑 | 2 | 2 | 5 | 2 | 顺序冲突、同卡代价/保留 |
| G6（A 无对手窗口） | 同 G_A，opp_window=False | 1 | 4 | 5 | 1 | 无（手坑无窗口可用） |
| G7（4 张同效果手坑） | 1 初动 + 4 张共享 HOPT 手坑 | 1 | 4 | 5 | 1 | HOPT 冲突（容量 1，4 次使用）、顺序冲突 |
| G8（补点终端） | 1 初动 + 4 终端补点 | 2 | 0 | 5 | 1 | 无；最小终端集=[补点,补点] 多项 |
| G9（备用初动） | 2 种初动 + 3 手坑 | 1 | 3 | 5 | 1 | 通召竞争、额外通召竞争、顺序冲突 |
| G10（保护辅助） | 1 初动 + 2 保护辅助 + 2 手坑 | 1 | 2 | 5 | 1 | 顺序冲突、同卡代价/保留 |

与用户构造理论的关系：模型不输出单一排序；它暴露了区分五类手牌所需的维度——G_A 保 4 手坑但场面 1；G_C 场面 4 但无手坑且通召/额外/空场多处冲突；G_B 场面 2 无保留；G_D/E 同时保留 2 手坑且场面 2–3（E 还有追加通召名额）；G7 说明“4 张同名手坑”不是 4 份独立干扰（HOPT 容量 1）。这与用户“A > D=E > B=C”的多维依据一致，但排序本身未写入算法。

## 4. 真实卡组能力与指定手牌

见 `ROUND24_REPORT.md` 第 15/16 条与 `real_hands_r24.json`。代表手牌（引擎回放同款）：

**斩机** 手牌：屋敷童、欢聚友伴·茸茸长尾山雀、相连相系-协“艾”-、斩机 圆武、防火防守者。
- 最佳抽象方案（depth=3）：1) 发动斩机 圆武 e1（手牌→主怪兽区；卡组-1×斩机 减武；自肃 `cannot_attack`；HOPT `g:36521307`）；2) 通常召唤 防火防守者（通常召唤权-1）。摘要：可执行=True，能力数=11，干扰=False，场面怪兽=2，结果数=84。
- 冲突：额外卡组自肃冲突（可重排规避=True，真实不兼容=True）；2 条发动顺序冲突（可重排规避=True，真实不兼容=False）。
- 初始卡用途：屋敷童/茸茸长尾山雀=被冲突阻塞；相连相系=提供场上怪兽/检索/墓地资源/终端干扰/后续/带来限制；圆武=独立初动+带来限制；防火防守者=提供场上怪兽。
- 引擎证据：`zhanji` 探针 V5，V5 命中 `activate:c27182739`。
- 未知：屋敷童/防火防守者语义 partial；深度/预算耗尽（未找到 ≠ 不存在）。

**耀圣** 手牌：耀圣之花诗 卢西娜、狱神影精-朱诺白化精、增殖的G、绝解的狱神门-忒耳弥努斯、幽鬼兔。
- 最佳抽象方案：1) 发动卢西娜 e1（手牌→主怪兽区；HOPT `g:13597785+EFFECT_COUNT_CODE_OATH`）；2) 通常召唤 幽鬼兔。摘要：可执行=True，能力数=7，干扰=True，场面 2，结果数=65。
- 冲突：2 条发动顺序冲突（均可重排规避）。
- 用途：卢西娜=独立初动/检索/后续；朱诺=后续/未使用但有用/未找到合法用途；G/狱神门=后续/未使用但有用/被冲突阻塞；幽鬼兔=提供场上怪兽/备用初动/后续。

## 5. 路线归因（P0-B）

`routes.analyze_routes(card, deck, state, depth, budget)` 对 `state` 中该卡的每个实例 uid 返回：

- `start_routes`：确定性的第一条动作必须使用该实例自身效果/召唤（`_is_starter_step`；通常/解放召唤需 `_summon_meaningful` 通过），且相对“去掉该卡的基线”有新增能力项或能力数提升；每条带 `trace/depth/cap_count/new_items_vs_baseline/gain_vs_baseline/alone_effective/conditional_on_other_hand/evidence`。
- `extension_routes`：该实例在后续步骤（step≥1）被使用且相对基线有增量。
- `baseline_without_card`、`search`（节点/截断）、`global_best_trace`（仅作参考输出，不作为该卡归因）。

前后对比见 `R231_CORRECTIONS.md`：旧 `hand_api` 对灰流丽（无 starter 角色）仍给 3 步天空侠 top_trace；新归因灰流丽 0 条路线，增援 1 条（增援→仿生人→仿生人），天空侠 2/2。

## 6. 未来干扰接口（P1）

`interference_ops.py` + `interference.py`：

- 通用干预：`negate_first_activation`（第一条发动动作的全部供给/锁/触发被移除后仍执行代价与区域变化）、`negate_first_monster_effect`、`banish_grave_card`、`nibiru_tribute_field`（全场面怪兽解放并生成资源）、`negate_second_action`。`negate_step(state, act)` 临时替换 `patches._VIRTUAL_SEMANTICS[cid]` 并恢复；`_explore(sv, state, depth, budget, negate_cid)` 做全效果无效。
- 每个场景输出：`effective/cap_count/terminal/field_count/field/remaining_hand/usable_hand_count/effective_paths/nodes/truncated`，以及相对 `none` 的 `delta_cap_vs_none`、`continued`（无效后是否仍有可执行路径）、`effective_paths`。
- 测试卡只在报告层映射到通用场景（`TEST_CARD_MAP`）：灰流丽→negate_first_activation；无限泡影/效果遮蒙者→negate_first_monster_effect；D.D.乌鸦→banish_grave_card；原始生命态 尼比鲁→nibiru_tribute_field；增殖的G→资源增加型，单独列出不映射减法场景。通用分析器不认卡名。
- 结果（`interference_r24.json`；真实 9 手牌 0 错误，耗时 1.37s）：
  - 虚拟 G_A：基础 能力 4/场面 0/无效首发动后 3（-1，可继续）；除外墓地 -1。
  - 虚拟 G_D：基础 5/场面 1/干扰 True；无效首发动、无效首怪兽效果、尼比鲁、无效第二动作均 -1，仍可继续。
  - 虚拟 G_E：基础 3；无效首发动 -1；除外墓地 0。
  - 虚拟 G9/G10：基础 4/3；多数干预 -1；尼比鲁 0 差但场面归 0。
  - 真实斩机 手牌 0（12 能力、场面 2、终端 True）：禁首发动 11，禁首怪兽效果 23（+11，见下），除外墓地 11，尼比鲁 2（仍可继续）。
  - 真实斩机 手牌 2：基础 11；禁首发动 2（-9）；尼比鲁 0 且不可继续。
  - 真实耀圣 手牌 0/1：基础 5/6，禁首发动 -2/-2，尼比鲁 -2/-2，可继续。
  - 真实英雄 手牌 0：基础 7，禁首发动 0 且不可继续，尼比鲁 0；手牌 1：基础 3，禁首发动 0 不可继续；手牌 2：基础不可执行。
- 限制：干预是“从初始状态重新搜索最优路线”，不是“固定一条路线条件化后计算损失”。因此会出现非单调（如斩机手牌 0 禁首怪兽效果后 12→23：禁用后最优路线改走另一分支）；报告如实保留该现象，不将其解释为增益。没有穷举所有窗口与所有对手手牌组合。
