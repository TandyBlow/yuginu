# 魔女的一击 36458063 自动发现（W1–W6 现状）

数据：`witch_strike_r251.json`。约束：通用模块不读取 R13 路线/答案（isolation_audit：generic 文件不含 `r13`/`discover_36458063` 读取，也不含 36458063 字面量）；R13 结果只在验收文件 `exp_witch.py` 中用于对照。

## W1 自动提取（完成）

V2 AST 编译出 36458063 的 3 个效果 action，均为陷阱（`trap_ready` 需要上回合盖放）：

| effect | 触发事件 | 约束 | 产出 |
|---|---|---|---|
| e1 | 对手 `EVENT_SUMMON_NEGATED` | R：对手 HAND/ONFIELD 至少 1 张牌 | E：取对象破坏，按条件丢弃/除外上限 |
| e2 | 对手 `EVENT_SPSUMMON_NEGATED` | 同上 | 同上 |
| e3 | 对手 `EVENT_CHAIN_NEGATED`（+ custom_event 链被无效） | 同上 | 同上 |

- 三类无效化区分正确：`SUMMON_NEGATED`（通常召唤被无效）、`SPSUMMON_NEGATED`（特殊召唤被无效）、`CHAIN_NEGATED`（效果发动/连锁被无效）；后两类与“效果无效”在 R12 index 中分别是 `event` 条目，已按事件名分列，不混为 `CHAIN_DISABLED`（被无效效果发动）。
- `unmodeled` 为空（该卡效果文本中“破坏并丢弃/除外”的分支按目标过滤近似建模）。
- 未读取 R13 路线列表；未按卡号预置“死灵骑士/紫炎的间者/召唤僧”。

## W2/W3 反向提供者（部分）

- 从 R12 语义索引按事件反查提供者（`requirement.kind='event'` 计数，非手写）：`SUMMON_NEGATED` 50 张卡、`SPSUMMON_NEGATED` 48 张卡、`CHAIN_NEGATED` 381 张卡、`CHAIN_DISABLED` 253 张卡。仅统计索引中可作为事件提供方的卡，未做“能合法触发且被对手使用”的联合可达性求解。
- R13 的 4 张卡路线（36458063 + 78700060 死灵骑士 + 7672244 紫炎的间者 + 423585 召唤僧）在 W3 中按事后对照键列出：事件覆盖为 SUMMON_NEGATED/SPSUMMON_NEGATED/CHAIN_NEGATED 的组合，属于事后核对，不作为独立发现的证据。

## W4 起手数/跨回合（未完成）

- 1/2/3/4/5 卡起手、跨回合、对手响应窗口的组合枚举未完成。
- 1 张起手是否可行未证明；2/3 张起手候选未枚举。

## W5 状态判定（部分）

- 8 布尔状态字段已输出（`events_extracted=True`，三类否定事件区分、custom_event 建模、未重跑 R13 L0–L6）；R13 L0–L6 仅记录为事后已验证事实，不是本轮独立发现。
- 引擎未在本轮重放 36458063 路线。

## W6 少初始牌合法路线（未完成）

- 未独立发现少于 R13 4 张的合法起手路线；未证明 4 张为最小。这是本卡最大的未完成项。
