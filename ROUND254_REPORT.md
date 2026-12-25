# R25.4 报告：基于真实语义、资源依赖与反事实的战术轴分析与跨系列发现

> 数据文件全部位于 `experiments/circular_v2/r254_results/`；通用分析代码位于 `experiments/circular_v2/r254/`。本报告中的“轴”均指程序产出的候选，非人工打分。

## 一、开头直接回答 Q1–Q24

1. **如何从数学上定义一个轴？**
   用五元组 `E=(C,T,I,O,L)`：`C` 是卡集合/副本数与角色；`T` 是从真实手牌/卡组/额外出发、经求解器或引擎可执行的合法动作序列集合（含每一步的输入、区域变化、顺序与依赖）；`I` 是外部初始资源/条件（手牌、展示属性、卡组目标、代价、对手事件窗口、宿主供给等）；`O` 是战术输出标签（启动、补点、场值、检索、去除、康、保护、展示按键等，区分 realized/conditional）；`L` 是自肃、类型锁、HOPT、区域/资源冲突。一个候选成立需要：`C` 覆盖 `T` 使用的卡、`I` 在上下文中可满足、`T` 可执行或明确标为待验证、`O` 含真实外部收益（不是单纯堆墓/压缩/动作次数循环）、`L` 不抹掉该收益。证据不足时输出 `候选/待确认/边界不明确/语义不足/搜索预算耗尽`，不强行分类。

2. **如何区分泛用卡与轴内组件？**
   供给/需求 filter 的“窄度”与身份锚定（setcode/code/race/attr/level/type mask）是主判据；无 setcode、filter 宽、在多个不同语境被调用的卡标为 generic（`generic_staple_not_new_axis` / `generic_member`）。泛用卡只有在具体宿主/轴中成为必要输入（如唯一属性 provider、唯一满足展示或等级条件的卡）才作为 `substitutable` 或条件性 essential，不能仅因出现就归入轴。`extra_material` 超边若 target 不与任何素材共享系列/无 series，则移入 `material_candidates`，不计轴。

3. **如何区分功能相似与实际配套？**
   实际配套要求存在真实资源关系（provider 的 supply 匹配 consumer 的 need，含 filter、区域、数量、是否消耗），或联合反事实 `I(A,B;G)>0` 且有明确输出，或引擎可连续执行；功能相似只是输出 tag 相同或身份/属性相同。案例 M（两张都能康但无组合额外收益）判为不配对；案例 H（同系列无调用关系）判为不配对；案例 I 的单向真实依赖则成立。

4. **如何识别同主题的多个内部战术？**
   不按系列名聚类；在同一主题卡组内分别产生不同 `T`/子轴：按额外目标（如斩机的达朗贝尔与拉普拉斯）或按 provider/enabler（如耀圣的多个检索者）生成多个轴，保留共享卡、角色与重叠子组合。案例 G 的两个三卡组件因此可被分别提取，而不是被“一个系列=一个轴”抹平。

5. **是否允许一个轴包含可以独立拆出的其他轴？**
   允许，且当前实现不强制互斥划分。轴内通过 `extract.extract_axis_components` 给出 essential/substitutable/optional，子组合可独立表达；同一主题可同时报告“大轴视图”和多个小轴，不把卡片总数作为大/小轴定义。案例 G/O 正是这种情形。

6. **同一张卡能否同时参与多个轴？**
   能。轴记录允许卡片重叠；`roles` 标出不同角色（provider/consumer/enabler/material 等），`compat.slot_sharing` 和 `resource_competition` 显式记录共享与竞争。例如 VS 中 `螺禅(29302858)` 同时出现在检索入场链、条件链与 FIRE 属性展示网络，共 3 类轴；斩机 `圆武(36521307)` 可作多个额外目标的素材选项。

7. **玩家 A–G 案例的实际识别结果如何？**
   冻结验收数据 `acceptance_cases.json` + `boundary_results.json`（26 例，A–G + H–Z，哈希校验通过）：
   - **A**：检索→自跳链被自动识别为 `search_entry_chain`（`13597785 卢西娜 → 56651978 蕾吉娜`），且目标带后续系统输出 ✅（需真实收益成立）。
   - **B**：3 张灰流丽在无 FIRE 消费者卡组中不产生轴；在 VS 宿主中作为 FIRE 展示 provider 参与 `attribute_reveal_network`，标为“宿主依赖的属性资源/泛用手坑” ✅。
   - **C**：3 张不同系列 4 星自跳 + 泛用 4 阶额外 → 不产生轴；只保留 `generic_material_hyperedge` 到 `material_candidates` ✅。
   - **D**：`25661743 绝解的狱神门-忒耳弥努斯` 堆狱神→`12375297 耀圣诗之狱神精` 墓地检索耀圣：两段关系与检索链均被图/轴发现，但**未自动合并为一条两步小轴**（当前 limitation，部分满足）。
   - **E**：额外 3 张连续连接目标且主卡组无配合 → 无输出轴，仅素材候选；按“无实际收益不算轴”处理 ✅（若明示攻击力收益的完整链路，当前模型尚不会自动合并，标限制）。
   - **F**：4 张完全不同系列、靠属性/等级/效果配合的固定展开：当前规则能发现其中的属性展示与额外素材组件，但**不能自动合成单条四卡复合轴**，且未构造出真实四系列正例；保留为未解决/限制。
   - **G**：斩机 15 卡核心内，求解器自动找到达朗贝尔与拉普拉斯两组子战术并分别提取三卡核心/可替代卡；大轴按系列聚合未自动输出（部分满足）。

8. **是否能自动识别消防员与消防战斗机的配套关系？**
   能。通用分析在 `vs.ydk` 仅凭语义自动产出 `conditional_chain` 轴 `ax_a3a23e4d4772`：`38339996 脉冲灭火员` 条件输出 `summon deck`（filter 命中 `64612053 空中灭火机`），结合战斗机自身的特召/抽牌输出，得到独立输出面：手坑干扰/解放、从卡组特召战斗机、战斗机登场触发（抽2弃1 为条件输出）、场值与属性资源；无消防员专用规则或卡号硬编码。真实引擎场景 `ff_chain_summon_draw` 验证连锁、解放、卡组特召、抽2弃1；`ff_normal_summon_trigger` 验证通召消防员触发战斗机手牌自跳；`F5` 16 个投入向量全部计算。

9. **是否能识别消防员在对击斗魂中的炎属性价值？**
   能，且区分条件。`counterfactual.py` 对 vs 卡组：
   - 基线：FIRE provider 6、FIRE reveal consumer 8；消防员移除后 provider 5、`satisfies_fire_reveal=false`；禁用效果保身份后仍为 FIRE provider 且展示条件成立、但手坑/连锁失效；改属性 WATER 后展示不成立、provider 降为 5；替换成灰流丽(FIRE 手坑) 展示与手坑都成立，替换成增殖的G(EARTH) 展示不成立，替换成蛟龙(FIRE VS) 展示成立但通用手坑面失效。
   - 引擎回放证实：螺禅展示 FIRE 手牌不消耗该卡，之后灭火员仍可发动；灭火员被解放后下一回合 FIRE 展示不再被提供（属性丢失）；同一张手牌可先后满足螺禅与蛟龙两次展示；FIRE+DARK 多属性展示 e4 破坏同列怪兽且不消耗手牌；灰流丽作为 FIRE 替换可被展示，G(EARTH) 不可被 FIRE 展示。
   - F6 宿主：16 副宿主中仅 `original_vs` 与用户真实 `md_他妈西` 具备 VS FIRE 消费者（替换后均为 8 个消费者、5 个多属性 FIRE eid、6 个 FIRE provider）；中性宿主和其它 13 副无 FIRE 消费者，但消防员+战斗机组合链在 16 副宿主均保持 active（因为它只需要战斗机在卡组）。

10. **消防员 3+1 投入比例在不同维度表现如何？**
    精确 16 向量计算（`multiprob_report.json`，5 张手牌，补齐基础 34 张为 40 张；原始 base 两卡被剔除记录在 `base_dropped_for_16_vectors`）：
    - `x=(0,1)`：P(FIRE资源)=0.125，但 P(手坑合法)=0、P(战斗机投入手牌)=0.125、P(自跳线)=0。
    - `x=(1,1)`：P(灭火员在手)=0.125、P(战斗机在手)=0.125、P(手坑合法)=0.112、P(自跳线)=0.013、P(FIRE资源)=0.237，P(手坑实现|持有)=0.897。
    - `x=(3,1)`：P(灭火员在手)=0.338、P(战斗机在手)=0.125、P(手坑合法)=0.302、P(自跳线)=0.035、P(重复灭火员)=0.036、P(FIRE资源)=0.427、P(手坑实现|持有)=0.895。
    - `x=(3,3)`：P(灭火员)=0.338、P(战斗机)=0.338、P(手坑合法)=0.337、P(自跳线)=0.098、P(FIRE资源)=0.577。
    - 对比：3+1 在“手坑合法率/上手中灭火员/FIRE 资源”上优于 1+1，但 3 张灭火员导致重复手牌概率 0.036、战斗机全上手风险；3+3 提高自跳与 FIRE 资源但增加重复。这里分别报告 holding 与 realization（手坑合法需要对方场上有怪兽效果发动；自跳线需要通召权），不预设 3+1 最优。

11. **是否能从完整斩机系统自动提取小型战术组件？**
    能。`tactics.auto_solve_deck` 对斩机额外卡组 Xyz 目标自动求解并编译：达朗贝尔与拉普拉斯共 12 条 tactic，5 条真实引擎验证通过。代表组件：
    - 达朗贝尔 `be24cd7caea820ee`：手牌 `{西格玛 27182739, 减武 16360142}` → 3 张核心 `{减武, 西格玛, 达朗贝尔 85692042}`（engine_verified）。
    - 拉普拉斯 `b83afe56a3e83e06`：手牌 `{圆武 36521307, 减武 16360142}` → 核心 `{圆武, 减武, 拉普拉斯 88021907}`, 西格玛为可选/素材结果（engine_verified）。
    - 其他 tactic 标 `model_infeasible:VIOLATED` / `SATISFIED_WITH_ASSUMPTIONS`，不冒充已验证。

12. **是否能解释 R25.3 中不同投入比例的变化？**
    是的，并纠正了文字错误：预算 B=5→8 时概率 0.086→0.202，主要靠圆武/径武/挖矿增加；B=10 加入减武/西格玛后概率 0.270 且新激活 20 条战术（active 23）；B=12 为 0.346（并列 3，含径武 2）；B=15 为 0.439（并列 3，主解径武 2）；B=16 为 0.466（无 `budget_le_16.ydk`，独立评估不可做）；B=20 为 0.479（并列 2）。独立的 `r253.prob.evaluate` 对已有 6 个预算 YDK 全部与 R25.3 概率一致（误差<1e-9）；B=16 缺少 YDK。**径武正确摘要：B=10..12 为 1，B=13..15 为 2，B=16..20 为 3**；原“10..18 恒为1”在 13–18 错。

13. **是否能识别耀圣与狱神的内部结构？**
    部分能。耀圣卡组自动产出 6 个轴（4 个检索入场链、1 个条件链、1 个额外素材超边）；两个 bridge 卡 `10266279 狱神影精-朱诺白化精` 与 `12375297 耀圣诗之狱神精` 同时携带 472/462 setcode；图中有 10 条跨子系统直接关系（耀圣→狱神 8 条：7 target_demand +1 recycle；狱神→耀圣 2 条 pay_cost）；共有检索者/共享目标/entrysteps 已列出（`yaosheng_axis_report.json`）。但当前只能给出关系层方向与候选，不能自动证明完整连续互转路线。

14. **是否存在自动推导出的轴间互转？**
    有**候选级**但非完整强验证：自动图发现耀圣→狱神 8 条、狱神→耀圣 2 条定向资源关系，以及共享 bridge；例如 `85976588 福尔图娜` 的 recycle 关系指向 `25661743 忒耳弥努斯`，以及 12375297 墓地检索耀圣；未构造并引擎验证一条实际 A→B 的动作序列，因此按“候选/待确认”，不宣称完整互转轴。

15. **是否发现不同系列之间的实际配套？**
    分层回答：
    - 池自动发现：50/100/200 池产出 529/1056/3909 候选，其中 specific 74/153/1065，但**没有候选经过真实引擎完整验证**；大量 specific 是素材兼容或语义过宽关系。
    - 真实宿主/反事实：在 VS 与用户真实 `md_他妈西` 卡组中，R-ACE 消防员组与 VS 的 FIRE 展示/多属性展示形成引擎级配套（8 个 FIRE consumers，灰流丽 FIRE 替换/属性丢失等 6 个 VS 引擎场景 + 消防员链路场景）；耀圣狱神 bridge 的跨子系统关系是真实文本/语义依赖（D 例）。
    - 因此“存在字段之外的实际跨系列资源配套”有真实证据；“通用池搜索已自动找出并验证”尚未达成（0）。

16. **有多少跨系列战术经过真实引擎验证？**
    严格口径：**池自动发现的跨系列完整战术 = 0**。真实引擎验证总数：14 个受控场景全部通过（8 个消防员/战斗机场景 + 6 个 VS FIRE 展示/替换/多属性场景）；这些场景验证了跨系列/跨系统的资源交互（如 R-ACE 在 VS 宿主中的展示、消耗、属性丢失），但不是由池搜索自动生成的完整多系列 chain。

17. **是否发现玩家没有提前提供的合法战术组合？**
    求解器本轮生成了多条新 tactic 并有多条通过真实引擎：拉普拉斯 `b83afe56a3e83e06`/`5198ddf4520fcb7e`（手牌 `{圆武,减武}`）、达朗贝尔 `be24cd7caea820ee`/`e35d1e0fdd3f525f`/`a1e5816e0034b7ed`（手牌 `{西格玛,径武}` 等）。这些不是玩家输入、不是硬编码，由通用求解器从 YDK 产生；与历史 R25.3 预置战术库是否逐条相同尚未人工逐条核对，保守表述为“程序新生成的合法引擎验证组合”。跨系列池发现目前无新验证组合。

18. **哪些组合实际上只是泛用补点或身份相似？**
    - 池 200 中 generic_staple 1571、identity_or_cost_dependency 1273（占 3909 的 73%）；50 池为 392+63/529。
    - 三张不同系列 4 星自跳 + 泛用 4 阶（C）：被排除为轴，仅保留素材候选。
    - 三张灰流丽/同类手坑（B/K）：在无宿主需求时不成立轴；在 VS 中仅为宿主依赖的属性资源。
    - 同系列无调用关系的两张卡（H，自动找出的实例 `28642461 / 53792930`）：判为不配对；按系列聚类会误判。
    - 通用检索魔法（J，增援类）：标 `provider_generic_no_setcode/generic_staple`，不当轴。
    - 同一怪兽指向多个泛用额外（L）：只是共享素材选项，不拆成多个独立轴。

19. **自动识别结果存在哪些误报和漏报？**
    误报/噪声：`place_field/target_demand` 语义过宽导致 3 卡链候选大量泛用陷阱-场地组合（如 炼狱的落穴/K9/兰卡之虫惑魔）；池超边把等级兼容当候选，部分未执行；`reveal_multi_attribute` 兼容矩阵仍有高重叠（VS 13 轴中 9 个 lock_conflicts、各关系计数高），需要按核心卡/共享目标解释而非当结论。已修：同名重复轴去重；泛用素材不进入 axes；兼容矩阵的泛用 joint_gain 输入爆炸已收窄。漏报/限制：D 的堆墓→墓地检索两步小轴未合并；F 四卡跨系列复合轴未合成；E 连续连接无收益时不识别、有收益的链路也未建模；S 无限循环无外部价值未检测；R 锁冲突的换序共存未建模；求解器仅支持 Xyz，Link/Synchro 无法验证；K9-17号 饭纲 e2 的对手连锁条件未进 R252 状态模型导致引擎验证未覆盖。

20. **轴之间能否进行联合资源分配？**
    当前能给出**关系层**：`compat.compatibility_matrix` 对每对轴输出 10 个定向关系（资源转换、身份协同、槽位共享、cost 协同、通召竞争、锁冲突、资源竞争、韧性互补、联合增益、外部资源需求），无加权标量；`multiprob.pair_probabilities` 给出两张 tactic 的精确 5 卡概率（A、B、A∨B、A∧B selectable、A∧B joint same route）。预算 12 的示例：tactic 0/2 的 P_A=0.126、P_B=0.057、P_or=0.169、P_both_selectable=0.014、P_joint=0（共享牌/资源不能同路线同时满足）。尚未做多轴联合最优分配的全局求解器。

21. **程序能否在不依赖人工权重的情况下解释组件价值？**
    能给出可验证解释而非综合分：反事实 A–F 的 `deck_capability_score` 变化（消防员+战斗机 `I=3`：F_empty=86, F_a=88, F_b=89, F_ab=94；两个独立对照 `I=0`）、精确超几何概率（16 向量）、真实引擎合法性/动作序列、替换/属性变更后的 FIRE provider/consumer 计数。局限：`F` 是语义 tag 能力计数，不是胜率；没有人工权重，但也不是完整游戏价值函数。

22. **当前方案能否用于自动选择构筑所需的轴？**
    还不能直接完成 40 卡自动构筑。可用部分：给定 YDK 自动找轴/组件/替代/冲突/概率，并给出已验证或候选战术；不能：自动生成最优 40 张卡组、跨多轴联合最优分配、对所有非 Xyz 战术求解验证、处理全部条件/顺序。下一阶段才可把轴候选+概率+兼容矩阵接到构筑优化器。

23. **推广到完整卡池还存在哪些计算或语义障碍？**
    实测（冷进程）：50/100/200 池图耗时 19.6/21.0/36.1s，关系 421/1142/4816，超边 8/27/64，候选 529/1056/3909，RSS ~110/127/162MB。障碍：profile 冷启动占据主要时间（约按卡数线性到超线性）；关系数随素材/目标组合爆炸；语义解析覆盖不全（条件窗口、代价、Lua 自定义条件、Link/Synchro 手续）；求解器仅覆盖 Xyz 且每候选求解昂贵；无全池已验证缓存与不可行剪枝的完整 pipeline；完整 14810 卡需要需求侧索引、参数化动作、等价资源归并、增量计算和更强的语义错误率控制。

24. **下一阶段距离自动构筑 40 卡卡组还缺少什么？**
    1) 覆盖 Link/Synchro/Fusion/Ritual 的合法动作求解器（并补齐对手条件/顺序状态）；2) 语义提取的覆盖率与精度审计（补全 effect/demand/supply/locks，减少误报）；3) 轴级候选的自动引擎验证缓存与剪枝（demand index、hypergraph search、不可行条件）；4) 多轴联合概率/资源分配优化器与起手/续航目标，而非固定权重打分；5) 40 卡合法性/数量/副本预算下的自动构筑与反事实消融；6) 与真实卡池的规模化性能优化。当前优先完成的是轴识别与验证基础，不是 GA/权重构筑。

---

## 二、自动识别出的真实轴（摘要）

- **VS (`vs.ydk`)**：13 个候选轴（4 条件链、3 检索入场链、3 属性展示网络、3 具体额外素材超边）+ 6 个泛用素材候选。消防员轴 `ax_a3a23e4d4772`；螺禅/战士均在同卡多轴中。
- **斩机 (`zhanji.ydk`)**：10 个轴（3 条件链、2 检索入场链、3 具体额外素材超边、2 求解器 Xyz 战术轴），求解器 12 编译 / 5 引擎验证；另外 5 个泛用素材候选。
- **耀圣 (`yaosheng.ydk`)**：6 个轴（1 条件链、4 检索入场链、1 具体额外素材超边），9 个泛用素材候选；bridge 与跨子系统关系见 Q13。

## 三、真实引擎回放（全部通过）

`engine_cases_results.json`：14/14 场景 ok，耗时约 1.8s。代表性场景：
- `ff_chain_summon_draw`：对手发动 `85087012` → 灭火员连锁解放自身从卡组特召战斗机 → 对手增援 → 战斗机抽 2 弃 1；检查 `ff_handtrap_chained/fighter_summoned_from_deck/fighter_draw_trigger/discard_in_grave` 全 True。
- `ff_no_deck_target`：卡组无战斗机时手坑不提供。
- `ff_f4_target_in_hand/grave/field`：战斗机不在卡组时手坑不提供。
- `vs_reveal_then_handtrap`：展示 FIRE 不消耗，随后灭火员仍可用。
- `vs_attr_lost_after_handtrap` vs `vs_reveal_available_baseline`：灭火员解放后下一回合火属性展示不可用，基线可用。
- `vs_same_card_two_reveals` / `vs_multi_attr_reveal_e4` / `vs_swap_fire_handtrap_huiliu` / `vs_swap_earth_handtrap_g`：同卡两次展示、FIRE+DARK 多属性破坏、灰流丽替换成立、G 替换不成立。
- 文字/卡资料差异已记录：`38339996` 实际为 3 星 FIRE 战士（不是 4 星），效果是“解放”自身而非“丢弃”；`64612053` 为 6 星 FIRE 机械。引擎与 Lua/文本一致。

## 四、反例与边界（H–Z）

冻结说明：`acceptance_cases.json` 在本轮最终评估运行前冻结并记录 sha256；算法在冻结前已在本会话修改过多轮，因此不冒充相对会话起点的预注册。`boundary_results.json` 记录了 26 例（A–G + H–Z）的当前程序观测与限制；其中 H–Z 覆盖同系列无关系、跨系列一对一依赖、通用检索、泛用手坑、共享素材选项、无联合收益、正联合贡献、嵌套子轴、共享关键卡、锁冲突、换序依赖、无限循环无外部价值、非消耗展示、上下文不可替代、无卡差干扰、潜在 vs 已兑现、额外-only、抽到即自肃、跨系列间接链。明确标为未建模/限制的不冒充通过：F 复合四卡轴、D 两步合成、R 换序、S 循环、E 有收益链路；Z 仅候选且无引擎验证。

## 五、性能与规模

| 项目 | 数值 |
|---|---|
| vs 图构建 / 轴识别 | 14.8s / <0.1s（profile 冷启动在图阶段） |
| yaosheng 图 / 轴 | 11.0s / <0.1s |
| zhanji 图 / 轴 | 11.4s / <0.1s |
| 求解器（2 个 Xyz 目标，12 编译，5 verified） | 1.9s |
| 引擎 14 场景 | 2.3s |
| F6 宿主 16 副 | 61.7s |
| 50/100/200 池（冷进程） | 19.6s/21.0s/36.1s，RSS 110/127/162MB（前次测量） |
| profile cache（一次进程） | hits 3574 / misses 302 / maxsize 4096 / currsize 302 |

## 六、复现命令

```bash
# 通用 YDK 分析（多轴、兼容、反事实、导出）
python -m experiments.circular_v2.r254.analyze \
  --deck experiments/circular_v2/r23/decks/vs.ydk \
  --discover-axes --verify --compat --counterfactual --relations \
  --export experiments/circular_v2/r254_results/cli_demo.json

# 跨系列池发现（冻结 pools 文件，可用 --size 50/100/200）
python -m experiments.circular_v2.r254.discover \
  --pool experiments/circular_v2/r254_results/cross_archetype_pools.json \
  --size 50 --cross-archetype --verify \
  --export experiments/circular_v2/r254_results/cli_pool_demo.json

# 测试
python -m pytest experiments/circular_v2/tests/test_r254_core.py \
  experiments/circular_v2/tests/test_r254_engine_axes.py -q
python -m pytest experiments/circular_v2/tests -q

# 重新生成核心报告数据
python -m experiments.circular_v2.r254.run_all
```

## 七、交付文件

- 报告：`ROUND254_REPORT.md`、`ENGINE_OR_PACKAGE_MODEL.md`、`CROSS_ARCHETYPE_DISCOVERY.md`、`R253_CORRECTIONS.md`
- 数据：`r254_results/` 下 `vs_axis_report.json`、`zhanji_axis_report.json`、`yaosheng_axis_report.json`、`compat_report.json`、`multiprob_report.json`、`engine_cases_results.json`、`boundary_results.json`、`acceptance_cases.json`、`acceptance_freeze.json`、`cross_archetype_pools.json`、`cross_archetype_results.json`、`r253_corrections.json`、`perf.json`
- 回归测试：`experiments/circular_v2/tests/test_r254_core.py`、`test_r254_engine_axes.py`（新增 12 项）；既有 `test_r252_core.py` 因同名不同实体可作素材的修正，更新期望从 5 手牌/11 解 → 6 手牌/12 解。完整套件：**368 passed in 185.37s**（356 既有 + 12 新增）。
