# R22 资源约束有向超图与规划报告

## 1. 图定义

代码 `r22/graph.py`、`plan_state.py`、`plan_apply.py`、`planner.py`、`executor.py`、`repair.py`。

- 节点：按区域+资源类别（如 `grave:monster:lv4`、`mzone:monster:lv4`、`hand:spell`、`deck:card:<code>`、`constraint:effect_use:<key>`、`restriction:*`、`outcome:win/damage`）。
- 超边：一条局部战术；`inputs`（P 不消耗资源要求）与 `consumes`（C 消耗）分开，`outputs`（O 产出），`constraints`（限制/HOPT），`bindings`（B 对象绑定），并保留 detail/阶段/来源/root_safe/support/verification/conservation。
- 守恒检查 `conservation(tactic)`：统计消耗卡数与产出卡数，给出 `delta/balanced/note`；输入要求（不消耗）不计入消耗。非平衡边允许存在（特殊召唤、抽卡/检索、区域丢弃等），只作为警告不静默删边。

## 2. 三卡组超图统计

| 卡组 | 战术/超边 | 节点 | 平衡边/非平衡 | 限制边 | 多源边 | 胜源边 | 仅败源边 |
|---|---:|---:|---|---:|---:|---:|---:|
| 斩机 | 476 | 129 | 429/47 | 367 | 472 | 169 | 307 |
| 耀圣 | 285 | 111 | 260/25 | 240 | 279 | 10 | 275 |
| 英雄 | 173 | 94 | 154/19 | 116 | 165 | 14 | 159 |

## 3. 规划器语义

- `initial_state(spec)` 从真实种子根状态建立：手牌/卡组/额外/墓/除外/场上精确卡号计数、LP、通召权、已用效果、限制、伤害；不是固定牌序。
- `apply_edge` 检查：区域与数量、P 不消耗、C 消耗、generic_card 模式匹配、material_rule（含 unmodeled 拒绝）、HOPT/effect_use 未重复、自肃/攻击限制冲突、领域对象绑定与输出替换、`absent` 条件。
- 输出通用绑定（如 `*_generic`）用实际被消耗卡号替换，overlay 产出与 mzone 通用素材匹配；连接素材优先选非连接怪兽以匹配引擎实际选择顺序，避免规划出引擎无法实现的死路；通用素材要求若文本含通常召唤/攻守/等级/属性/种族等未完全建模约束（如 60303245 的素材限制）标 `unmodeled`，规划直接拒绝。
- `plan_to_goal` 最佳优先：优先级 `(-progress, depth)`，progress 含致死伤害、额外怪兽种类、场上攻击、目标资源；限制最大深度/节点/时间；返回 provenance（每步支持种子/轨迹、是否跨轨迹、是否用失败专属战术）。
- 目标谓词：`lethal`、`field_atk_min`、`damage_min`、`has_card`、`resource`、`level4_count_min`、`extra_deck_summoned`、`negate_available`、`all_of/any_of`、`grave_extra_types_min`。
- `executor.py` 将计划逐步还原为真实 ocgcore 操作，带 optimistic battle cap（按 `attack_profile` 查墓地额外种类攻击映射）、自动解决的 select 操作跳过（`ops_skipped`）、finish battle；执行返回 win/verified/ops_done/final_state/route。
- `repair.py` 将执行失败分类（missing_activation_condition、material_target_or_zone、fixed_order_or_zone、unmodeled_prompt_effect、goal_resource_shortfall、time_or_engine_limit 等），更新 trust（suspect/verified，不删除），加入 avoid 后重规划；记录每次尝试与 suspect。

## 4. 验证与失败证据

- 静态超图路径不是合法性证明：`executor` 在原 ocgcore 上执行并校验。
- 开发样例 seed14003：144 战术 DB 上规划 252 节点/0.265s 得到 9 步；执行 54/54 ops、135 engine steps、终局 LP [0,8000]、`verified=true`；12 次尝试中前 11 次失败覆盖 prompt_mismatch（放置/选择顺序）、op_not_available（素材未在合法卡位）、goal_not_met（暗流体仅 3000 攻，墓地额外种类不足），第 12 次成功；规划器与执行器的攻击档案条件化（墓地额外种类→最大攻击）才解决该失败。
- 正式 100 种子：R22 方法 0 胜，hyper 主要 plan_fail/执行 op_not_available/prompt_mismatch；repair 多在 planner_time_limit/exhausted/max_attempts。说明当前超图抽象还不足以稳定对应完整引擎提示/条件语义。
- 对象身份/HOPT/素材限制测试覆盖：见 `test_r22_core.py`（动态输出绑定、HOPT/ss restriction、签名错误合并反例、守恒、第三卡组、重放）。
