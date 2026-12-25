# R24 手牌资源冲突报告（16 类）

实现：`conflicts_base.py`（类型表、schema、匹配）、`conflicts_basic.py`（通召/额外通召/HOPT/目标耗尽/场面条件/额外自肃/区域占用）、`conflicts_cost.py`（锁、代价、特定身份代价、顺序）、`conflicts.py`（汇总与去重）、`action_model.py`（动作资源规格）。

## 1. 类型与字段

`conflicts_base.TYPES`（16 类）：

| # | 类型 | 含义 | 实现位置 |
| --- | --- | --- | --- |
| 1 | `normal_summon_contention` | 多张卡都要消耗通常召唤权，名额不足 | `conflicts_basic.slot_conflicts` |
| 2 | `extra_normal_contention` | 追加通召名额不足 | `conflicts_basic.slot_conflicts` |
| 3 | `hopt_contention` | 同名/同效果一回合一次共享，使用次数 > 容量 | `conflicts_basic.hopt_conflicts` |
| 4 | `deck_search_target_exhaustion` | 卡组检索目标不存在/被手牌占用 | `conflicts_basic.target_conflicts` |
| 5 | `deck_ss_target_exhaustion` | 卡组特召目标耗尽 | `conflicts_basic.target_conflicts` |
| 6 | `grave_target_contention` | 墓地目标竞争 | `conflicts_basic.target_conflicts` |
| 7 | `extra_deck_monster_contention` | 额外卡组同名怪兽数量竞争 | `conflicts_basic.target_conflicts` |
| 8 | `same_entity_repeated_as_material` | 同一实体被多个动作重复消耗 | `conflicts_basic.board_conflicts` |
| 9 | `zone_occupation` | 区域占用（格子不足） | `conflicts_basic.board_conflicts` |
| 10 | `empty_field_condition_conflict` | 先上怪会卡住空场条件效果 | `conflicts_basic.board_conflicts` |
| 11 | `attribute_race_lock_conflict` | 属性/种族限制冲突 | `conflicts_cost.lock_conflicts` |
| 12 | `extra_deck_restriction_conflict` | 额外卡组自肃冲突 | `conflicts_cost.lock_conflicts` |
| 13 | `activation_order_conflict` | A→B 合法但 B→A 不合法 | `conflicts_cost.order_conflicts` |
| 14 | `insufficient_hand_cost` | 手牌代价不足（候选代价少于需求） | `conflicts_cost.cost_conflicts` |
| 15 | `specific_identity_cost_insufficiency` | 特定身份（种族/属性/卡名）代价不足 | `conflicts_cost.cost_conflicts` |
| 16 | `same_card_as_cost_and_retained_resource` | 同一张卡既要当代价又要保留为资源 | `conflicts_cost.cost_conflicts` |

每条冲突输出：`type`、`entities`（相关实体 uid）、`actions`（冲突动作 `type/cid/name/eid/uid`）、`contested_resource`（如 `{normal_slots, extra_normal, capacity}`、`{hopt_key, uses, capacity}`、`{must_precede, blocked}`）、`avoidable_by_reorder`（重排能否规避）、`alternative_action`（已知替代动作）、`genuine_incompatibility`（真实不兼容）、`budget_limited`、`evidence`。去重键 `(type, actions, contested_resource)`；同名多实例从原始 `AC.enumerate_actions` 读取（不经过求解器同 cid 折叠），否则重复初动会被隐藏。

## 2. 虚拟场景证据

`virtual_experiments_r24.json` 中 23 个场景的 `conflict_types`：

- `normal_summon_contention`：A1（两个通召初动，无追加通召，`genuine=true`）、A2（加追加通召后仍有争用但两卡都能出场）、A4、A5（同名初动两份）、C1、G 用户手牌 G_C/G9。
- `extra_normal_contention`：A1、A2（`extra_normal=0` 时）、A4、A5、C1、G_C、G9。
- `hopt_contention`：B2（共享 HOPT 自跳，容量 1）+ G7（4 张同名共享 HOPT 手坑，`uses=4, capacity=1, genuine=true`）。
- `deck_ss_target_exhaustion`：D2（目标 D_B 在手里、卡组 0 张，`genuine=true`；D1 目标在卡组时无冲突且场面 2；D3 手 1 卡组 1 时无冲突、场面 2）。
- `deck_search_target_exhaustion`：A5（两份同名 A 通召后检索目标不足）。
- `empty_field_condition_conflict`：F1（先空场自跳 vs 先通召：顺序冲突 `avoidable_by_reorder=true`）、C1。
- `extra_deck_restriction_conflict`：F2（自肃锁与额外召唤冲突；但额外召唤仍可达，先出 Link1，`genuine=true` 且 `reorder` 可行）。
- `activation_order_conflict`：A3、B3/B4、C1、F1、G7 等，均 `avoidable_by_reorder=true, genuine=false`。
- `same_card_as_cost_and_retained_resource`：B3/B4/D4/G7 等（弃/送墓代价与保留资源）。
- 未在虚拟场景触发的类型：`grave_target_contention`、`extra_deck_monster_contention`、`same_entity_repeated_as_material`、`attribute_race_lock_conflict`、`insufficient_hand_cost`、`specific_identity_cost_insufficiency`（代码已实现，本轮场景未构造出触发）。

## 3. 真实卡组统计

`real_hands_r24.json` 自然样本（每手牌 `conflict_types` 计数，100/100/20 手牌）：

| 卡组 | 手牌数 | 有冲突比例 | 主要冲突类型计数 |
| --- | --- | --- | --- |
| 斩机 | 100 | 0.69 | 顺序冲突 55、检索目标耗尽 22、额外通召 20、通召竞争 20、额外自肃 16、同卡代价/保留 12、HOPT 7 |
| 耀圣 | 100 | 0.70 | 顺序冲突 52、同卡代价/保留 39、额外自肃 28、检索目标耗尽 20、HOPT 17、额外通召 4、通召竞争 4、区域占用 2 |
| 英雄 | 20 | 0.55 | 顺序冲突 10、同卡代价/保留 5、通召 1、额外通召 1、HOPT 1 |
| 冰结界 | 20 | 0.00 | — |
| 刻魔 | 20 | 0.95 | 顺序冲突 17、同卡代价/保留 15、检索目标耗尽 4、HOPT 4、通召 1、额外通召 1 |
| 白银城 | 20 | 0.90 | 顺序冲突 17、同卡代价/保留 14、HOPT 1 |
| 随风旅鸟 | 20 | 0.85 | 顺序冲突 15、额外通召 11、通召 11、同卡代价/保留 6 |
| 教导 | 20 | 0.75 | 顺序冲突 12、同卡代价/保留 4、检索目标耗尽 3、额外自肃 1、区域占用 1、通召 1、额外通召 1、HOPT 1 |
| 对击斗魂 | 20 | 0.85 | 顺序冲突 16、同卡代价/保留 8、检索目标耗尽 6、通召 2、额外通召 2、HOPT 2、卡组特召耗尽 1 |

观察：
- 顺序冲突在几乎所有卡组中占比最高，且全部 `avoidable_by_reorder=true`（先自跳/先发动再通召即可），这是“可重排规避”的典型。
- `genuine_incompatibility=true` 主要集中在通召/额外通召竞争（如随风旅鸟 11 次）与自肃（斩机 16、耀圣 28、教导 1）；这些不是顺序能解决的，需要放弃某张卡或换路线。
- `same_card_as_cost_and_retained_resource` 在耀圣/刻魔/白银城较多；其中部分条目的 `avoidable_by_reorder=true`（可先支付再用另一张），只有 `genuine=false` 的条目是提示而非硬矛盾；报告不做“扣分”解释。
- 未触发 6 类（同一实体重复素材、墓地目标竞争、额外同名竞争、属性/种族锁、手牌代价不足、特定身份代价不足）在 9 套卡组的 340 手自然牌中为 0 次；这是负面证据：要么这些卡组没这些结构，要么检测条件还没覆盖到（需要在后续用针对性卡组/情景补齐测试）。
