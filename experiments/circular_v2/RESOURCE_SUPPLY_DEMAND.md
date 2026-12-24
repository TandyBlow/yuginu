# R23 资源供需与局部记账

## 1. 资源向量与局部记账

状态层使用以下局部指标（`role_contexts.py: vec_resource` / `explore.py: metrics`）：

- `max_board`：场上（含额外怪兽区）最大怪兽数；
- `max_fetched_sent`：从卡组/额外实际落地或送墓的最大卡数（检索、特召、送墓）；
- `max_extra`：有效额外卡组召唤次数；
- `effective_records`：有效扩张证据记录数。

资源记账只记录动作导致的区域变化，不做“手牌减少 = 消耗 + 场上增加 = 收益”的重复换算，也不把同一动作同时计为两个资源。

### 局部记账实例

| 卡 | 上下文轨迹 | 指标 | 说明 |
|---|---|---|---|
| 斩机 圆武 | `activate e1`：手卡→场上，卡组 径武→墓地 | `board=1, deck_sent=1, grave=1` | 手牌到场上只算 1 个体；不重复扣手牌再奖励场上 |
| 刻魔的赞圣 | `activate e1` 产 token(0)→连接召唤镇魂棺→镇魂棺解放自身从卡组特召锻冶师 | `max_extra=1, max_fetched_sent=1, max_board=1` | token 只作素材，不单独算有效资源；镇魂棺→锻冶师为真实卡组特召 |
| 冰结界的照魔师 | 召唤自身；丢 1 手卡，从卡组特召冰结界调整 | 引擎实测：`mzone=[18319762,23950192], grave=[12580477]` | 手牌成本与卡组特召分别记账，不把丢手卡算收益 |
| 强欲之壶 | 发动后抽 2，无场/墓扩张 | `plus_earner` 仅此 | 抽牌属随机，不计确定性扩张 |
| 死者苏生 | 空墓不可发动；墓地有怪兽时复活 1 体 | `revive_utility` + 条件 `extender_pre` | 需墓地目标，S0 反例记录 |

## 2. 需求（Demands）归一化

`effect_req.py` 将 R12 requirements 与 V2 成本归并为：

- 区域/条件：`free_mzone`, `field_empty`, `field_nonempty`, `absent_zone`（含“额外怪兽区域为空”“自己场上没有怪兽”特判），`have_zone`, `target_zone`, `trap_ready`；
- 支付：`consume_zone`（手牌/场上/墓地/除外，带 filter、min_count、cost=discard/send/banish），`consume_self`（“把这张卡解放/除外/送墓”统一），`cost_any`（多选代价），`pay_lp`；
- 特殊：`require_extra_origin`（“从额外卡组特殊召唤的怪兽在场上存在”）、`exclude_self`、`reveal_in_hand`（如“把手卡给对方观看”触发手牌自跳）、`trigger_subject_self` 条件继承、文本回退补充属性手牌条件。

合并去重：同 owner/过滤器的 self/opp 需求合并为 any；空过滤器的“手卡任意卡”丢弃；`cost_any` 去重；重复供给去重。

## 3. 供给（Supplies）与匹配

`matching.py` 把需求/供给过滤器映射到 `hand / mzone(含emz) / emz / szone / fzone / pzone / grave / removed / deck / extra`，返回候选描述并支持组合抽取（同名次数上限）。`demands.py` 检查可行性（`demands_feasible` / `supplies_feasible`），`supplies.py` 实际转移：

- `self_summon`：检查召唤限制锁、区域与 `normal_used`；
- `summon / search / to_hand / send_to_grave / set / place_field / tokens`：移动真实实例或从卡组计数扣减，产生事件供触发收集；
- `interaction / utility / extra_normal_summon / trap_same_turn / level_change` 等：更新 `flags`/状态（如镜魔师等级上升 3）。

### 典型供需链

1. **圆武**：自跳代价“从卡组把斩机怪兽送去墓地” = `deck → grave`（`deck_sent`）；落地 `S0` 后自身在场触发检索 `deck→hand`（pending trigger / 条件 `search_access`）。空场空墓可启动，但若卡组没有斩机可送则失败（条件性）。
2. **照魔师**：`S0` 不可发动（缺丢弃手牌与卡组调整目标）；`S1_filler` 给任意手牌后 `discard→grave` + `summon(deck→mzone)` 有效，标记 `starter_pseudo`；`S0` 失败路径写入 `counterexamples`。真实引擎序列验证 `mzone [18319762,23950192], grave [12580477]`。
3. **镜魔师**：需求 `release(mzone other effect monster)`；`S2` 有身板时释放并生成最多 3 token + 自身等级上升 token 数；供给 `level_change` 与额外召唤链，判定 `extender_pre`；`S0` 反例无对象。
4. **镇魂棺**：作为额外连接 1（恶魔·光 1 只）素材；e1 解放自身从手卡/卡组特召刻魔怪兽（`extender_post`/`material_for_extra`）；手牌单独不可从手卡直接出场（`starter_any` 不成立）。
5. **狂时钟**：e1 手卡丢弃换 `trap_same_turn`，e2 墓地触发回手/自跳（`event_reason` 保留为未建模）；模型给 `utility` 与条件型 `extender_*`，不判直接动点。

## 4. 兼容性与冲突（`compat.py`）

- 有向边类型：`fetched_by`（被检索/特召/送墓）、`hand_cost_partner`（可支付手牌条件）、`material_for_extra`、`board_target`（满足场上/墓地目标条件）。
- 超边：`supply_targets / hand_cost_partner / material_for_extra`，列出共享同一目标/条件的卡集合。
- 冲突类别：`same_name_hopt`（同名投入或共享 hopt 键）、`normal_summon`（都需要通召启动）、`deck_target_overlap`（共享卡组目标）、`extra_material_overlap`（素材候选高度重叠且包含关系）、`emz_slot`（连接怪兽争额外怪兽区）、`generic_hand_cost`（泛用手牌成本重叠）。
- 10 副卡组边数 240–542、超边 32–79、冲突 40–111；具体见 `r23_results/deck_*.json`。

## 5. 概率模型（`probability.py`）

- 精确组合 DP：按卡组主卡计数（同名按 `C(count,k)` 权重）在 5 张起手上累积角色掩码，输出边缘概率、联合事件 `starter_any & extender_any`、核心卡数量分布、多角色卡分布与同名组。
- 独立蒙特卡洛抽样（默认 1000 次）与精确值对照，10 副最大绝对差 0.015–0.041。
- 未把任何角色合成单一 strength 分值；概率只描述起手/组合事件，不描述“强度”。
