# R24 手牌状态模型与资源表示

实现：`experiments/circular_v2/r24/model.py`、`model_checks.py`、`transition.py`、`transition_diff.py`、`patch_r24.py`、`resources.py`、`action_model.py`、`capability_set.py`、`dominance.py`、`usage_tags.py`、`usage.py`、`provenance.py`、`status.py`、`semantic_status.py`。

## 1. 统一状态模型

`model.build_state(deck, hand, opts=None, strict=True)` 以五卡起手为输入：

- 卡组是多重集：`st.deck` 为 `{cid: count}`，初始 `deck - hand`；额外卡组 `st.extra` 为多重集。
- 手牌实体来自主卡组，`model_checks.validate_hand` 检查手牌多重集 ≤ 主卡组多重集；不足时 `strict=True` 抛 `ValueError` 并列出 `missing_from_deck`。
- 每个在区域中的实体是带 `uid` 的实例字典：`uid` 全局唯一，`cid`、`token`、`faceup`、`prov`、`origin_extra`、`set_turn`、`ready_same_turn`、`enter_turn`、`ident`。
- 区域：手牌 `hand`、主怪兽区 `mzone`（容量 5）、额外怪兽区 `emz`（1）、魔陷区 `szone`（5）、场地 `fzone`（1）、灵摆区 `pzone`（1）、墓地 `grave`、除外 `removed`；对手 `opp` 有 `mzone/szone/grave/removed/hand/deck`。link 怪在 `_setup_field` 时进 `emz`，其余进 `mzone`。
- `opts` 支持：`grave/field/banished/removed/opp_field/opp_szone/opp_hand/normal_used/extra_normal/used_hopt/locks/turn/phase/lp/turn_player`，用于构造指定场面、已用通召、自肃、对手回合窗口等。
- `patch_r24.install()` 包装 `r23.actions.enumerate_actions`：在 `pending` 为空、通常召唤名额 `>0`、主怪兽区未满时补入 `normal_summon` 动作；`capability.terminal_resources` 改为包含 `emz` 的终端资源判定。安装只在进程内生效，不改冻结文件。

## 2. 守恒与合法性检查

`model_checks.conservation(state, expected=None)` 返回 `{ok,total,expected,delta,violations}`：

- 总卡数（卡组+额外+双方场上/墓地/除外/手牌/对手卡组）等于 `initial_total`；容量不超限；卡组/额外计数非负；
- 所有区域实体 `uid` 不重复。
- `count_cards`、`zone_of` 提供计数与定位。

`transition.step(state, act, cap=2)` 对单个动作输出 `[{state, state_before, diff, events, action, act}]`；`transition_diff.diff` 给出 `moved/new/gone`（从哪个区域到哪个区域）、`deck_delta`、`extra_delta`、`opp_deck_delta`、`normal_used_delta`、`extra_normal_delta`、`hopt_added`、`locks_added`、`pending_added`、`flags` 变化、`drawn_delta`、`lp_delta`。事件钩子在 `triggers.collect` 之前捕获原始事件（`type/cid/uid/cause/count`）。

## 3. 动作资源规格（`action_model.describe`）

对 `enumerate_actions(state)` 的每个动作返回 `ActionSpec`：

| 字段 | 含义 |
| --- | --- |
| `preconditions` | 区域/条件前提（例如空场、手牌有特定属性、对手窗口） |
| `requirements` | 不消耗但需存在/展示的资源（例如展示手牌、要求另一张卡在手） |
| `costs` | 消耗：通召名额、手牌送墓/丢弃、解放素材、额外卡组资源 |
| `production` | 产出：检索、特召、场上怪兽、追加通召、终端干扰、墓地资源、抽牌 |
| `restrictions` | 自肃/锁：`cannot_attack`、`cannot_special_summon`、额外自肃 |
| `triggers` | 触发事件与待处理效果 |
| `provenance` | 来源卡 `cid/uid/eid/zone` |
| `timing` | 通常召唤/发动/触发/盖放等时机与先后约束 |
| `random` | 是否随机（`draw_random`、`mill_random` 等） |
| `resource_types` | 对应 8 类资源标签 |

8 类资源（`resources.RESOURCE_CLASSES`）：
- `consumable`：通常召唤名额、手牌代价、卡组目标、墓地目标、额外卡组同名；
- `reusable_identity`：卡名/实例（HOPT、同名一回合一次）；
- `state_condition`：空场、墓地为空、属性/种族在场、对手窗口；
- `mutually_exclusive`：自肃锁、额外卡组限制；
- `timing`：触发与发动顺序、待处理链；
- `convertible`：可从手牌转化为场上、可转成墓地资源等；
- `potential`：抽牌/随机堆墓等概率性资源；
- `random`：带随机标记的供给。

`resources.ledger(state)` 输出状态容量侧资源（通召名额、额外通召、区域空位数、手牌可用数、干扰数等），`demand_resource/supply_resource` 把需求/供给转成统一资源键。没有把资源折算成单一数值。

## 4. 手牌能力集 R_T(D, H, s)

`capability_set.capability_set(res, start_state)` 对搜索树每条记录做 `canon.canon_sig` 去重（保留最浅深度），`outcome(...)` 输出：

- 剩余手牌（`uid/cid/name`）、已用初始实体、剩余可行动手牌（重新枚举动作判断）；
- 场面（主怪兽区+额外怪兽区，含 `uid/cid/name/zone/prov`）、墓地、魔陷区、除外；
- 后续动作列表、通常召唤名额、已消耗卡组/额外卡组多重集、自锁、pending 数；
- 干扰列表、干扰数、保留手牌干扰列表/数量、坟场可用资源；
- `cap_items`（终端/额外/动作/场面价值/额外通召项集合）、`cap_count`、`actions_count`、`field_count/hand_count/usable_hand_count`、卡组剩余总数、空墓/空场标记、额外剩余数；
- `evidence_level="V0"`、`search_completeness`（complete/depth_exhausted/budget_exhausted）、`status`（`status.from_search` 多维状态）。

`predicates.py` 提供能力谓词：`started`、`field_value`、`two_same_level`、`extra_summon_possible`、`hand_terminal_potential`、`terminal_interaction`、`normal_slot_and_field`、`has_usable_hand`、`extra_normal_available`、`hand_interaction_count`、`retained_interaction_ge2`、`grind_resource`；`eval_predicate/eval_trace_predicate` 在单条记录上求值。

## 5. 偏序与支配剪枝

`dominance.dominates(a, b)`：a 支配 b 需要且仅需要以下保护条件不破坏：

- 锁集合不更差、空场/空墓条件不破坏（若 b 空场而 a 不空场则不可支配，反之不行）；
- 手牌/场面/墓地多重集超集，卡组/额外消耗不增（`_consumed_le`）；
- 干扰数 ≥、可用手牌 ≥、能力数 ≥、通常召唤名额 ≥、pending ≤、魔陷区/除外超集；
- 至少一项严格更优。

`pareto_frontier`/`partial_order` 用于输出前沿。`prune_validate.validate` 用独立玩具引擎穷举验证：3 个场景（`ns_or_ss_empty` 21 状态、`d_a_d_b` 5 状态、`ext_field` 26 状态），剪掉 10 对，反例 0。
注意：这只在这 3 个小场景验证，不构成全局无损证明。

## 6. 每张初始卡用途与来源图

15 类用途（`usage_tags.USE_TAGS`）：`independent_starter`、`indirect_starter`、`provides_field`、`provides_material`、`provides_search`、`provides_hand_cost`、`provides_specific_cost`、`provides_activation_condition`、`provides_reveal`、`provides_grave_resource`、`provides_extra_normal`、`protects_other_resources`、`provides_terminal`、`provides_support`、`backup_starter`、`followup`、`unused_but_useful`、`no_legal_use_found`、`blocked_by_conflict`（另有 `restricts`）。标签来自实现轨迹（`_record_uses(rec, uids)`：首动作/素材/解放/代价/检索来源/展示条件等），不是卡名静态表。

`usage.analyze_usage(res, start_state, max_records)` 聚合最优若干条记录的标签，输出每实体 `uses/used/used_in_records/budget_limited_unknown`；若求解因预算截断且实体未使用，`budget_limited_unknown=true`（未找到不等于没有用途）。

`provenance.build_graph(record)`：对记录每一步输出输入/输出（`_step_io`）节点，边来自动作的 `provenance`（来源卡 → 被影响的卡/区域）；`alternative_sources(records)` 从其它记录聚合同一产出的替代来源；`attach_alternatives` 合并进图。

## 7. 状态值域（`status.py`）

9 个状态：`verified_positive`、`abstract_positive`、`verified_negative`、`bounded_negative`、`unknown`、`budget_exhausted`、`semantic_unsupported`、`engine_error`、`disputed`。`classify(dims)` 输出 `{dimensions, statuses}`，维度含 `abstract`、`engine_level`、`engine_negative`、`search`、`semantic`、`disputed`、`engine_error`、`verified_positive`、`proof_negative`。`from_search(res, abstract_positive)` 把搜索截断映射为 `budget_exhausted`/`unknown`，不把截断当否证。

`semantic_status.card_semantic_status(cid)` 读取 `patches._semantics(cid)` 的逐效果 `status`（ok/partial/unsupported）与 `unmodeled`，卡级 roll-up：有 partial → partial；否则若全部 unsupported → unsupported；否则 ok。`fix_rows` 批量附加 `semantic_status/semantic_detail`。

## 8. 引擎等级（`engine_grade.py`）

- V0：静态语义计划（无引擎）
- V1：真实引擎提示里出现绑定到探针卡/实体的合法动作（标签前缀匹配）
- V2：该动作被执行（发动+代价/召唤；召唤类看选中标签+事件）
- V3：效果/连锁结算（`chain_solved` / `chain_disabled`；召唤类看 `chain_activate`+`chain_solved`）
- V4：预期资源进入预期区域/目标被无效（`zone_checks` 对快照逐项检查）
- V5：该资源随后被另一个已执行合法动作再次使用（后续选中标签匹配 `v5_patterns`；扫描范围从选中步到该卡连锁 `chain_end`，最多 14 步）

`grade(probe, run)` 输出每级布尔、`level`、`v5_hits/v5_offered`、`target_level`、`divergence`、`zone_checks`、`chosen_step` 等。
