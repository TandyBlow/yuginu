# TERMINAL_DISCOVERY_REPORT

## 目标无关自动发现（不是给定终场/路线复现）

通用入口：`discover_plan.discover(deck, hand, target_units=6, budget=...)`。输入只有 YDK 主/额外卡组、五张手牌、V2 提取 caps、cards.cdb 元数据和一般游戏规则；**不读取**玩家推荐终场、指定怪兽名单、路线前缀、历史路线、卡片人工分数或验收卡号（`isolation_audit.json` passed=true）。

三种路径（同一代码库、不同需求/排序）：

- **A 前向基线**：无需求供给卡，按通用 caps/access 分数贪心+优先队列扩展；不设目标 provider，探索至预算耗尽，报告达到的最好向量。
- **B 反向需求**：`demand_cards` 从卡组主/额外按“场上/后场可达的阻抗 caps”选 provider（最多到 target_units=6），按 provider 覆盖与 access 分数引导搜索；goal=provider coverage 全满且 field impedance≥1。
- **C 联合**：同 B provider，但在目标 provider 覆盖后额外构建通用约束场景 `discover_constraints.assess`（共享资源/时序/对手事件），goal=co_usable≥min(target_units, independent units)。

抽象动作：通常召唤（Lv≤4）、手牌自身特召（`hand_self_summon`）、发动魔法/盖陷阱、卡组检索/特召/墓地复活/放置魔陷/额外召唤、send_deck_or_extra_to_grave、generic_extra_summon。**未建模/假设**：额外卡组素材/连接箭头/等级、检索 filter、部分时机/召唤限制；每一步带 `assumptions`，所有发现终场标为 abstract，未称为完整规则可执行。

## 验收手牌结果（`discovery_acceptance.json`，budget=500）

| 案例 | 手牌摘要 | A | B/C reached | B/C nodes | B/C field imp | 约束 indep/co/temp/opp/res | provider cov | distinct boards |
|---|---|---|---:|---:|---:|---|---:|---:|
| zhanji yuuwu_single | 圆武 + 4 handtrap | imp5 | false | 500 (trunc) | 5 | 6/6/6/4/4 | 4/6 | 2 |
| zhanji yuuwu_plus_diameter | 圆武+径武+3 handtrap | imp4 | false | 500 (trunc) | 5 | 5/5/5/4/4 | 5/6 | 2 |
| zhanji five_card_combo | 圆武+西格玛+径武+超阶乘+炽魂 | imp6 | true | 488 | 6 | 6/6/6/5/5 | 6/6 | 2 |
| zhanji no_starter_diagnostic | 4 handtrap+屋敷童 | imp0 | false | 6 | 0 | 无 | 0/6 | 1 |
| yaosheng huashi_single | 卢西娜+4 handtrap | imp8 | true | 94 | 4 | 6/6/6/5/5 | 4/4 | 2 |
| yaosheng regina_single | 蕾吉娜+4 handtrap | imp8 | true | 62 | 7 | 7/7/7/5/5 | 4/4 | 2 |
| yaosheng dina_single | 狄娜+4 handtrap | imp8 | true | 47 | 6 | 7/7/7/6/6 | 4/4 | 2 |
| yaosheng fortuna_single | 福尔图娜+4 handtrap | imp7 | true | 89 | 4 | 6/6/6/5/5 | 4/4 | 2 |
| yaosheng jail_yaosheng_joint | 狱神影精+卢西娜+蕾吉娜+绝解门+G | imp8 | true | 55 | 7 | 7/7/7/5/5 | 4/4 | 2 |
| yaosheng no_lower_diagnostic | 4 handtrap+绝解门 | imp7 | true | 102 | 4 | 5/5/5/4/4 | 4/4 | 2 |

汇总：候选 provider 数=6（斩机）/4（耀圣）；完全供给（reached）=B/C 斩机 2/5 个真实手牌（五卡组合；无 starter 0），耀圣 4/4 真实单卡/联合手牌 reached=true（另有诊断手也 reached，暴露“可发动检索/场地魔法”不算空初动）；可执行抽象计划=每一步有 `steps`（见 `visual_r25_browser_test.json` 与 `discover_accept` raw）；约束共同可用=斩机 6/6（五卡）、5/5（两卡）、6/6（圆武单卡但 provider 未全满）；耀圣 5–7；distinct endboards 每手 2（A/C 或 B 不同）。

## 单卡 vs 多卡失败诊断

- **圆武单卡**：B/C 在 500 节点耗尽（trunc=true），provider coverage 4/6；A field imp 5。不是“搜索到一次阻抗就宣布六阻抗”：单卡可达的只是部分终场/约束下 6 个候选单位中的子集，且预算上限未证明不可达。
- **圆武+径武**：cov 5/6，imp5，预算耗尽；比单卡多 1 个 provider，但仍缺 6/6。
- **五卡组合**：B/C reached=true（488 nodes），provider 6/6，imp6，约束 co/temporal 6、opponent/resolved 5（通用对手事件假设：2 monster/1 spell/1 trap）；A 无需求指导时也到 imp6 但未按 provider 覆盖判定 reached。
- **无 starter 诊断**：斩机 0 动作/6 nodes 正常停止；耀圣诊断仍能通过 25661743 动作，故该诊断不是无初动对照（需模型区分空场条件/不可发动牌）。
- 失败类别区分：预算耗尽（trunc）；规则/资源不可达（如 K/L/M/N 虚拟例）；未建模（generic extra/search filter）；引擎反例（逐项 R6 中 924 activation vs effect 等）。

## 发现 vs 定向复现 vs 引擎

- 定向已知路线复现：`replay_v2`（11 手，original 6/11，alternative 8/11，type remap 4）。
- 目标无关发现：本报告，未读取路线，发现的是**抽象可行终场**；发现板上可能含不同卡（例如斩机五卡 abstract 板含 24842059/10045474 而非 880 场上）。
- 引擎确认：只有 R6 逐件探针（`engine_samples_*.json`）；没有整套 6 阻抗同回合 ocgcore 全流程 replay。`engine_verified_pieces` 是验收层按卡号映射的逐项证据，不代表 board 整体 engine_confirmed。

## 泛化（P1）

- R24 修正层已对 Hero / Ice Barrier / Fiendsmith / Labrynth / Floowandereeze / Dogmatika / VS 用同一 V2 caps 层重算（见 `ROUND24_EVALUATION_CORRECTED.md` 表）；未把这些卡组接入目标无关发现（时间/预算限制，且 discovery 的 generic extra 假设需要先补素材规则）。
- 未加入独立 held-out 卡组，不宣称泛化完成。
- 不输出统一终端强度分；妥协/部分终场用多维向量和严格偏序（`impedance.compare_vectors`），不做隐藏加权排序。
