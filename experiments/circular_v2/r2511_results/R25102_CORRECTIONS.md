# R25.10.2 证据审计与修正（R25.11 P0）

旧冻结结果保留。以下问题依据旧结果 JSON 与代码现状可复现，`r25102_audit.json` 保存机器可读值。

## 1. 语义与求解器修复

- 魏丝① cost 原为 `return_to_deck` 空 zones/空 filter，被`forward_costs._pay_one` 默认当作场上任意怪兽；现由`semantics_costfix._fix_costs` 设为 `zones=['HAND']` 且 `filter.setcards=[56]`（「光道」）。现在当前观测: `{"kind": "return_to_deck", "zones": ["HAND"], "self": false, "filter": {"setcards": [56]}, "count": 1}`
- 布幽① 原 `summon_self` move `from=['MZONE']`：从 HAND 发动时把场上一只布幽原地移到 MZONE，手卡布幽未动（no-op 状态）；现 `semantics_fix._fix_self_from` 将其改为 `from=['HAND']`。观测: from=`['HAND']`, unmodeled=`['negate_target']`（对象「那个效果无效」尚未建模，标记为 unmodeled）
- `formal_apply.apply_action_formal` 原先在魔陷从手卡发动时额外把同卡名第二张手卡也移入 SZONE（同一张卡消耗两次）；已删去该重复消耗块，并由 `test_spell_activation_does_not_consume_extra_copy` 校验区域中该 cid 总数恒等于起手数。
- 修复后严格模式路线库重建: `{"mode": "strict", "n_templates": 319228, "invalid_states": 0, "status_counts": {"EXHAUSTED_COMPLETE": 14, "DEPTH_BOUNDED": 4, "BUDGET_EXHAUSTED": 717}, "seconds": 119.83}`；无效模板 `invalid_states=0`（修复前 967）。

## 2. 峰值合并与支配判定（compare_routes）

- `summarize` 对每个 tag 取跨路线 `max`，`normal_unused_possible` 取 `any`，`max_hand_remaining/max_field_count/max_grave_light_fiends` 各自跨路线取最大；`dominance` 把这些来自不同路线的峰值当成同一终场比较，会给出不存在的联合状态支配。
- 冻结 `route_compare.json` 中 57 个配置存在「两个 tag 各自最大值不能由同一条路线同时达到」的峰值对（共 444 对）。例: hand=`A_one_keisheng`, config=`B_lurrie_only`, `value:next_turn`=1 与 `grave:banish`=1 无共同路线 ['r25102-fd2cd7043a7c', 'r25102-5259daf580b0', 'r25102-a779e61c4710', 'r25102-e945373cc774']。
- `dominance` 也不看求解器 `status`（EXHAUSTED_COMPLETE / DEPTH_BOUNDED / BUDGET_EXHAUSTED），预算截断路线可宣称支配完整穷举。
- 关系计数: `{"A_dominates_B=False": 10, "B_dominates_A=False": 7, "B_dominates_A=True": 3, "incomparable=False": 3, "incomparable=True": 7}`
- `_route_score = field*100 + hand*10 + min(grave,9)` 作为路线排序（`hand_search._select_routes`），属于人工启发式偏好，不是规则推导。

## 3. 计量口径混用与惰性卡范围

- `compare_routes.make_jobs`: `mode = 'cost_only' if hand_name.startswith('B_') else 'strict'`，B_ 起手允许惰性填充卡作为手卡代价，其他起手禁止；因此跨起手关系不是同一口径。
- `base_opts` 只把起手抽到的填充卡 cid 放入 `inert_cids`；牌组中未上手的填充卡没有通过 `forbid_deck_cids/forbid_extra_cids` 禁止，搜索/堆墓/除外目标可能命中填充卡。r2511 统一对所有填充卡设置 `inert_cids` 并禁止从卡组/额外取用。

## 4. count_prep 与离线证据脚本

- `count_prep.route_requirement` 把每步 `step['card']` 计入 `deck`，连手卡/场上发动源卡也算成卡组需求；实测 `%s` → deck=`%s`。
- `count_preparation.json` 的 `non_monotonic` 条目 14 个；其口径混用跨状态 `quick_capability_union`、`best_units` 最大值与超量手卡替换，不能归因到单卡数量变化。
- `r25102/p0_audit.py loads R2510_OUT and R25101_OUT (R25.10.1), not R25.10.2 artifacts`。
- 真实引擎 `engine_hand.verify_route` 只逐区域比较手牌/主怪兽/魔陷/墓地/除外，额外卡组单独记为 `engine_extra_zone`，不参与等价判定。

## 5. 未被旧证据覆盖的语义缺口（保留在 unmodeled）

- 布幽① `那个效果无效` 依赖目标选择与无效状态跟踪，当前形式状态无`negated` 字段；已标 `unmodeled=['negate_target']`，相关路线在引擎复验阶段按真实引擎结果处理。
- 路里① 为强制触发，语义 `zones=['MZONE']` 但 `tkind='grave'`、`events=['TO_GRAVE']`；正式状态使用事件触发窗口，不受 zones 影响。
