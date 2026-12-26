# R25.10.2 报告（完整手牌展开/资源/干扰/迁移）

本报告先直接回答 Q1-Q25，再列出交付物、验证与限制。

## Q1-Q25 直答

### Q1 相同起手下魏丝与路里的实际差异
同一张咏圣起手，路里可被咏圣检索并丢弃后自触发（不需要额外手牌代价），魏丝通常需要另一张可丢弃/可用手牌才能完成咏圣 e1 的丢弃代价；但魏丝 route 保留的通召/手牌轴与路里 route 的墓地/终端标签不同。P3 关系: A_one_keisheng:不可比,B_keisheng_any_hand:B> A,C_keisheng_light_fiend:不可比,D_keisheng_normal_summon_lf:不可比,E_keisheng_self_special:B> A,F_keisheng_grave_effect:不可比,G_keisheng_independent_starter:不可比,H_keisheng_handtrap:不可比。P9 同手牌下 Ash 窗口: WL 保留=3 终场降级=0、L 降级=3、W 降级=3。

### Q2 省通召/省手牌的具体收益
省下的通召权在重求解中可被后续可通召怪使用；省下的手牌可做后续检索/丢弃/素材。P3 中 normal_unused_possible 与 max_hand_remaining 分轴记录；P9 保存通召窗口数 WL=3/L=3/W=3；资源反事实中失去墓地/额外资源导致标签损失 7 项、新增方向 11 项。

### Q3 路里何时严格更好
P3 中 B(仅路里) 严格支配 A(仅魏丝) 的手牌: `B_keisheng_any_hand,E_keisheng_self_special,J_natural_five`；P9 一次灰流丽后 WL 保留能力而 L/W 出现终场降级，说明路里作为可自触发检索目标更省手牌。

### Q4 魏丝何时更有价值
当起手已有另一张可丢弃/光属性恶魔族/可通召素材，或需要魏丝终场形态（保留手牌/额外路线）时，魏丝路线提供路里路线没有的标签/单位（P3 不可比项：A_one_keisheng,C_keisheng_light_fiend,D_keisheng_normal_summon_lf,F_keisheng_grave_effect,G_keisheng_independent_starter,H_keisheng_handtrap,I_keisheng_two_components）。

### Q5 为什么会同时带两种组件
两者不是同一角色：路里是检索后丢弃自触发的省手牌轴，魏丝提供额外通召/素材与不同终场。P9 同手牌 WL 在 Ash 后仍有重排路线（窗口数=3，重排展开=3，交易型终场=3），仅路里/仅魏丝样本则全部终场降级（L=3/W=3）。

### Q6 路里单独是否起动点
是（在具体卡组有咏圣或能从卡组/墓地调动的配合时）：P3 B_lurrie_only 在多个起手可达 field=2、normal_unused=True；单卡仅路里自身没有检索/起动动作时仍不可用（P5/P6 区分自然上手与卡组保留）。

### Q7 路里+咏圣都在手时求解器如何改检索/丢弃
P4 `lurrie_in_hand`: 求解器改为检索魏丝/其他光属性恶魔族，并把手上的路里作为丢弃代价，而不是从卡组检索路里；`summarize`={"routes": 6, "search_other": 6, "discard_in_hand": 6, "discard_same": 0, "used_direct": 6, "never_used": 0}。

### Q8 路里+锻冶师起手
P5 strict 多重集[97651498,60764609]: route=`r25102-8c134c92d12c` status=`BUDGET_EXHAUSTED`: 1.发动刻印群魔的刻魔锻冶师(e1) 检索刻魔的咏圣；2.发动刻魔的咏圣(e1) 检索秘旋谍-龙卷风 丢弃魔轰神 路里；3.触发魔轰神 路里(e1)；4.连接召唤刻魔的镇魂棺(魔轰神 路里) 目标刻魔的镇魂棺；5.发动刻魔的镇魂棺(e1)。其中锻冶师 e1 先从卡组检索咏圣，咏圣 e1 把手上路里作为丢弃代价并检索另一张卡，路里触发后与其余资源连接/发动；预算内未记录锻冶师 e3 回收，不能把未出现步骤当作已实现。

### Q9 锻冶师+咏圣+路里起手
P5 strict 多重集[97651498,60764609,98567237]: route=`r25102-9e4438523a5a` status=`BUDGET_EXHAUSTED`: 1.发动刻魔的咏圣(e1) 检索秘旋谍-龙卷风 丢弃魔轰神 路里；2.触发魔轰神 路里(e1)；3.发动刻魔的咏圣(e2) 目标刻魔 落泪之日 素材刻印群魔的刻魔锻冶师、魔轰神 路里。实际路线用咏圣 e2 把锻冶师与路里作为融合素材做落泪之日，而不是锻冶师 e3 回收自特召；P9 已验证路线为 `r25102-27b9afde8249`。

### Q10 第二/第三张重复副本的用途
重复上手并非总是死卡：P6 分类记录重复手牌子集/实体替换事实；若同名 HOPT 已用，第二张可能作为代价/素材/保留资源，也可能引发 J 类资源竞争。P5 中同名重复记录与 P6 dup2/dup3 反事实给出具体状态，不把重复一概判废。

### Q11 以前叫废件但实际参与的卡
P6 分类中状态 D/E（自身效果或其他卡效果参与展开）的卡：`rich_98567237,rich_96576187,rich_97651498,nat_98567237,nat_60764609,nat_97651498,nat_96576187,nat_28803166,nat_19000848,dup2_98567237,dup2_60764609,dup2_97651498,dup2_96576187,dup2_28803166,dup2_19000848`；P5 也记录组件既当检索目标又当素材/代价的多角色样本。

### Q12 之前判定有效但在具体手牌无用的卡
P6 状态 L（预算内未找到用途）与 A（穷尽后从未使用）区分；P4 具体反事实: 魏丝在手 6 条路线中 in_hand_target_never_used=6、求解器改搜路里；布幽在手 6 条路线中 never_used=5。这不等于魏丝整体无效，而是该具体手牌已有替代路线。

### Q13 自主发现天国之乱合法融合目标
P7 需求反推自动枚举池内满足条件融合怪兽 `101` 只，并按墓地素材/额外副本逐一判定当前可兑现与缺失；光属性恶魔族探针 `{"light_fiends_0": {"combos": 0, "materials": []}, "light_fiends_1": {"combos": 0, "materials": []}, "light_fiends_2": {"combos": 1, "materials": [[2463794, 96576187]]}}`。

### Q14 改早期素材/顺序兑现后续收益
P7 case A（不加组件，只用现有 1 张额外）已 goal_met=True；case B（加第2张额外）goal_met=True；case C（加主卡组候选+额外）goal_met=True。真实引擎验证 A=True（区域一致=True，跨回合推进=True），B=True（推进=True）。

### Q15 大气吸收者/布幽/天国之乱 package 的实际能力
终场能力 profile 中相关单位：`{"hopt:60764609+60764609*2": {"kind": "legal_now", "tags": ["value:followup", "value:next_turn", "value:recycle"], "cids": [60764609], "zones": ["GRAVE"], "timing": "own_turn", "requires_opponent_window": false}, "hopt:71593652+71593652": {"kind": "legal_now", "tags": ["value:next_turn", "value:recycle"], "cids": [71593652], "zones": ["GRAVE"], "timing": "own_turn", "requires_opponent_window": false}, "no-hopt:49867899:static": {"kind": "static", "tags": ["lock:continuous"], "cids": [49867899], `；按类别 legal/conditional/behavior units 见 TERMINAL_CAPABILITY_REPORT.md；不折算为单一分数。

### Q16 移除 package 后的替代终场
P3/P4/P5 同手牌对照显示移出额外/主卡组件后，路线降级为镇魂棺/大圣棺/落泪之日等基础终场；具体标签差异见 ROUTE_COMPARISON.md 和 brick_duplicate.json 实体替换项。

### Q17 当前刻魔组件真实终场
P1 引擎验证路线：WL=r25102-27b9afde8249 终场={"hand": {"32864": 1, "487395": 1, "96576187": 1}, "field": {"46640168": 1}, "grave": {"2463794": 1, "28803166": 1, "60764609": 1, "96576187": 1, "97651498": 1}, "banished": {"98567237": 1}, "szone": {}}；L=r25102-2414b7df07f5 终场={"hand": {"32864": 1, "487395": 1, "549481": 1, "96576187": 1}, "field": {"49867899": 1}, "grave": {"2463794": 1, "28803166": 1, "60764609": 1, "98567237": 1}, "banished": {}, "szone": {}}；W=r25102-f6c35dc33d7d 终场={"hand": {"32864": 1, "487395": 1, "549481": 1, "96576187": 1}, "field": {"46640168": 1, "49867899": 1}, "grave": {"28803166": 1, "98567237": 1}, "banished": {}, "szone": {}}。

### Q18 共享资源无法共存的终场能力
P8 behavior_units 按 HOPT/实体 key 合并共享次数/多标签行为组，`shared_key_groups` 列出同一资源/次数下的能力；P2 反事实中资源单禁无损失而联合损失用于识别替代/互补关系（联合损失对 0）。

### Q19 一次干扰后不同手牌的继续展开
P9 逐窗口真实引擎结算后重建状态重求解：WL Ash 窗口 3 个（重排展开 3，终场交易 3，预算耗尽 3）；L 3 个（降级 3）；W 3 个（降级 3）。增殖的G 无自身资源变化但抽牌压力估计见 INTERFERENCE_REPORT.md。

### Q20 多个起动点何时冲突
P3/P6 与虚拟 oracle G 案例：多个起动点共享通召权/同名 HOPT/同一素材或场地时冲突；P6 重复手牌 J 状态记录同名次数竞争，P12 虚拟案例 G/I 验证保留两者分支不误合并。

### Q21 墓地数量与真实墓地能力差异
P2 资源反事实按具体墓地怪兽/效果区分，不把 grave_count 当收益；P3 另列 max_grave_light_fiends；P12 案例 L/M 验证同数量不同卡能力不同、不同数量表面能力相同也不可草率合并。

### Q22 向其他主题迁移
P14 冻结后迁移到真实 YDK：zhanji: 手牌样本3条, 有状态3, 首个静态未支持=3723262/ignition/req:player_affected；yaosheng: 手牌样本3条, 有状态3, 首个静态未支持=9742784/trigger_optional/req:event_reason；icebarrier_40: 手牌样本3条, 有状态3, 首个静态未支持=17197110/activate/procedural:need:GetMZoneCount；vs: 手牌样本3条, 有状态3, 首个静态未支持=2061963/quick/req:chain_check,req:event_reason；首个静态未支持动作按卡表记录在 GENERALIZATION_REPORT.md；未发现 Rescue-ACE YDK，使用 vs.ydk。

### Q23 结果直接可用于投入数量决策
P11 输出 HandCapability/RouteRequirement/CardContribution/ReplacementResult/ResourceCounterfactual/InterruptionOutcome/TerminalCapability 数据结构与 k=0..3 局部网格；非单调数量效应 2 项，随 k 标签有变化的卡片-手牌组合 6 项；其中固定手牌含目标超过 k 张时用中性填充替换以保持合法，差异可能混入手牌替换与预算截断。预算内差异只作下一轮搜索输入，不能直接当最优比例。

### Q24 完整 40 张构筑剩余瓶颈
1) 真实引擎穷举直接搜索尚未接入，当前是抽象搜索+引擎验证；2) 待定触发/对方场面的跨卡语义在快照重建中有限制；3) 全池语义解析/动作构建仍是性能大头；4) P14 样本手牌仍少，缺少完整 40 卡数量优化闭环。

### Q25 推翻旧模型/人类判断的实验
1) 路里在相同起手下可单卡自触发且 P3 多项 B 支配 A，推翻“路里只是废件/不如魏丝”判断；2) P7 改素材/顺序 case A 已能兑现天国之乱①，推翻“必须加新组件/第二张额外才行”的旧结论；3) P9 增殖的G 是抽牌压力而非普通干扰；4) P2 资源反事实说明墓地/额外卡不是数量分，必须逐效果计数；5) P12 20/20 虚拟穷举验证了合并+支配无漏解。

## 交付物

- 代码：`experiments/circular_v2/r25102/`（solve_hand / compare_routes / counterfactual / target_in_hand / demand / component_hands / interrupt / brick / count_prep / virtual_validation / terminal_capability / performance / generalize / roles / run_all / reports）。
- 报告：`R25101_CORRECTIONS.md`、`FULL_HAND_MODEL.md`、`REMAINING_RESOURCE_REPORT.md`、`ROUTE_COMPARISON.md`、`TARGET_IN_HAND_REPORT.md`、`REALLOCATION_REPORT.md`、`COMPONENT_HANDS_REPORT.md`、`BRICK_AND_DUPLICATE_REPORT.md`、`TERMINAL_CAPABILITY_REPORT.md`、`INTERFERENCE_REPORT.md`、`COUNT_OPTIMIZATION_PREPARATION.md`、`GENERALIZATION_REPORT.md`、`PERFORMANCE_REPORT.md`、`ROLES_REPORT.md`、`VIRTUAL_VALIDATION.md`、`EXPANSION_HANDBOOK_ZH.md`。
- 数据：同目录 JSON（p0_audit / route_compare / remaining_resource / target_in_hand / demand_realization / component_hands / interference / brick_duplicate / count_preparation / virtual_validation / terminal_capability / performance / generalization / roles / interrupt_routes）。

## 验证

- Python：`python -m experiments.circular_v2.r25102.run_all` （冷启动流水线）；单个入口 `python -m experiments.circular_v2.r25102.solve_hand --hand ... --engine-verify`。
- 回归：`pytest experiments/circular_v2/tests/`。
- 虚拟验证通过：`20/20`。

## 未解决/限制

- 本轮不生成完整 40 卡卡组；不写人工比例/排序/预设终场。
- 抽象搜索预算有限，标 BUDGET_EXHAUSTED 的结论仅代表预算内。
- 真实引擎穷举直接搜索未实现；干扰实验的链结算后待定触发不进入区域快照，已在对应记录标 semantic_unknown。
