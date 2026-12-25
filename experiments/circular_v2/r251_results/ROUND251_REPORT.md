# R25.1 报告

分支 `experiment/circular-v2-solver`，worktree `build/circular-v2-solver`。本轮全部实验可复现：`python -m experiments.circular_v2.r251.run_all`；回归测试 `python -m pytest experiments/circular_v2/tests -q` → **337 passed**（168.68s）。结果 JSON 在 `r251_results/`，冻结清单 `freeze_manifest_r251.json`，隔离审计 `isolation_audit_r251.json`。

## 30 问直接回答

1. **reached 误判几例？** 4 个给定反例中旧公式全部判 true；新公式 3 例改判 false（`6/2/2`、`6/0/0`、`6/6/4`），第 4 例（`6/8/6`）两式均 true。旧公式对 `6/0/0` 也判 true（`min(6,0)=0`，`0>=0`）。不降低 target。
2. **去掉“6 阻抗”预设后终端是什么？** 斩机五卡手（budget 80）得到 15 个 `impedance=1` 终端（拉普拉斯：`removal 1 / discard 1`）与 25 个 `impedance=0`，最佳场 `[60303245, 88021907, 74652966]`；不是 6 阻抗。8 布尔：goal_met=False、capabilities_identified=True、abstract_plan_found=True、legal_order_found=True、engine_verified=False、response_window_realized=False、budget_exhausted=True、search_complete=False。
3. **R25 六阻抗还能跑吗？** 旧抽象计划能跑出 488 节点 14 步，但该计划含非法动作（见第 4 问）；修正后模型不再产出非法第 3 步，真实引擎中未拼出 6 阻抗终态。
4. **首个规则错误？** R25 五卡计划的第 3 步 `extra_xyz_summon 87804365→88021907`：超阶乘当回合盖放不能发动（需上回合 `trap_ready`），墓地无斩机怪兽，场上仅 1 只 Lv4，不满足拉普拉斯 3×Lv4。引擎 `SELECT_IDLECMD` 列表确认不含 `activate:c87804365` 与 `spsummon:c88021907`。
5. **V2 自动约束抽取几类？** 五类字段 P（前提）/R（需求）/C（cost）/E（效果产出）/L（次数限制）/T（时点/触发事件）；全池分支审计：分支卡 12,465/13,221（94.28%），分支效果 20,885，其中 parsed 19,766（94.64%）、legality_irrelevant 1,066（5.10%）、present_unparsed 53（0.25%）；标签计数 resource_affecting 12,486、target_filter_affecting 12,427、resolution_affecting 1,351、legality_irrelevant 5,252。旧 93.93% 是“存在 If/Cond”粗判，不等价于未支持。
6. **剩余 raw/文本缺口？** 13203964 驱动蛇仅 overlay raw Lua、不在 V2 DB（无 action）；多段程序效果（87804365 超阶乘、74652966 炽魂代码人）为通用模式识别，非全卡覆盖；`IsSummonType/IsLinkCode/IsCanBeLinkMaterial/IsHasEffect/IsImmuneToEffect/IsCanBeEffectTarget/GetSequence` 等过滤方法未建模；连接区/箭头/EMZ 位置未建模；复杂激活条件按 unmodeled_condition 处理。
7. **过滤准确率？** 9 个真实引擎差分场景 9/9 集合一致，测试范围内假阳 0、假阴 0；另修正 setcode lane、Below/Above 阈值、`_zones` 下标、否定存在、同调非调整过滤分离。
8. **素材准确率？** 同上 9/9（Xyz 3×Lv4、Xyz 2 只/混等级、Link-5 需 3/4/5 只效果怪兽、同调水晶翼调整+非调整同调、无调整、Link1 通常怪兽空集）。修复：同步/超量/连接程序解析、Link 最大素材数、融合 `insf`、召唤类型 `IsSummonType`。
9. **能自动生成斩机手写依赖吗？** Z1 对账 6/7 假设单元匹配；自动编译 40 卡→64 actions、39 卡有 action；缺 13203964（不在 V2 DB）。
10. **发现哪些遗漏？** 13203964 未在 V2 DB；程序效果需通用 pattern handler；过滤方法/连接区/EMZ/序列未建模；复杂条件未建模；`_caps` 曾漏 `granted:e1@effop` 归属（已修）；OR 组覆盖（已修）；trap_ready 时点（已修）。
11. **从终端效果反向推导？** 抽象 A–Z 27 场景 AND-OR 反向求解与独立暴力 oracle **27/27 一致**（含循环/消耗/共享/联合不可达）；真实卡多层反向求解器未完成。
12. **多合法起手？** 真实卡未计算多起手枚举；抽象场景 Q（少初始卡多卡组目标）验证“存在不可比最小解”并 27/27 匹配。
13. **泛用 cost vs 命名卡区分？** 模型区分 R/C（命名卡过滤器 vs 泛用属性/类型/卡组 cost）与概率分组（`named_groups_probability`）；斩机示例 P(≥1 圆武)=0.33755、P(圆武+另一 Lv4 斩机)=0.09798、P(圆武+超阶乘)=0.03548。
14. **共享资源？** 抽象 F/U/N/O/W 覆盖共享次数与共享实体，27/27 通过；真实斩机仅部分（手牌/场地单份素材、count_limit 组），未做完整共享求解。
15. **各自可达联合不可达？** 抽象 P/F/U/Y 覆盖并 27/27；真实斩机未证明或找到实例。
16. **只靠 Circ（圆武）能产出几个能力？** 未单独计算；R25 target_units 消融显示 target=1 时 1 步 `normal_summon` 即 reached（2 节点），说明旧判据极易误判；R251 单卡圆武起手搜索未单独跑。
17. **一场决斗内 6 阻抗？** 未验证；真实引擎只验证了拉普拉斯 1 个阻抗终态与其诱发效果询问。
18. **耀圣终端自动发现？** 单下级起手 50 节点内找到 `impedance 1 / removal 1 / discard 1` profile；水晶翼程序解析且引擎差分通过；未找到 6 阻抗。
19. **从语义重新发现 R13 路线？** 未完成；W1 自动抽取 3 个触发事件（召唤无效/特召无效/连锁无效）与 R 目标、E 破坏；W3 仅从 R12 索引统计事件提供者（SUMMON_NEGATED 50、SPSUMMON_NEGATED 48、CHAIN_NEGATED 381、CHAIN_DISABLED 253 张卡），R13 4 卡路线只做事后对照键。
20. **不同机制？** 未完成独立发现；已区分三类否定事件与 `CHAIN_DISABLED`，并记录索引层提供者数量。
21. **更少起手的合法路线？** 未完成；未证明 4 卡为魔女的一击最小起手。
22. **小战术组合？** 未完成；仅有抽象层 27 场景与斩机/耀圣 profile 级组合。
23. **真实跨系列 combo？** 未完成；已能计算 setcode 分组（耀圣 `{472:10, 462:5, 4119:2}`）与池内提供者查询。
24. **反向 vs 正向优势？** 抽象层：反向 AND-OR 直接给出最小初始集与联合可行/不可行（P/F/U/Y/Q），前向暴力需枚举初始子集（27 场景仍一致）；真实卡上只用正向做了冒烟验证，未做对比测量。
25. **CEGAR 合法率提升？** 未量化成百分比；记录 2 轮类反例修复（trap 时点/素材、阈值/setcode/自 cost/否定存在/IsSummonType）后引擎差分 9/9、拉普拉斯路线引擎通过、R25 第 3 步不再被模型产出；多轮自动 CEGAR 框架与 held-out 反例批次未完成。
26. **可泛化的修复？** `trap_ready` 时点、`materials` 程序匹配、`IsLevelBelow/IsLinkAbove` 阈值 ≤/≥、setcode 16-bit lane、自 cost 移除源、否定存在按 0 匹配、`IsSummonType` 保守判定、Link 最大素材=rating、OR 组不覆盖、EMZ 位置（`GetSequence` 近似）、`granted:` 归属。
27. **新留出卡组？** 8 套（r23/decks）：icebarrier_40、hero、fiendsmith、labrynth、floowandereeze_40、dogmatika、vs、speedroid；全部编译成功（24–41 卡、39–84 actions），正向冒烟 1–20 态，预算/未建模导致能力稀疏；未新增 ≥2 套全新卡组。
28. **全池反向查询成本？** 未测；实测单卡组冷编译 ~8.0s、热 forward 4.1 ms/态、峰值 RSS ~103 MB。
29. **尚未解决的数学/语义缺口？** 真实卡多层反向求解；多段程序效果通用性；条件/过滤 unmodeled；真实起手枚举与精确可达性；同时阻抗/响应窗口；概率与真实引擎采样分离（仅抽象覆盖概率有数值）。
30. **自动组卡还差什么？** 真实卡反向+联合最小初始集、完整程序效果、更多过滤/条件语义、多起手概率与引擎采样验证、搜索剪枝/规模、跨系列组合与可视化。

## 测试计数说明（322→327→328→337）

- 冻结提交 `26dcc1b` 上 `test_r25_core.py` 有 6 个 test 函数；在冻结代码上重新收集为 322 + 6 = **328** 项（R25 报告写的 327 为报告计数误差 1）。
- R251 新增 `test_r251_core.py` 9 项 → 当前 **328 + 9 = 337**，全套通过（337 passed）。

## 本轮已落地

- 新模块 46 个（≤200 行），五类约束编译、素材程序、过滤、状态/能力、前向搜索、8 布尔状态、新 reached、超图反向+独立 oracle、概率 DP、全池分支审计、真实引擎回放与差分、隔离审计。
- 修复通用缺陷：setcode lane、阈值 off-by-one、`_zones` 下标、否定存在、同调非调整过滤、Link 最大素材、融合 `insf`、EMZ 满场守卫、自 cost、OR 组覆盖、`granted:e1@effop` 归属、materials `IsSummonType`。
- 真实引擎：9/9 差分一致；拉普拉斯多步路线引擎通过并触发 `yes:c88021907`；R25 计划第 3 步引擎非法。

## 未完成与风险（如实记录）

- 真实卡反向求解、6 阻抗终态、魔女的一击少卡路线、耀圣/跨系列联合、CEGAR 自动多轮、可视化、全池性能基准均未完成。
- unmodeled 仍多（例如耀圣 19 项、fiendsmith 20 张卡），严格模式下偏保守，可能漏解。
- 8 个留出卡组只做了确定性冒烟搜索，不构成泛化准确率结论。
