# 卡片角色定义 V2（R23.1）

本定义以 `experiments/circular_v2/r23/` 的语义解析为输入、以 `experiments/circular_v2/r231/` 的状态探索与能力判定为执行，不以 `r23/roles.py` 旧静态分类为真源，也不使用人工强弱分、人工权重或卡名/卡号分类特判。

## 1. 基础对象与判定量

- 输入：卡牌 `cid`、卡组 `D`（主卡组/额外卡组列表）、初始状态 `s`（手牌、场上、墓地、除外、额外、通常召唤是否已用、额外通常召唤次数、锁、HOPT 等）。对应 `contexts_v2.make_context(name, cid, deck, partner)` 与 `hand_eval.build_state`。
- 语义：`patches._semantics(cid)` 返回效果列表，每个效果含 `demands`（代价/条件）、`conditions`、`supplies`（检索、召唤、送墓、抽卡、除去、锁等）、`locks`、`trigger_events`、`trigger_subject_self` 等；字段来自 R23 解析器（`effect_parse.py`、`effect_req.py`、`effect_supply.py`）及运行时只读补丁。
- 状态图：`explore_v2.explore(start, depth, budget, choice_cap)` 从状态枚举合法动作，克隆状态并生成 `records`；每条记录有 `trace`（动作及新增/移动卡号）、`metrics`、`capability`、`stochastic`。
- 能力：`capability.capability(s)` 返回
  - `terminal`：终局/限制类资源（`TERMINAL_SUPPLY` 与 `cap_extra.terminal_resources`）；
  - `extra`：额外卡组中由 `_extra_effectful` 判定的有效果额外怪兽；
  - `actions`：当前状态下有效动作，激活效果必须通过 `_effective_action_supply`；
  - `field_power`：特殊召唤产生的有效果怪兽或攻击力 ≥2500 的效果/额外怪兽；
  - `extra_normal`：是否还有可用的额外通常召唤有效目标；
  - `cap_count = len(terminal)+len(extra)+len(actions)+len(field_power)+(extra_normal?1:0)`。
- 基线比较：`role_context.run_context` 先对含卡状态 `s` 探索，再对移除该卡的基线 `s0` 探索；`_best` 从含卡记录中筛选“不是 stochastic、`capability.effective`、且 `_uses_card` 为真”的记录，计算相对基线的
  - `gain = r.capability.cap_count - baseline_max_cap`
  - `new_items = len(_cap_items(r.capability) - baseline_items)`
  - `improves = new_items > 0 or gain > 0 or (r.capability.effective and not baseline_effective)`。
- `_uses_card`：轨迹中该卡必须有自身效果/召唤贡献，而不是只作为别人的素材；激活/触发效果需命中有效 supply 或终局/额外通常召唤 supply；通常召唤/解放召唤需要有效果被动或锁。
- 搜索边界：`budget_exhausted`/`depth_exhausted` 会随结果返回；这些上下文不能当作“无效”的强证据，报告为未知/截断。

## 2. 用户角色词到代码角色的映射

| 用户术语 | 代码角色 | 判定条件（当前实现） |
|---|---|---|
| 一卡动点 | `starter_direct` | `S0_lone`（单卡在手）有效、有使用该卡的轨迹；不是 `access_only` |
| 伪一卡动点 | `starter_pseudo` | 无 `S0_lone` 动点，但 `S1_filler`（一张中性填充手牌）有效且有轨迹 |
| 条件动点 | `starter_conditional` | 以上均无，但在特定搭档/场上/墓地/陷阱/额外/除外/五卡等上下文中有效、有轨迹、`improves` 非假；陷阱盖放需 `_trace_expands` 命中 |
| 间接动点 | `starter_indirect` | `S0_lone` 有效且有轨迹，`access_only`：只有 `has_search`/`has_send`/`has_revive`，无 `self_ss`/`tokens`/`extra_normal`/`terminal`；通常可召唤的检索卡且非 `consume_self` 时不按纯检索处理 |
| 补点 / 展开件 | `extender_pre` | `S2_field_body`（已有场上怪兽、通常未用）`improves` 且有轨迹 |
| 补点 / 展开件 | `extender_post` | `S_post_starter`（通常已用、已有 starter 产物）或墓地/除外/搭档/揭示/特殊上下文 `improves` 且有轨迹 |
| 补点 / 展开件 | `extender_any` | 有 `extender_pre` 或 `extender_post`；或仅条件复活/自跳上下文且 `has_revive` 命中特定条件 |
| 动补一体 | `starter_extender` | 已有 starter 角色 + 有扩展器角色 + 独立展开证据（`S_post_starter` improves 或有 `S2_field_body` 轨迹且无通常召唤），且 starter 与 post 证据不冲突 HOPT |
| 辅助卡 | `support` | 有 support/utility 类 supply（保护、回复、表示形式、装备、额外通常、等级变化、陷阱/永续/场地/装备等静态辅助），或非扩展的自跳/资源中性效果；文本启发式只作补充 |
| 终场资源 | `terminal_resource` | 有 `has_terminal`（除去/无效/锁/陷阱同回合/等级变化等）或 `search_terminal`（检索能到达终局资源） |
| 废件（手牌废件） | `hand_brick` | 手中相关上下文（`S0_lone`、`S1_filler`、`S2_field_body`、`S_post_starter`、`S_extra_field`）均无 `improves`，且不属于前 8 个扩展开局角色；附状态：`no_use_in_hand`/`no_start_alone`/`needs_caller`/`needs_deck_target`/`duplicate_reduces_use`/`holding_breaks_route`/`budget_exhausted`/`semantic_unknown` |
| 检索可达 | `search_access` | 存在确定性的合法检索/加入手牌目标（`_has_search_target`，按当前卡组候选匹配，不把随机抽卡算入） |
| 随机收益 | `random_gain` | `has_draw`（抽卡或文本“翻开/随机/卡组上面”），单独标记，不能当确定性动点 |
| 展开体系件 | `engine_piece` | 被卡组其他卡检索/召唤/送墓（`called_by`）、墓地可用、揭示搭档、额外卡组、额外召唤效果/卡组特召/复活，或已经是任何 starter/extender |
| 额外素材 | `material_for_extra` | 自己是额外怪兽素材或被 `materials`/额外卡组需求引用 |
| 交互 | `interaction` | 无效/除去/控制转移/弃牌/回卡组等交互 supply，或静态文本命中无效/破坏类条件 |
| 复活辅助 | `revive_utility` | 从墓地/除外回收或特殊召唤的 supply |
| 通常召唤身板 | `normal_summon_body` | 1–4 星、非额外、非“不能通常召唤”的通常可召唤怪兽 |

`starter_any` 和 `extender_any` 在验收辅助函数 `eval_helpers.has_role` 中作为聚合谓词使用（`starter_any` = 任一 `starter_*`，`extender_any` = 有 `extender_any` 或 pre/post），不是新增的模型角色。`auxiliary`、`brick_in_hand`、`utility`、`plus_earner` 等是历史验收词汇，在审计时通过 `audit_data._has` 映射到 `support`/`utility`、`hand_brick`、`random_gain` 等当前角色。

## 3. 角色集合的性质与上下文语义

1. **角色是上下文相关的集合，不是互斥枚举标签。** 同一张卡可以同时有 `starter_direct`、`extender_pre`、`extender_post`、`search_access`、`terminal_resource` 等（如镜魔师）；也可以同时有 `support` 和 `hand_brick`（如重型电子人在 `vs` 卡组）。不存在“永久废件”。
2. **一卡动点没有全局顺序假设。** 模型不预设 A/B/C/D 或任何卡片的强弱顺序；启动、补点、辅助都由当前卡组和状态的可达动作决定。`starter_quality.py` 也不把维度合成为总分。
3. **同名/同卡多张没有特殊规则。** `hand_brick` 的 `duplicate_reduces_use` 仅在状态探索发现重复使用受限时附注；`hopt_key_present` 来自解析出的 HOPT key；`_hopt_conflict` 检查 starter 与 post 证据是否共享 HOPT。两张不同的卡都可以有 3 张的价值，`starter_extender` 不预设唯一启动器。
4. **条件动点与间接动点的区别**：`starter_indirect` 是单卡在 `S0_lone` 通过“检索/送墓/复活访问链”达成有效路线；`starter_conditional` 是单卡必须依赖特定搭档、场上、墓地、陷阱或额外/除外上下文才有效。二者都不是按卡名/系列名指定。
5. **补充条件与状态**：`S_extra_field` 需要场上/额外关系；`S_field_vs_reveal`、`S_field_hand_partner`、`S_field_grave_partner` 用于展示/特定搭档；`S5_trap_set` 检查陷阱盖放；`S_gy_target_*`、`S_removed_archetype` 检查墓地/除外目标；`S_post_starter` 标记 `normal_used=1`、`flags.starter_used=true`；`S6_five_hand` 是五卡手牌上下文。
6. **HOPT 与锁**：解析出的 `hopt_key` 进入 `state.hopt`；动作层根据 `locks` 过滤（例如 `cannot_special_summon`、`cannot_activate`、额外卡组锁）；`starter_extender` 在 `_hopt_conflict` 为真时不成立。锁的真实影响由 `actions.enumerate_actions` 在带锁/不带锁状态下的动作差异度量，不按文本固定扣分。
7. **未知与负结果**：`budget_exhausted`/`depth_exhausted` 作为显式未知；没有观察到的路线不等于证明没有路线。历史 R23 的“21/21”在本定义下需要按修正后的 4 张冲突卡重新计算（见 `ROUND23_ACCEPTANCE_AUDIT.md`）。

## 4. 代表性定义用例

- 镜魔师 `9396662`：`S0_lone` 轨迹通召→Link-1→墓地检索，得到 `starter_direct`；`S2_field_body` 进一步动作得到 `extender_pre/post/any`；因此同时是劣质动点候选和独立展开件，二者由不同状态证据支持。
- 增援 `32807846`：只有检索，`access_only` 路径得到 `starter_indirect`；不因为它是魔法卡或卡名而特判。
- 愚蠢埋葬 `81439173`：送墓 supply 触发后续墓地动作，同一 `access_only` 判据得到 `starter_indirect`，并有 `starter_extender`。
- 篝火 `85106525`：在 `hero` 无合法目标→`hand_brick`；在 `d_snake_eye` 检索炎族链路→`starter_indirect` + `starter_extender`，展示“废件/动补一体”由卡组环境决定。
- 强欲之壶 `55144522`：只有 `draw`（`random=True`）→`random_gain`、`hand_brick`，不产生确定性动点。
- 重型电子人 `92895501`：有展示条件需求和辅助/随机/damage supply→`support`、`hand_brick` 等，没有满足净增益的上下文时不转补点。
