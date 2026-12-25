# TERMINAL_CAPABILITY_MODEL

## 统一模型 A(S,T,C)

`scorer/model` 的 R25 实现为 `experiments/circular_v2/r25/model.py:Capability`：

- 状态：`S`（场上/后场/墓地/手牌/除外/卡组/额外卡组，按 `ZONE` 和当前状态记录）。
- 时间范围：`T`（`timing`、`state`、`response_events`、`duration`、`uses`、`conditions`）。
- 对手公开状态/假设：约束层以 opponent events/targets 表示；自动发现层只用公开数量（如 `opponent_monster/szone/hand` 的通用上限），不读取隐藏手牌内容。

字段：`kind, card_id, card_name, effect_id, source, evidence, state, subtypes, conditions, response_events, timing, costs, resolution, target_zone, target_scope, target_count, duration, uses, resource_costs, dependencies, followups, state_changes, unmodeled, removal_subtype, negate_mode, negate_scope, hardness, attached_processing, activation_group, counted, multi_card, branchy, helper_traced, generated_from, raw_handler, tags, extra`。

状态枚举：`realized, activatable_now, conditional_on_event, needs_setup, opponent_dependent, random_dependent, abstract, engine_confirmed, unknown, refuted`。
证据级别：`V0_static_text, V0_raw_lua, V0_v2_ast, V1_index, V2_engine_offer, V3_engine_resolve, V4_engine_zone, V5_engine_reuse, manual`。

## 计数原则

- 一个独立阻抗行为 = 1 unit；同一效果无效+破坏/除外仍 1；多卡效果（破坏 2、清全场、同时送怪+魔陷、多目标送墓）仍 1，额外目标数只进 `potential_cards`。
- 发动无效 `activate`、效果无效 `effect`、召唤无效 `summon` 分开；硬康（附带破坏/除外）与软康分开；手坑与场上/墓地效果按 `extra.ranges` 分开。
- `discard`（削手）、`lock`（封锁）、`protection`（保护）、`recovery`（回收/后续）、`direct_win`、`burn` 单独计数，不折算为阻抗。
- 每个效果带 `activation_group`，同一 activation group 只计一次。
- 不产生任何统一加权分数；`compare_vectors` 只做严格包含/资源支配的偏序（`dominates/dominated_by/incomparable/equal`）。

## 约束求解

`constraints.py` 支持五种模式：`independent`（单效果上限）、`co_usable`（共享资源可共同使用）、`temporal`（顺序/前置/摧毁依赖）、`opponent`（需要对手事件/target）、`resolved`（含 `success=false` 的反例）。动作字段：`impedance, uses, costs, grants, requires_resources, event_options, provides_events, targets, targets_all, group, group_limit, destroys, disables, prereq, must_be_first, success`。

20 个虚拟案例 A–T 与独立穷举器 `virtual_verify.py` 在所有模式上一致（测试 `test_virtual_a_to_t_matches_independent_brute_force`）：
A/B/C/D = 3；E = 1 阻抗 + 1 削手 + 1 墓地封锁；F 3 独立/2 联合；G 3 独立/1 联合；H/I 1；J 独立/联合 3、时序/对手 1；K/L/M/N = 0；O 独立/联合 3、对手实现 0；P 可重复支付；Q 依赖生产；R 向量不可比；S 攻防按事件；T 强制对手触发。

## 局限

- `branch_ambiguity_ratio` 是任意 `IfStep/Cond` 粗粒度标记，不等于语义有歧义。
- 抽象执行与真实引擎证据分开；`V0_v2_ast` 不等于 `engine_confirmed`。
- 自动发现中的额外卡组素材/Link 箭头/区域/同调素材规则是抽象假设，详见 `TERMINAL_DISCOVERY_REPORT.md`。
