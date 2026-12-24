# R23 实验报告：基于身份、效果语义与资源供需的动态卡片角色识别

## 一、20 个核心问题速答

1. **卡片身份与效果是否分离？**
   是。`r23/identity.py` 从 `cards.cdb` 解码 `(type 位掩码, race, attr, level/rank/link, atk/def, setcode 字段)`；`r23/effect_parse.py` 从 R12 语义索引 + V2 原始 Lua AST + 规则文本回退生成 `(demands, supplies, triggers, locks)`；角色模型只消费 `identity` 与 `effects`，两者互不覆盖，也不以卡号/卡名硬编码分类。虚拟身份通过 `identity.register_virtual()` 在内存叠加，写入 `cards.cdb` 为 0 次，MDPro3 只读。

2. **角色如何确定？**
   角色是带证据与条件的谓词，不是互斥标签或永久强度分。每张卡按上下文 `S0..S6/S_extra_field/S_extra_removed` 在有限深度与预算内做本地状态搜索，结合静态需求/供给扫描，产出 `starter_direct / starter_pseudo / starter_indirect / starter_conditional / extender_pre / extender_post / plus_earner / search_access / revive_utility / interaction / utility / material_for_extra / normal_summon_body / engine_piece / brick_in_hand` 中的任意组合。现实卡组中多数卡为多角色：用户验收 21 卡中 17 卡为多角色；独立留出 30 卡中 26 卡为多角色。

3. **状态体系是否区分未知？**
   是。单卡总体状态与角色状态可取 `confirmed / conditionally_valid / budget_exhausted / insufficient_info / semantic_unsupported / no_evidence`。未观测到有效转换时保留 `unknown_note` 与 `unmodeled`，**不自动判为废件**；`brick_in_hand` 仅表示“手牌起手无独立有效转换”，同时保留 `engine_piece/material_for_extra/extender_post` 等其它上下文价值。10 副卡组 332 张卡中，语义状态 `ok` 184、`partial` 142、`unindexed` 6；总体状态 `confirmed` 288、`conditionally_valid` 41、`insufficient_info` 2、`semantic_unsupported` 1，均按对应状态输出。

4. **动点的 direct / pseudo / indirect 如何区分？**
   `starter_direct`：`S0_lone`（单卡在手、空场空墓）出现确定性有效扩张路径；`starter_pseudo`：`S0_lone` 失败但 `S1_filler`（额外一张任意手牌）或 `S1_partner`（匹配手牌条件的伙伴）成功，作为反例记录；`starter_indirect`：单卡只产生 `send_to_grave` 类间接资源、需要其它卡承接；`starter_conditional`：如陷阱需先盖放（`S5_trap_set`）。抽牌（`draw`）不当作确定性动点。

5. **有效可扩张资源如何定义？**
   以有界可达性 `Reach(S,h)` 定义：从状态 `S` 在深度 `h`、预算 `B` 内经合法动作（通常召唤、自跳、发动、额外召唤、触发处理）到达的状态序列中，只要出现新的确定性动作/召唤/检索/额外卡组转换（`pending_trigger / extra_deck_resource / card_usable / board_converts_to_extra` 等证据）即认为越过“有效扩张”。

6. **补点如何区分前置与后置？**
   `extender_pre`：`S2_field_body` 已有身板时用本卡达到有效扩张，且相对 `S0`/基线向量严格改善；`extender_post`：在 `S4_grave_self`、静态墓地触发/主动墓地效果、或需要匹配场上资源的需求下成立；仅被通常召唤当作通用素材的普通怪兽不再误判为补点（`effect_used` 门槛）。

7. **方向性兼容矩阵 `M_ij / N_ij` 是什么？**
   `compat.py` 为卡组内每对卡生成有向边 `provider → beneficiary`，边类型为 `fetched_by / hand_cost_partner / material_for_extra / board_target / supply_targets`；`M_ij` 读作“i 帮助 j”，反向单元格读作 `N_ij`。矩阵以稀疏边写入每副卡组 JSON/HTML，并在矩阵页同时用 →/← 展示两方向。超边（多卡共享检索目标、素材、手牌条件、场上条件）存入 `hyperedges`；资源冲突按类别统计：同名/同效果次数、通召权、卡组目标重叠、额外素材候选重叠、额外怪兽区域、手牌消耗重叠。

8. **局部资源记账是否避免重复计数？**
   是。状态增量只由动作实际改变的区域计算：例如圆武 `S0` 轨迹为 `activate e1`，记录 `hand→field`（圆武，1）与 `deck→GY`（斩机 径武，1），`metrics = board:1, deck_sent:1`；不把“手卡→场上”同时算作手牌消耗与场上新增两份资源。赞圣 `S0` 轨迹 `赞圣(szone→GY) + token(0)` → link1 镇魂棺 → 解放镇魂棺 summon 锻冶师，每一步只记新增区域与事件。

9. **动点质量向量、通召权与干扰暴露如何处理？**
   不设单一强度分；质量以资源向量 `(max_extra, max_fetched_sent, max_board, effective_records)` 与角色条件表达。通召权作为资源冲突类别 `normal_summon` 输出；泛用陷阱/手坑（灰流丽、无限泡影、效果遮蒙者、屋敷童、锁鸟、增殖的G、墓穴/抹杀指名者）作为独立 `interaction` 角色并带 `needs_window` 条件，不用人工权重合成。真实引擎验证见 `engine_validation.json`。

10. **身份变化反事实如何做？**
    独立内存 overlay（虚拟卡号 `990000001+`，不冲突真实卡号）+ 效果语义复用基准脚本，不改原库。完成 7 个边界案例 F–L 与 7 组身份矩阵（等级4→5、光→暗、电子界→恶魔、调整开关、去字段、恶魔·光→战士·地），具体结果见 `CARD_IDENTITY_COUNTERFACTUAL.md`。多数核心角色保持不变，仅与身份匹配相关的角色改变（如圆武等级4→5 失去 `normal_summon_body`；镇魂棺失去 `material_for_extra`；边界 F 陀螺失去 `material_for_extra/engine_piece`），`effects_semantics_equal` 全部为真。

11. **主卡组与额外卡组如何联合分析？**
    `extra_deck.py` 对每张额外卡解析素材文本、逐素材部分列出主卡组候选与示例组合，标注 `support_main`；输出重叠素材池、主卡组多额外共享覆盖；替换反事实移除一张额外并加入另一张，重算受影响主卡角色。10 副卡组全部产出额外联动统计；例如冰结界替换 `加速同调士→元素英雄 绝对零度侠` 重算 17 张主卡、产生 13 条角色变化；刻魔替换 `光道宰制者→赫焉龙` 重算 20 张主卡、产生 9 条角色变化。详见 `DECK_STRUCTURE_ANALYSIS.md`。

12. **真实卡组分析覆盖哪些？**
    10 副：斩机、耀圣、英雄、征服斗魂、白银城、疾行机人、教导、刻魔光道珠泪、冰结界(本地构筑)、随风旅鸟(本地构筑)；共 332 张去重卡分析、每副输出 `deck_<name>.json/csv/md`。三副优先卡组（斩机/耀圣/英雄）与补充卡组均给出逐卡角色、条件、语义状态、未知项、兼容矩阵、超边、冲突与起手概率。

13. **多卡超边与起手概率如何计算？**
    `probability.py` 用精确组合 DP 在卡组计数（含同名投入上限）上枚举 5 张起手，得到各角色出现概率、角色共现、核心卡数量分布；同时用独立种子蒙特卡洛抽样对照真实引擎风格洗牌。10 副卡组 1000 次抽样与精确值最大绝对差 0.015–0.041。斩机/耀圣/英雄起手任一动点分别 74.2% / 78.3% / 85.1%，动点+补点 72.4% / 65.8% / 78.2%。同时检查前 5 张同名重复、兼容对、多角色占用。

14. **真实引擎/原始 ocgcore 验证了什么？**
    `engine_validation.py` 只读调用本地 ocgcore（经 `DuelSession`/`Driver`），记录 16 条初始合法动作探针与 5 条动作序列，不改 MDPro3 目录。实测：陀螺给出 `spsummon` 与 `summon`；圆武给出 `activate` 自跳；照魔师无手牌时仅 `summon`，加入另一张手牌并置入冰结界调整目标后可召唤→发动并丢弃手牌→从卡组特召 `23950192`；镜魔师需先召唤并在场上有可解放怪兽时出现 `activate`，解放后产出 token；死者苏生无墓地目标只能盖放、有墓地目标才能发动并复活 `16360142`；强欲之壶发动后抽 2 张且不产场；镇魂棺/赞圣手牌独自状态与模型一致。

15. **自主验收 A–N 表现？**
    用户验收 14 组（A–N）共 21 张卡，预期冻结在 `acceptance/user_cases.json` 与 `expected_frozen.json`，分析器源码不 import `acceptance`。结果 21/21 匹配，0 预期外角色；其中 18/21 带条件或部分语义状态，无任何卡被永久判为无价值。

16. **至少 30 张独立留出卡表现？**
    30 张留出卡（不在 A–N）匹配 27/30（90%），断言通过 71/76。3 个冲突如实保留：金满而谦虚之壶（模型判 `starter_direct`，预期 `search_access/utility`；局限：卡组顶翻牌检索被当作可选检索，未建随机顶牌语义）；命运英雄 魔性人（模型在 `extender_post/material_for_extra/engine_piece` 外标 `brick_in_hand`；定义冲突：手牌确实无独立转换，但墓地/除外有价值，状态应视为条件性手牌废件）；假面变化（模型给 `engine_piece/brick_in_hand`，未识别需场上英雄+额外假面英雄的二段转换，预期 `extender_post/utility`）。

17. **回归测试？**
    既有 288 项 + 新增 R23 10 项 = **298 passed in 130.00s**。新测试文件 `tests/test_r23_model.py` 覆盖素材解析、虚拟 overlay、核心角色正反例、精确 DP 对暴力枚举、兼容矩阵/超边/冲突、额外替换、身份反事实、真实 ocgcore、验收隔离、手牌伪动点伙伴条件。

18. **性能？**
    单次全管线（验收、反事实、16 引擎探针、10 副卡组分析、可视化）约 8.6 秒（`performance_metrics.json: total_sec = 8.6`，不含测试套件）；冷启动重算 10 副 332 张去重卡的角色共 1.55 秒，缓存后每副整副 0.21–0.55 秒（`--jobs 2` 多进程可用）；精确起手 DP 每副约 0.01 秒；引擎探针 16 条约 2.6 秒。

19. **数学模型局限？**
    详见下文“模型局限”：部分 R12/V2 语义仍落为 `numeric_check / location_count / event_reason` 未建模；融合魔法素材调用未完整建模；被动持续限制依赖文本回退；敌方场面/连锁窗口只有简化上下文；卡组顶随机翻牌与同名替代规则不完整；token 只在部分路径建模；`hopt` 共享按解析键近似；`interaction` 窗口按 quick/trigger 条件近似；额外替换重算采用较低深度预算的受影响子集，未对所有主卡重算；结果依赖 R12 索引与 V2 脚本版本。

20. **后续建议？**
    优先补 3 类语义：`numeric_check`（等级/数量阈值）、`event_reason/trigger` 条件、融合/仪式/连接素材的具体召唤魔法；引入对手场面状态与连锁窗口上下文；把引擎合法动作自动对齐为每个上下文的正反例；扩大留出集与身份变体；在模型可信后，再考虑用精确起手与矩阵做约束求解/组合搜索（而非恢复完整斩杀/MCTS/GA 路线）。

---

## 二、模型局限（诚实边界）

- **局部模型，不是完整决斗**：不做完整战斗、斩杀、MCTS、GA 或 40 张全局优化；探索深度默认 4–5、预算 260–350。
- **语义来自现有解析管线**：R12 索引 + V2 AST 的未建模节点（`numeric_check`、`event_reason`、`location_count`、部分 `op`）被保留为 `unmodeled` 并降低语义状态，不会伪装为确定结果。
- **特殊召唤/融合**：融合魔法的素材调用链多数仍标 `fusion_summon_materials_unmodeled`；英雄卡组中 `融合命运` 类卡的联动因此偏保守。
- **被动持续效果**：冰结界术者/莱蓬等由文本规则兜底归入 `interaction`，未细分“永续效果只在特定阶段”的窗口。
- **随机/卡组顶**：金满而谦虚之壶这类翻卡组顶的检索无法表达随机顺序，被过宽地判为直接动点；报告保留为预期外冲突。
- **状态与同名限制**：同名/共享 `hopt_key`、同名投入次数已计入概率，但替代卡名、规则文本特例未全覆盖。
- **额外反事实近似**：替换分析只重算受影响主卡子集（≤20 张）并以较低深度预算运行，结果用于方向性洞察，不保证全局最优。

## 三、产出位置

- 代码与测试：`experiments/circular_v2/r23/`、`experiments/circular_v2/tests/test_r23_model.py`
- 结果与数据：`experiments/circular_v2/r23_results/`（逐卡 JSON/CSV/MD、验收、反事实、引擎验证、精确概率、HTML 工具）
- 文档：本文件及 `CARD_ROLE_MODEL.md`、`RESOURCE_SUPPLY_DEMAND.md`、`CARD_IDENTITY_COUNTERFACTUAL.md`、`STARTER_EXTENDER_VALIDATION.md`、`DECK_STRUCTURE_ANALYSIS.md`
