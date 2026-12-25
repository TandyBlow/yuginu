# ROUND24 报告：五卡起手资源分配、冲突、互补与手牌利用率

分支 `experiment/circular-v2-solver`；代码 `experiments/circular_v2/r24/`；结果 `experiments/circular_v2/r24_results/`；
完整流水线 `python -m experiments.circular_v2.r24.run_r24`（11 步全部通过，40.7s）；测试 `pytest experiments/circular_v2/tests`：322 passed（307 旧 + 15 新，135.7s）。

## 直接回答 27 个问题

1. **五卡起手状态模型是否统一？** 是。`r24/model.py build_state` 统一产出区域多重集（手牌/主怪兽区/额外怪兽区/魔陷区/场地/灵摆区/墓地/除外/卡组/额外卡组），每张实体有唯一 `instance_id`；手牌必须从主卡组多重集扣除，超出则 `ValueError`；`model_checks.conservation` 检查卡数守恒、区域容量、uid 不重复；每次区域变化由 `transition.diff` 输出逐区域变化。虚拟 23 情景 + 真实手牌全程 0 守恒违规（测试 `test_state_model_conservation_and_hand_validation`）。
2. **资源表示是否按动作给出前置/需求/代价/产出/限制/触发/来源/时机？** 是。`r24/action_model.describe(state, act)` 对每个合法动作输出 `preconditions/requirements/costs/production/restrictions/triggers/provenance/timing/random/resource_types`；`r24/resources.py` 定义 8 类资源（可消耗、可复用身份、状态条件、互斥、时机、可转化、潜在、随机），`ledger` 从状态算容量。没有把资源压成单一数值。
3. **五卡联合求解器实现了哪些方法、结果如何？** 实现了「直接枚举」两种：BFS 基线（`Solver.bfs`）与改进 DFS（`Solver.dfs`：动作优先级、陷阱盖放偏序归约 POR、`canon_sig` 转置表、展开缓存）。5 副手牌上 DFS 与 BFS 产出完全相同的状态签名集合（5/5），节点数相同（25.4），耗时 33.0ms vs 32.5ms。「需求-供给候选生成」「分配后定时」「抽象+引擎反例精化」未做成独立求解器：前两项以候选动作枚举 + 引擎回放替代（见第 24 条），后一项只做了单点反例验证（`heavy` 探针）。这是本轮明确的未完成项。
4. **求解器是否硬编码已知路线/是否用验收数据？** 否。求解器只读 `scorer` 之外的 R23/R23.1 语义与 `r24` 虚拟卡注册；冻结输入在 `r24_results/frozen/acceptance_spec.json`，求解器/冲突/反事实模块均不读它，验收断言只在 `virtual_experiments.py` 末端比较。
5. **手牌能力集 R_T(D,H,s) 是否完整？** 是。`capability_set.outcome` 每个结果含剩余手牌（含身份 uid）、已用初始实体、剩余可用手牌、场面、墓地、魔陷区、除外、后续动作、通常召唤名额、消耗的卡组/额外卡组、自锁、待处理触发、干扰、保留手牌干扰数、坟场资源、证据等级（V0）、搜索完整性（complete/depth_exhausted/budget_exhausted）、状态（9 值域）。按 `canon_sig` 去重保留最浅深度。
6. **能力集的偏序与支配剪枝是否有效？是否发现反例？** `dominance.dominates` 对 锁、空场/空墓条件、手牌/场面/墓地超集、卡组/额外消耗不增、干扰数、可用手牌、能力数、通常召唤名额、待处理、魔陷区/除外超集做保护，任一严格占优才剪。`prune_validate.validate` 在 3 个玩具场景（21/5/26 状态）穷举验证：剪掉 10 对支配状态，反例 0；未发现剪枝丢失结果的情况，但不声称全局无损（仅在 3 个穷举场景验证）。
7. **每张初始卡的 15 类用途是否可追踪？** `usage_tags.USE_TAGS` 定义 15 类 + `restricts`；`usage.analyze_usage` 从实现轨迹聚合每实体 `uses/used/used_in_records/budget_limited_unknown`；`provenance.build_graph` 输出每步输入/输出与替代来源。例：zhanji 圆武手牌中 屋敷童/山雀 标为 `blocked_by_conflict`（未使用），圆武 `independent_starter+restricts`，相连相系 `provides_field/search/grave_resource/terminal/followup/restricts`。
8. **32 子集反事实与组合价值是否完成？** 是。`counterfactual.analyze_hand` 对 5 张实体全 32 子集逐个求能力集，输出 `subsets/marginals/interactions/minimal_winning/shapley/card_summary/negative_deltas/all_32_computed`；显式能力谓词 `G_PREDS`（started、field_value、two_same_level、extra_summon_possible、terminal_interaction、normal_slot_and_field、has_usable_hand、retained_interaction_ge2、grind_resource、continues_after_cost）。Shapley 只对这些显式谓词与 `cap_count` 计算。E1 两卡组合的最小成功集为 `[0,1]`，E2 三卡组合为 `[0,1,2]`，B3/B4 为 `[0,1]`，D4 为 `[0]`，D5 为 `[0,1]`；保留了负边际（`negative_deltas` 计数）与非单调。
9. **资源冲突 16 类是否都实现并对齐字段？** 是。`conflicts_base.TYPES` 16 类；每条冲突输出 `entities/actions/contested_resource/avoidable_by_reorder/alternative_action/genuine_incompatibility/budget_limited/evidence`。本轮实际触发过的类型：通召竞争、额外通召竞争、HOPT 冲突、卡组检索目标耗尽、卡组特召目标耗尽、额外卡组自肃冲突、同一卡既代价又保留、发动顺序冲突、空场条件冲突、区域占用。未触发（已实现、本轮卡组/手牌未出现）：墓地目标竞争、额外卡组同名竞争、同一实体重复素材、属性/种族自肃冲突、手牌代价不足、特定身份代价不足。
10. **哪些冲突是真实不兼容、哪些可重排规避？** 例（虚拟）：A1 通召竞争 `genuine_incompatibility=true`（无追加通召）；A2 加了追加通召后两卡都能出（`trace_has` 成立）；F1 空场条件冲突 `reorder=true`；F2 额外自肃 `genuine=true` 但额外召唤仍可达（先出 Link1）。例（真实）：斩机 100 手牌 69% 有至少一类冲突，其中发动顺序冲突 55 次（全部 `reorder=true`）、额外卡组自肃 16 次、通召竞争 20 次（`genuine=true`）、检索目标耗尽 22 次。
11. **虚拟实验 A–H 结果？** 23 个情景（A1–A5、B1–B4、C1、D1–D5、E1–E2、F1–F2、G7、H1–H3），断言 23/23 通过；除 H3（随机抽牌，oracle 标记排除）外 22 个与独立穷举玩具引擎签名集合完全一致（22/22）。
12. **用户构造的 5 类手牌 G_A–G_E 结构指标是什么？** 最大场面/保留手坑/冲突类型：G_A（1 初动+4 手坑）= 场面 1、保留手坑 4、能力数 4；G_B（1+4 补点）= 场面 2、保留手坑 0、无冲突；G_C（5 个不同 1 卡初动）= 场面 4、保留手坑 0、通召竞争+额外通召竞争+空场冲突+顺序冲突；G_D（1+2 补点+2 手坑）= 场面 3、保留手坑 2；G_E（1+2 辅助+2 手坑）= 场面 2、保留手坑 2、通常召唤名额最大 2（追加通召生效）。模型只给出这些结构化维度与冲突，不给综合分，因此不直接输出“A>D=E>B=C”的排序；这些指标可复现该排序的每一条区分依据。
13. **G 变体结果？** G6（A 无对手窗口，手坑不可用）：场面 1、保留手坑 4、无冲突；G7（4 张同效果手坑 + 对手窗口）：保留手坑 4、出现 `hopt_contention`（共享 HOPT 容量 1）与顺序冲突；G8（1 初动+4 终端补点）：场面 2、反事实最小终端集为任意 2 张补点（`minimal_winning` 多项）；G9（2 种初动+3 手坑）：保留 3 手坑、通召竞争、额外通召竞争、顺序冲突；G10（1 初动+2 保护辅助+2 手坑）：保留 2 手坑、场面 1、顺序冲突（保护辅助需先于初动）。
14. **随机资源实验与概率验证？** `probability_base.verify_small` 在 N=8 卡组上穷举：56 个实体组合、16 个多重集，权重和 56、概率和 1.0，通过。随机抽牌 H3：玩具引擎产生 18 个不同结果（`toy_distinct_outcomes=18`），抽象求解器只记录 `drawn+=1` 不识别抽到的卡（4 个签名），这是已记录限制，H3 的 oracle 比较标记为排除。随机堆墓（`RAND_MILL`，supply `random=true`）在求解器中被标为 `path_stochastic` 且不计入“确定性可执行”证据。
15. **真实卡组 5 卡实验完成情况？** 9 套：斩机 100 随机手牌（可执行率 1.00，CI 0.963–1.0；干扰 0.99；冲突 0.69；平均能力数 5.86）、耀圣 100（0.99，0.9455–0.9982；干扰 1.0；冲突 0.7；8.05）、英雄 20（0.90；0.95；0.55；2.6）、冰结界 20（0.95；0.55；0.0；2.05）、刻魔 20（0.95；0.95；0.95；6.45）、白银城 20（1.0；0.9；0.9；4.3）、随风旅鸟 20（0.95；1.0；0.85；1.55）、教导 20（1.0；1.0；0.75；2.6）、对击斗魂 20（1.0；0.8；0.85；6.5）。自然样本与指定手牌分开存放（`real_hands_r24.json` 的 `natural` / `specified`）。
16. **指定起手类别是否覆盖？** 斩机、耀圣各构建 7 类：确定性初动、多初动、重复初动、多通常召唤初动、伪一卡不同代价、卡组目标在手、多手坑（见 `real_hands_r24.json specified`）。**`no_starter_but_combo` 两套卡组均未找到**（`_find_combo` 排除初动/通召初动/手坑候选后，两卡组合都不产生可执行结果），报告为负面结果，未伪造该类别。
17. **概率 P(H) 方法、精确计数与抽样一致吗？** P(H)=∏C(n_i,h_i)/C(N,5)，用多重集压缩枚举：9 套卡组精确枚举（合计约 9s），每套 `sum=1`，小卡组与暴力实体枚举逐一核对（56 组合=16 多重集权重和）。抽样校验 n=400、seed=7：9/9 卡组的“任一初动”精确下界落在 Wilson 95% CI 内；手坑概率抽样与精确值最大差约 0.033（冰结界 0.100 vs 0.125）。`alpha/beta` 用超几何最佳拟合仅为说明用户示例可被数量化：alpha 15 初动/0 补点/12 手坑 → 0.919/0.631/1.5；beta 12/7/20 → 0.851/0.742/2.5（与用户给的 0.95/0.60/1.5、0.85/0.75/2.5 接近）。这些都不是胜率。
18. **未来干扰接口是否实现、测试卡是否硬编码进通用分析器？** 通用场景：`negate_first_activation`、`negate_first_monster_effect`、`banish_grave_card`、`nibiru_tribute_field`、`negate_second_action`，全部在动作/资源状态层实现，不认卡名；测试卡仅在报告阶段映射（灰流丽/无限泡影/效果遮蒙者/D.D.乌鸦/原始生命态 尼比鲁/增殖的G）。虚拟 5 手牌 + 真实 9 手牌（斩机/耀圣/英雄各 3）全部计算成功（修复一处 `emz` 自肃 zone 键缺失 bug 后 0 错误）。例：斩机手牌 0 基础能力数 12，禁首发动后 11，除外墓地卡后 11，尼比鲁后 2 且无法继续；英雄手牌 0 基础 7，禁首发动后 0、无法继续。增殖的G 属资源增加型，单独列出不映射到减法场景。也观察到非单调：斩机手牌 0 禁首怪兽效果后能力数 12→23，这是“从零重新求解另一条最优路线”的产物，不是同一条路线的损失，报告如实注明。
19. **真实引擎 V0–V5 分级结果？** 17 条探针目标全部达成：V5 11 条、V4 6 条；负对照 3/3 通过（无合法检索目标/无炎族目标/镇魂棺在手时均未出现禁止标签）。旧 R23.1 4 条 unverified（篝火 85106525、刻魔镇魂棺 2463794、狂时钟 2511、天底使徒 1984618）查明均为情景搭建问题，修正 setup 后全部达 V5。新增重型电子人 92895501 达 V5（`activate:c92895501`，V4 区域检查 mzone 有 92895501、手牌有返回的 29302858）。
20. **抽象与真实引擎有哪些分歧？** (a) 重型电子人 92895501：抽象语义 e1 把需求解析成手牌中 机械族+setcode 405 的 `have_zone`，而引擎实际以场上非机械族“征服斗魂”怪兽返回手牌为代价；抽象枚举器在该情景对 92895501 给出 0 个动作，引擎 V5 —— 抽象漏枚举。(b) 真实手牌回放 11 手 23 个抽象计划动作：完全按计划执行 7/11 手，动作匹配 18/23，类型不匹配 0，缺 5 个：蕾吉娜第二个触发/朱诺、狄娜、喷气同调士、增量人（原因分别是引擎把同一效果呈现为 `yes:` 确认且被前序链占用、抽象允许的发动在引擎此时序未提供、通用回放策略 24 步内选了别的动作、融合线优先）。回放文件在 `r24_results/replays/`。
21. **路线归因修了什么？** 旧 `hand_api` 直接返回整手 `state_eval.top_trace`：灰流丽（旧 start 角色 [] 却带 3 步天空侠 top_trace），增援（旧 `starter_indirect` + 3 步 top_trace）。新 `routes.analyze_routes` 按实例 uid 绑定：灰流丽 start 0/extension 0；增援 start 1 条（增援→仿生人→仿生人）；天空侠 start 2/ext 2。
22. **验收导出的 semantic_status 空值？** R23.1 user 31/31、heldout_all 102/102 为空；修复后 0/0；user 分布 ok 22、partial 9；heldout ok 77、partial 19、unsupported 6；其余字段原样保留（`acceptance_r231_fixed.json`）。
23. **性能与缓存/确定性/顺序/并发结果？** 单卡求解均值 2.65ms；单副 5 卡（求解+冲突+用途）均值 45.1ms、均值 23 节点、658 节点/秒；32 子集冷算 0.406s（304 节点），同求解器二次 0.266s（缓存命中 288），禁用缓存 0.583s；局部删 1 张反事实均值 15.0ms/次；候选生成 121–167µs/次；单次合法转移 0.04ms；内存峰值 5 卡 0.24MB / 32 子集 1.14MB；10 副不同手牌共享求解器跨手复用 0 命中（初始状态不同，展开缓存无共享）；深度 2/预算 60 vs 深度 3/预算 150：均值 30.6ms/23 节点/能力 6.2 vs 86.7ms/64.6 节点/能力 8.3、10/10 深度耗尽、1 手预算耗尽（预算耗尽不等于无解）；DFS 与 BFS 5/5 签名相同（耗时 34.0 vs 33.8ms）；确定性：3 次 `analyze_hand` 哈希相同、2 次求解签名相同；手牌顺序打乱 10 次语义特征 10/10 相同但签名串仅 2/10 相同（`canon_sig` 在 pending 里含 uid），主卡组/额外卡组逆序结果相同；2 进程与串行结果相同。
24. **40 张卡组全 5 卡起手成本估计？** 实体手牌 658,008 种 × 45.1ms ≈ 29,676s（约 8.2h）；多重集压缩后 75,830 种 × 45.1ms ≈ 3,420s（约 57min）；若每种都做 32 子集反事实（冷算 0.406s）≈ 30,787s（约 8.6h）。结论：全 40 张枚举单线程不可交互，需多重集压缩 + 采样或 8 核以上并行；未做全量枚举。
25. **交互工具是否可用、是否做了真实浏览器测试？** 是。`python -m experiments.circular_v2.r24.visual_r24` 启动本地 `127.0.0.1:8766`；支持 22 套内置 YDK/粘贴 YDK 载入、主/额外列表、随机抽 5（可设 seed）、手动点选、替换一张、禁用某效果 eid 对比、冲突/用途/步骤/引擎证据/未知项、中文结论（`explain_zh` 由结构化结果生成，无 LLM/网络）。真实无头 Edge（CDP）逐步点击测试：载入→随机 5→分析→选中→替换→禁用，6 步全过、0 控制台错误、截图 `visual_r24_screenshot.png`、结果 `visual_browser_test.json`。
26. **冻结与保留？** R23/R23.1 结果未改，`frozen_r231_manifest.json` 记录 61 个历史文件 sha256；R24 冻结 `frozen/acceptance_spec.json`（23 情景、10 用户手牌、17 探针、seed、范围、已知合法线）+ `frozen/manifest.json`（spec 与 20 个源文件、8 个结果文件 sha256）。冻结 spec 在最终流水线最后一步生成，冻结后重新跑完整流水线结果一致（除耗时字段）。
27. **测试与未解决问题？** 新增 `tests/test_r24_core.py`（12 项）+ `test_r24_engine.py`（5 项）在 1–2s 内通过；全套回归 322 passed（307 旧 + 15 新，135.7s）。未解决/限制：随机抽牌不识别抽到的卡；H3 oracle 未对齐；需求-供给候选生成/分配后定时两种求解方法未实现；冲突 6 类未在本轮数据触发；手牌顺序影响 `canon_sig` 字符串（不影响语义特征）；回放 5 个缺失动作原因已列；抽象/引擎 `emz` 自肃 zone bug 已修但可能还有其它 zone 键；干扰分析是“重新求解”不是“同线条件化”。

## 交付物索引

| 文件 | 内容 |
| --- | --- |
| `HAND_STATE_MODEL.md` | 状态模型、资源表示、能力集、偏序、用途标签、来源图 |
| `RESOURCE_ALLOCATION_REPORT.md` | 求解器、方法对比、用户手牌、未来干扰接口 |
| `HAND_COUNTERFACTUAL_REPORT.md` | 32 子集反事实、组合价值、Shapley、最小成功集 |
| `RESOURCE_CONFLICT_REPORT.md` | 16 类冲突定义与实验证据 |
| `HAND_PROBABILITY_REPORT.md` | P(H) 精确枚举、抽样校验、alpha/beta 示例 |
| `HAND_ENGINE_VALIDATION.md` | V0–V5 定义、17 探针、负对照、真实引擎回放 |
| `HAND_PERFORMANCE_REPORT.md` | 计时、内存、缓存、确定性、40 卡成本估计 |
| `R231_CORRECTIONS.md` | semantic_status、路线归因、旧探针复核 |
| `R24_MANUAL_ZH.md` | 运行方式、代表手牌逐步中文分析、未解决问题、下一步建议 |
| `r24_summary.json` | 全流水线各步状态与耗时 |
| `frozen/acceptance_spec.json`、`frozen/manifest.json` | 冻结输入/期望与 sha256 |
| `engine_validation_r24.json`、`engine_replay_r24.json`、`replays/` | 引擎验证与回放 |
| `virtual_experiments_r24.json`、`user_hands_r24.json` | 虚拟实验 |
| `real_hands_r24.json`、`hand_probability_r24.json` | 真实卡组与概率 |
| `interference_r24.json` | 未来干扰接口 |
| `hand_performance_r24.json` | 性能数据 |
| `visual_browser_test.json`、`visual_r24_screenshot.png` | 真实浏览器测试 |

## 建议的下一步实验

1. 把 `heavy` 类需求解析分歧做成系统审计：对全部探针/回放中抽象未枚举而引擎接受的卡片，统计抽象漏枚举率。
2. 实现“分配后定时”和“需求-供给候选生成”求解器并与 DFS 对比，尤其在 40 卡组预算下。
3. 给 `canon_sig` 的 pending/uid 规范化，使手牌顺序完全不影响签名集合。
4. 对 H3 的随机抽牌做带身份的随机结果建模（抽到卡的分布），再与玩具 oracle 对齐。
5. 真实卡组扩展到 40 卡全多重集采样（约 55min 单线程，可并行）做自然手牌分布而不是 100 样本。
6. 干扰接口从“重新求解”升级为“固定线路条件化”的同线伤害计算，消除 12→23 这类非单调产物。
