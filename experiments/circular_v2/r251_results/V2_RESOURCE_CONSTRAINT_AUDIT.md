# V2 资源约束自动提取审计（93.93% 分支标记复核）

数据：`v2_branch_audit.json`（全量 V2 SQLite，13,221 卡 / 38,453 个 effect 记录，扫描 14.5 s）、`r251/action_*`、`build/actions` 实测（斩机 40 卡 64 个 action；耀圣 34 卡 68 个 action）。

## 1. 旧 93.93% 标记是什么

旧 `r25/v2_astx.py` 的 `branchy` 只要在 handler（含 `SetOperation/SetTarget/SetCondition/SetCost` 引用的函数）里遇到任何 `If*` 或 `Cond*` 节点就置 True，`v2_scan.py` 以**卡**为单位统计：旧报告 9,512/10,127（93.93%）。R251 用同样的粗粒度在全量 V2 DB 复算：**12,465 / 13,221 = 94.28% 的卡有分支**（与旧值同量级，差异来自 13,221 vs 13,227 语料与统计口径）。这个比例只说明“脚本里出现 if”，不能说明语义不可提取。

## 2. 按 effect 重新分类（20,885 个带分支 effect）

分类标准（`r251/branch_audit.py`）：

- `parsed`：R12 索引中存在语义型 requirement（`exists_card/numeric_check/cost/location_count/event_reason/chain_check/...`，排除 `self_location/event/phase/trap_ready` 样板）或语义型 provision（`op/capability/restriction/passive_effect/property`）；
- `legality_irrelevant`：分支内没有资源/目标/结算调用（例如仅 `Hint`/`SelectOption`/描述/标签）；
- `present_unparsed`：分支含资源/目标/结算调用，但没有任何语义型索引条目（真正待补）。

结果：

| 类别 | effect 数 | 占比 |
|---|---|---|
| parsed | 19,766 | 94.64% |
| legality_irrelevant | 1,066 | 5.10% |
| present_unparsed | 53 | 0.25% |
| 合计 | 20,885 | 100% |

标签是 effect 级多标签（一个 effect 可同时命中多个）：

| 分支影响标签 | effect 数 |
|---|---|
| resource_affecting（SendtoGrave/Remove/SpecialSummon/SendtoHand/...） | 12,486 |
| target_filter_affecting（SelectTarget/IsExistingMatchingCard/GetMatchingGroup/...） | 12,427 |
| resolution_affecting（Negate*/RegisterEffect/DisableEffect/SetValue/...） | 1,351 |
| legality_irrelevant | 5,252 |

典型 `present_unparsed` 样例（JSON 内 `present_unparsed_examples`）：10019086 铁兽式强袭机动兵装改“牛头伯劳2”e2（仅 RegisterEffect）、15735108 魔法卡「灵魂交错」e2（IsExistingMatchingCard/SelectMatchingCard/Summon）、18631392 玛特 e3（SendtoGrave/SendtoHand）、1082946 命运之火钟 e1（IsExistingMatchingCard）。

## 3. R25.1 自动提取范围（action = (P,R,C,E,L,T)）

`r251/action_compile.py` 把单个 V2 effect 编译成：

- **P**（前置/区域/次数）：`self_zone`、`trap_ready`、`field_slot`、`count_limit`、`trigger_event`、`any_exists`（OR 条件）、`condition/phase`（未建模时标 `unmodeled_condition`）；
- **R**（对象/存在条件）：`exists_card`（owner/zones/filter/min/targeting/negated/or_group）、否定存在（`not Duel.IsExistingMatchingCard(...)` → `negated=True`，如西格玛的“额外怪兽区没有自己的怪兽”用 `GetSequence` 语义近似）；
- **C**（cost）：`banish_self/send_self_to_grave/release/send_to_grave/banish/discard/detach/remove_counter`，并识别 `Release(e:GetHandler())`/局部别名自解放 cost；
- **E**（产出的资源/能力/动作）：`move`（search/special_summon/to_hand/send_to_grave/destroy/banish/to_deck/place_field/draw）、`cap`（来自 R25 能力缓存，含 mode/scope/hardness/subtype）、`resource`（hand_self_summon/revive_gy/search_deck/... 并与 index move 交叉验证，丢弃无 move 支撑的条目并记录 `dropped_resources`）、`procedural_hint`（LinkSummon/SynchroSummon/XyzSummon/IsLinkSummonable/GetLinkedGroup 等）；
- **L**（限制）：`restriction`/`capability`；
- **T**（触发/产生事件）：`trigger_event`（含 actor/opponent/via_custom）、`custom_event`、`produces_event`。

每条带 `provenance`（rule/span）与 `unmodeled`（如 `req:chain_check`、`procedural:need:GetLinkedZone`、`filter:GetSequence`）。全池 action 编译时间未在本轮重跑（单卡编译见 `PERFORMANCE_REPORT.md`：斩机 40 卡首次 ~8s，随后缓存）。

## 4. 仍依赖 raw Lua / 文本的缺口

1. `13203964` 完美电子多元驱动蛇·神龙不在 V2 DB，`C.effects()` 为空 → 自动 action 缺失（Z1 唯一缺口），只有 overlay raw Lua 的 link 过程可用。
2. 过程类 effect（超阶乘/炽魂代码人③）在 `procedural.py` 中以 **card-specific handler** 实现（`87804365:e1`、`74652966:e3`），从 V2 提取出的只是 `procedural_hint` + 过滤条件；通用过程语义仍需按 AST 模式扩展。
3. 复杂 filter 方法仍标 unmodeled：`IsSummonType`（独角兔，靠 mzone `normal` 标记近似）、`IsLinkCode`、`IsCanBeLinkMaterial`、`GetSequence`、`IsCanBeEffectTarget`、`IsHasEffect`、`IsImmuneToEffect` 等。
4. 条件型 effect 的 `condition/phase/req:chain_check/req:event_reason` 目前只在 optimistic 模式放开，非乐观模式下视为不满足（不会误当作已满足）。
5. 未建模：连锁时点、多段可选/必发触发排序、对手回合延迟触发、`place_field` 对 SZONE/FZONE 的精确落点规则等。
