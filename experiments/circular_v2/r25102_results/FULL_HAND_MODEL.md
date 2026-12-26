# 完整手牌模型（R25.10.2 P1）

## 求解对象与输入

- 输入：具体卡组 `D`（`main` 与 `extra` 的具体卡号多重集，由 `decks.load_ydk` 或 `DK.build_component_deck` 产生）、具体 5 张起手 `H`、搜索预算 `(max_depth, max_expansions, time_limit, max_states)`。
- 求解入口：`experiments.circular_v2.r25102.hand_search.solve_hand(pool, deck, hand, opts, ...)`。它在当前 Python 进程内调用 `hand_patch` 包装后的 `r2510` 前向动作生成与状态转移，对状态做广度优先枚举。
- 输出：一个状态集合 `S`，每个状态 `s` 是抽象状态 dict（`hand/field/grave/banished/szone` 计数、`deck_req/extra_req`、`normal_used`、`hopt`、`locks`、`pending`、`steps` 等），以及预算内选出的路线记录 `routes`。

## 状态与资源边界

- 初始状态 `HST.init_state(deck, hand)`：把手牌 5 张具体副本放到 `hand`，通召未用，无 HOPT/锁。
- 副本上限：
  - `hand_opts` 把 `deck_avail = Counter(deck.main) - Counter(hand)`、`extra_avail = Counter(deck.extra)` 写入 `opts`。
  - `hand_enumerate_targets` / `forward_rules._deck_has` / `forward_costs` / `forward_extra` / `forward_fusion` 都按 `avail - deck_req/extra_req` 检查是否还有具体副本可用。
  - `hand_state.state_valid` 再检查非负、场上容量、`deck_req <= deck_avail`、`extra_req <= extra_avail`。
- 普通手牌代价/填充卡：`opts.inert_cids` 可把指定卡标成中性测试卡。`strict` 禁止其被移动/作为素材/发动；`cost_only` 只允许其作为代价/丢弃。默认不开启（真实卡组/真实卡牌全部按正常语义）。
- 状态去重与支配：
  - 去重键 `HS.state_key` = 完整玩法状态（各区计数、HOPT、通召、锁、pending、opening、deck_req、extra_req）。
  - 支配 `HS.dominates` 只在 `gameplay_key` 完全相同且一个状态的 opening/deck_req/extra_req 需求不多于另一个时剪枝；默认开启，`opts.disable_dominance=True` 可关；`opts.disable_merge=True` 可关状态合并。
- HOPT/锁/次数：来自动作的 `hopt/hopt_n/locks`，经 `formal_apply` 写回状态；重复同名次数共享同一 HOPT 键时第二张被阻止。

## 方向与停止

- 每个可达状态都是合法停止点（终场候选）。`route_cap` 决定记录多少条路线：按 `quick_capability_set` 数量、场上/手牌/墓地规模、深度排序并去重 profile。
- 可选目标 `goal`（例如 `goal_effect_legal(71593652, "e1")`）只用于筛选 `goal_routes`，不改变 BFS 可达性。
- 可固定前缀（`prefix`, `prefix_at_start`）用于对照“强制魏丝/强制路里”等路线；`prefix` 为子序列匹配，`prefix_at_start` 要求从首步按顺序匹配。
- 预算耗尽/深度截断在 `status` 中区分：`EXHAUSTED_COMPLETE`（穷尽且无 frontier 截断）、`DEPTH_BOUNDED`、`BUDGET_EXHAUSTED`。

## 跨回合状态推进（T0/T1/T2/T3）

- 抽象求解器本身只做当前回合可执行动作（不手工修改回合标记/墓地）。
- `engine_hand.advance_turns(deck, hand, route)` 用真实 `ocgcore`（`EE.Driver`）重放路线，然后连续推进：
  - 设 `turn_limit>=12`、`draw_count=1`、`opp_draw_count=1`，由引擎自己抽牌、切换阶段与回合。
  - 在真实 SELECT_IDLECMD 边界记录里程碑：T0=路线结束；T1=己方到回合结束；T2=对方主阶段；T3=下个己方主阶段。
  - 输出各区真实引擎快照与 trace，不通过手改 `normal_used/grave` 伪造跨回合。
- 已验证路线（`interrupt_routes.json`）均经 `EH.verify_route`：`executed/checks_all/zones_match_model` 全真；`advance_turns` 在 P7 天国之乱路线上返回 `ok=True`，T2/T3 观察抽牌（对手手牌 5→6、己方 5→6）。

## 真实引擎接口与已知限制

- 真实对局绑定：`r2510.engine_bind`、`r252.engine_exec.make_controlled_spec`、`r259.engine_choose`、`r255.engine_verify._zones`。
- 语义池必须用 `DK.fresh_pool()` 从当前语义代码重建动作，不能使用旧 `r2510_results/cache/sem_full.json` 的过期语义。
- 已知限制（均写入报告，不当作已验证）：
  - 抽象状态不建模对方场面/手牌（除干扰实验的真实引擎窗口外）。
  - 状态快照重建（`interrupt_rebuild`）只含区域/HOPT/通召/锁/禁用场怪；链结算后若出现未响应的待定触发提示，快照不包含该触发事件，标 `pending_trigger_prompt_after_chain_not_in_snapshot`。
  - 引擎验证与抽象能力分类是两套证据：引擎证明区域落点，能力标签来自动作/文本规则（`capabilities.py`）。
  - 抽象求解器没有内置跨回合搜索，也没有内置反向需求规划；P7 需求反查是独立查询。
