# R23 卡片角色模型

## 1. 表示：Card = (Identity, Effects)

- **Identity（身份）**：`identity.py` 读取 `cards.cdb` 与 `strings.conf`，产出 `type` 位掩码、`race_id/attr_id`、`level/rank/link`、`atk/def`、`setcode` 字段、`archetypes`、`flags`。提供 `match_filter(ident, filter)` 统一判定：类型组（并集 mask / all 语义）、种族/属性位、字段 setcode、卡号/排除卡号、等级/阶级/连接/攻守边界、调整标记。缺失卡返回完整空身份并标 `missing`，不崩溃。
- **Effects（效果语义）**：`effect_parse.py` 把 R12 `index_v2.sqlite3` 的 provisions/requirements、V2 原始脚本（`v2_extra.py` 的 `trigger_summary / locks / cost_attribute_hints`）和文本规则回退合并为统一效果记录：
  - `demands`：`free_mzone / field_empty / field_nonempty / absent_zone / have_zone / target_zone / consume_zone / consume_self / cost_any / pay_lp / trap_ready` 等；
  - `supplies`：`self_summon / summon / search / to_hand / send_to_grave / draw / tokens / extra_normal_summon / set / place_field / equip / interaction / utility / revive 等`；
  - `trigger_*`（是否自身触发、触发过滤、排除自身、计数）、`locks`、`conditions`、`zones`、`unmodeled`、`status`。
- **来源可追溯**：每张卡角色输出包含 `provenance`（R12 索引路径 `script/c<id>.lua`、素材解析、身份）、`evidence`（上下文、trace、metrics）和 `unmodeled`。不读取 `acceptance` 模块。

## 2. 状态机与有界搜索

`state.py` 维护：`hand / mzone / emz / szone / fzone / pzone / grave / removed / deck(计数) / extra(计数) / opp`，以及 `normal_used / extra_normal / hopt / locks / drawn / lp / flags / pending`。

`actions.py` 枚举合法动作：待处理触发（`trigger_action` 或 `skip_pending`）、通常召唤、盖放陷阱、场地/永续魔法从手卡发动、卡片主动效果、额外卡组召唤；`extra.py` 用素材过滤器做融合/同调/超量/连接素材组合匹配。`demands.py` 负责支付代价与条件，`supplies.py` 负责供给落地与事件，`triggers.py` 负责触发收集，`explore.py` 进行 BFS（访问签名去重、`choice_cap`、`budget`、`depth`）。

## 3. 有效可扩张资源 `Reach(S, h)`

- 从 `S` 出发、在深度 `h` 与预算 `B` 内到达状态 `S'`；若路径上出现以下之一即记有效转换：
  - `pending_trigger`：成功落地一个仍可处理且有资源供给的触发；
  - `extra_deck_resource`：额外卡组怪兽可用且素材来自本卡轨迹或 `mat_count>=2`；
  - `card_usable`：本卡产生并落地的资源动作（检索/送去墓地/特召等）确实被后续使用（`_fetched_usable`、`deck_sent`）；
  - `board_converts_to_extra`：至少 2 个体 + 有效额外召唤链。
- 抽牌（`draw`）只产生随机牌，不作为确定性扩张；token 自身不计资源，需后续转换；单纯通常召唤的普通怪兽若无效果供给，不判 `extender_pre`。

## 4. 角色谓词（非互斥、带条件与证据）

| 角色 | 判定要点 | 关键反例/条件 |
|---|---|---|
| `starter_direct` | `S0_lone` 有效且使用本卡 | 空场空墓，确定性；抽牌不算 |
| `starter_pseudo` | `S0` 失败、`S1_filler`/`S1_partner` 成功 | 记录反例 `direct_starter_refuted`，条件写手牌费用 |
| `starter_indirect` | `S0` 有效且首步供给仅 `send_to_grave` | 依赖卡组/墓地承接者 |
| `starter_conditional` | 陷阱在 `S5_trap_set` 生效 | 需提前盖放 |
| `extender_pre` | `S2_field_body` 有效用本卡且资源向量改善 | 须有真实效果供给，防止普通怪兽误判 |
| `extender_post` | `S4_grave_self` 有效、静态墓地触发/主动墓地效果，或需匹配场上资源 | 条件写 GY/场上/伙伴 |
| `plus_earner` | `draw` 供给；观测到则 `confirmed`，否则条件 | 强欲之壶仅此角色 |
| `search_access` | 检索供给 | 条件：卡组需匹配目标 |
| `revive_utility` | 从 grave/removed 特召 | 空墓地不成立 |
| `interaction` | 破坏/除外/无效/封锁等供给或文本规则 | quick/trigger 标“需窗口”条件 |
| `utility` | 追加通召、陷阱同回合、位置/盖放等 | 条件 |
| `material_for_extra` | 身份匹配卡组内某额外素材的特定部分 | 仅泛用“任意怪兽”不算特定 |
| `normal_summon_body` | 1–4 星非额外怪兽 | 纯身板 |
| `engine_piece` | 被卡组其它卡从 deck 检索/特召/送墓，或素材匹配 | 过滤空过滤器访问 |
| `brick_in_hand` | 无独立手牌/单卡有效路径，仅引擎/素材/墓地向价值 | 条件性，不删除其它角色 |

## 5. 已知边界

数值阈值（`numeric_check`）、事件原因（`event_reason`）、地点数量（`location_count`）、部分融合魔法素材链、卡组顶随机抽取、对手场面/连锁窗口与永续效果细分仍为未建模或文本回退，均以 `partial/unmodeled` 暴露。模型不输出脱离上下文的永久强度分数。
