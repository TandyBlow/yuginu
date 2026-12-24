# R24 手牌分析准备（R23.1 接口与 10 个初步用例）

实现：`experiments/circular_v2/r231/hand_api.py`、`hand_eval.py`、`hand_cases.py`；结果在 `hand_analysis_r231.json`。不输出手牌综合分（`no_hand_composite_score=true`），不把单张角色分相加成手牌强度。

## 1. 接口

所有接口接受卡组名、`.ydk` 路径或卡组 dict（`hand_eval.load_deck`），状态 `state` 支持 `hand`、`grave`、`field`、`banished`/`removed`、`opp_field`、`normal_used`、`extra_normal`、`used_hopt`、`locks`（`hand_eval.build_state`）。

| 函数 | 输入 | 返回（结构化） |
|---|---|---|
| `analyze_card(card, deck, state=None)` | 卡号、卡组、可选状态 | 卡号/名称/角色/证据/静态信息/上下文；有 state 时加 `state_eval`、`conflicts`；`explanation` 为中文解释 |
| `find_start_routes(card, deck, state=None)` | 同上 | `roles` 中 starter 角色、对应 evidence、`state_trace`（状态评估最高能力轨迹） |
| `find_extension_routes(card, deck, state=None)` | 同上 | `roles` 中 extender 角色、对应 evidence、`state_trace` |
| `compare_card_effects(card_a, card_b, deck, state=None)` | 两张卡、卡组、状态 | `shared_roles`、`only_a`、`only_b`、两侧 contexts（不合并成单一结论） |
| `compare_card_identity(card, deck, overrides)` | 卡号、卡组、身份覆盖（type/atk_raw/def_raw/level_raw/race_id/attr_id/setcode/name/desc） | `base_roles`、`variant_roles`、`only_base`、`only_variant`；虚拟变体只在内存注册，finally 清理 |
| `analyze_resource_conflicts(hand, deck, state=None)` | 手牌列表、卡组、状态 | `conflicts`（重复、HOPT 重复、通常召唤争用、active locks、同名）、`effective`、`max_cap`、`top_trace`、`top_capability` |
| `explain_role(card, deck)` | 卡号、卡组 | 角色代码到中文说明的字符串（`ROLE_ZH`），不使用人工强度词 |

`analyze_card` 的 `state_eval` 来自 `hand_eval.evaluate`：对给定手牌做 `explore(depth=3,budget=150)`，并可与移除该卡的基线比较；`card_best` 记录 `improves/gain/new_items/trace`，不改变 `analyze_card` 的静态角色。

## 2. 样例环境（6 个）

`hand_analysis_r231.json` 中 `sample_envs`：

| 环境 | 手牌 | effective / max_cap / nodes | 观察 |
|---|---|---|---|
| zhanji | `[36521307, 16360142]` | true / 13 / 75 | 通常召唤争用 `[16360142, 36521307]` |
| yaosheng | `[13597785, 59581480]` | true / 4 / 22 | 未检测到冲突 |
| hero | `[40044918, 32807846]` | true / 4 / 32 | 未检测到冲突；检索+通常路线 |
| icebarrier_built | `[18319762, 9396662]` | true / 2 / 11 | 通常召唤争用 `[9396662, 18319762]` |
| fiendsmith | `[2463794, 57774843]` | false / 0 / 1 | 当前状态没有有效展开；保留为负例 |
| labrynth | `[2347656, 2511]` | true / 1 / 3 | 低速辅助/终场路线 |

## 3. 10 个初步 R24 用例

| 用例 | 卡组 | 手牌 | effective / max_cap / nodes | 轨迹类型（最高能力） | 结构化发现 |
|---|---|---|---|---|---|
| h01_one_starter_4_bricks | zhanji | 36521307,94145021,57160136,3723262,30118811 | true / 12 / 150 | normal_summon,activate,activate | 预算耗尽；通常召唤争用；五卡联合能力 |
| h02_two_starters_contest_normal | zhanji | 36521307,16360142 | true / 13 / 75 | activate,activate,trigger | 通常召唤争用 |
| h03_starter_plus_legal_extender | zhanji | 36521307,16360142 | true / 13 / 75 | activate,activate,trigger | 同 h02，保留为不同语义标签对照 |
| h04_starter_plus_mismatched | hero | 40044918,14558127 | true / 3 / 8 | normal_summon,trigger,activate | 通常召唤争用；灰流丽作为对方/手牌条件 |
| h05_starter_two_same_name | zhanji | 36521307,36521307 | true / 11 / 37 | normal_summon,activate,trigger | duplicate_cards + HOPT duplicate (`g:36521307,g:36521308`) |
| h06_pseudo_plus_usable_cost | icebarrier_built | 18319762,9396662 | true / 2 / 11 | normal_summon,activate,trigger | 通常召唤争用；cost/路径可用 |
| h07_pseudo_plus_harmful_cost | icebarrier_built | 18319762,23950192 | true / 1 / 7 | normal_summon,activate,skip_pending | 通常召唤争用；能力低于 h06，显示代价/路线差异 |
| h08_search_targets_in_hand | hero | 32807846,40044918,14558127 | true / 4 / 37 | normal_summon,trigger,activate | 检索目标/手牌路线；通常召唤争用 |
| h09_deck_targets_in_hand | icebarrier_built | 18319762,9396662,23950192 | false / 0 / 1 | 无 | 当前手牌/状态没有有效展开，保留负例 |
| h10_five_bricks_combine | icebarrier_built | 9396662,50088247,23950192,23950192,18319762 | true / 5 / 30 | normal_summon,activate,activate | duplicate_cards；通常召唤争用；五卡结合产生能力 |

h01 的 `budget_exhausted=true`（150 节点）是明确的截断标记，不应把 150 节点的结果当作“已穷尽五卡所有路线”。h09 的 `effective=false` 同样只表示当前深度/预算内无可达有效动作。

## 4. 查询示例

`query_examples` 已对 zhanji 生成 7 个接口的实际输出；`explain_role(36521307, 'zhanji')` 返回中文角色说明（starter_direct、extender_pre/post/any、search_access、engine_piece、material_for_extra、terminal_resource、normal_summon_body 等），不含手牌综合分。

## 5. R24 建议

1. 把 `hand_eval` 的状态字段与 R23.1 的角色/上下文统一成公开 schema，先稳定手牌、墓地、场上、除外、对方场面、HOPT、锁和通常召唤状态；不要先引入综合分。
2. 对 `h01`/`h05` 这类五卡或同名手牌增加“部分展开/截断”输出：分别报告已找到的最高能力、预算耗尽、尚未探索的分支；避免把 150 节点截断当成定论。
3. 补齐手牌互动与连锁触发（对方手坑/灰流丽、无效/破坏、盖放回合、锁与额外通常）；这比在现有模型上叠分数更能减少误判。
4. 增加 `find_start_routes`/`find_extension_routes` 的路径级返回：每步动作、资源前后快照、依赖的搭档/目标卡号、为何不可用（缺目标/缺墓地/通常已用/预算耗尽），并保持中文 `explain_role` 与结构化字段一一对应。
5. 保留 `no_hand_composite_score` 约束；若 R24 需要比较手牌，使用角色集合/能力集合的偏序与缺失项，而不是未经用户要求的人工权重。
6. 将 `h05` 的 HOPT 重复、`h01` 的预算截断、`h07` 与 `h06` 的代价差异做成回归测试，防止后续优化丢掉这些边界。
