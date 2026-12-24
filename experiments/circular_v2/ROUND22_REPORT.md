# R22 报告：无历史战术依赖的局部展开自动发现、资源约束超图、战术组合与跨卡组泛化

分支：`experiment/circular-v2-solver`。所有冷启动发现均在 `sys.addaudithook` 读取守卫下运行；没有读取 R7–R21 历史路线/手册/答案库，冻结的 R21/R20 产物未被修改。

## 开头的 20 个问题与直接回答

1. **R21 配对统计是否正确？** 错误。旧代码把 `(a_only+b_only)` 当作第二个非一致对数；正确是 `binom_p_two_sided(a_only,b_only)`。168 acceptance + 318 revaluation 全部复现旧 p。耀圣 P5 102 vs 88 净 +14 的正确精确双侧 McNemar 为 `p=0.2391`（非一致 54/68），不是 `<0.00001`；修正表见 `ROUND21_STATISTICS_CORRECTED.md`。
2. **攻击限制处理是否正确？** 已修。原 `r18/goals.py` 把攻击力总和直接当伤害，忽略 `attack_restrict`；现统一经 `attack_rules.attack_summary` 计算 cap/safe，`goals.py`、`v2_features.py`、`ordering_idle.py`、`lethal_order.py` 共用。真实引擎反例：圆武+减武在场、对手 LP1200 时旧攻击和 1500 被判可杀，新上限 500、safe 0、verified=false（`attack_restriction_counterexample.json`）；无任何卡号特判。
3. **局部战术是什么？** 从任意轨迹稳定边界抽出的 `t=(P,C,O,R,B,A)`：通用资源前置/消耗/产出、限制、对象绑定、原样引擎操作窗口；带来源种子与支持计数，不是卡名连招表。详见 `LOCAL_TACTIC_MODEL.md`。
4. **失败/非获胜轨迹能否复用？** 能，在开发种子 14003 上证实：仅胜轨迹/仅败轨迹 DB 都不能赢，并集 DB 12 次修复后原引擎 verified 获胜，且用到仅在失败轨迹出现的 2 条战术；但正式 100 种子拒绝集全部为 0 胜，见 Q15/Q17。
5. **能否从 Lua V2/事件/响应恢复因果资源依赖？** 能恢复部分可验证依赖：`flow_sim.py` 按消耗匹配、跨步移动、对象绑定和 pending 引用追踪 event→resource 因果；事件顺序本身不作为因果。`flow_build.py` 做因果切片，生成 P/C/O/R/B。未建模素材限制标 `unmodeled`，规划拒绝而非猜测。
6. **资源约束有向超图是否等于合法性证明？** 不等于。`graph.py` 超边含输入/非消耗前置/消耗/产出/绑定/限制/区域/计数/守恒；静态路径只给候选，`executor.py` 在原 ocgcore 上逐操作执行，失败进入反例修复。守恒检查见 `RESOURCE_GRAPH_REPORT.md`。
7. **功能等价类？** 基于本卡组已观测通用素材要求向量聚类：斩机 8 类/33 卡、耀圣 9 类/30 卡、英雄 9 类/35 卡；另给单向替代、仅素材、条件/额外效果、不可替代列表。规划器反事实替换测试 9/9、6/6、8/8 通过；原引擎组胜样例包含实际素材替换回放。详见 `LOCAL_TACTIC_MODEL.md`。
8. **E0–E7 同预算探索孰优？** 见 `COLD_START_EVALUATION.md`。10 种子/每种子 100 节点/1.2s 下：E2 在耀圣 1 胜，E7 1 胜，其余 0；E0 随机仅 34–73 条战术明显更少；E3 状态新颖度未提高战术数；E4/E5 新颖度银行产生 17–32 effects / 45–75 transitions；E6 target 银行实际为空（未接入目标），退化为 E5 变体。
9. **单卡/两卡起手？** 结构枚举（非人工强连招定义）：斩机单卡 13/两卡 245/链式 10；耀圣 13/161/26；英雄 12/202/22；结果 `openings_*.json`，候选仍需引擎执行验证。
10. **能否组合从未被联合执行过的局部技能？** 能：种子 14003 的 9 步组合，各步支持种子交集为空（支持并集 14002–14005），包含仅失败轨迹战术，原引擎 54/54 ops、137 步路线、终局 `[0,8000]`、`verified=true`。证据 `zhanji_composed_win.json`、`replay_seed14003_machine.json`。
11. **不完整知识规划与修复？** `repair.py` 对真实执行失败分类、标 suspect、不永久删除战术、重规划；seed14003 从 11 次失败修复到第 12 次获胜。正式 100 种子中修复未能把规划失败转为胜利（0/100）。
12. **冷启动隔离是否严格？** `coldstart.py` 用审计钩子阻止历史目录与 `r22_results` 读取，记录所有 root reads/引擎允许读取；三卡组发现和评估 isolation violations 均为 0；manifest 记录 deck/data/module hashes。静态 `code_audit.py`：32 条命中全部为允许上下文，0 违规，attack_rules 0 命中。
13. **第三卡组泛化？** 英雄（公开 Hero.ydk，40 主卡+15 额外，融合/连接/超量）冷启动成功建立 173 条战术/94 节点/173 超边，0 隔离违规；但正式 100 种子所有 R22 方法 0 胜，英雄 H1 也 0 胜；能发现局部战术但不能证明可获胜泛化，首失败以规划耗尽/时间上限与执行 prompt 不匹配为主。详见 `CROSS_DECK_GENERALIZATION.md`。
14. **对照/公平性/预算？** 100 种子 14201–14300，同种子配对；G0 H1(R18)、G1 R21 冻结 P2/P5、G2 独立同预算探索、G3–G6 用冻结局部 DB 的 empty/win_only/failure_only/balanced/cross/hyper/repair；精确双侧 McNemar + Wilson CI；R21 冻结基线零额外计算；所有方法同规则/同 YDK/同对手/同起点。
15. **失败轨迹独立 A/B/C/D 实验？** 冻结 5 种子 144 战术 DB：A 空(exhausted)，B 仅胜 78 战术(time_limit，4 次尝试，4384 规划节点)，C 仅败 66 战术(exhausted，1)，D 并集 144 战术第 12 次修复获胜(9453 节点)，使用失败专属战术 2 条、支持交集为空；无节点节省（D 用更多节点），价值在补足缺失能力。`failed_trajectory_abcd.json`。
16. **冻结后与人类已知关系验收？** 冷启动阶段不读人工关系；事后诊断发现：斩机圆武/减武/径武/达朗贝尔、防火龙暗流体 8000 攻（墓地额外种类触发）、通召与电子界自肃、灰流丽/锁鸟等通用件被机械地以资源/限制/素材因子覆盖；也识别到规划器未能稳定复现人类“检索→展开→阻抗/斩杀”完整链。详见 `LOCAL_TACTIC_MODEL.md` 验收节。
17. **真实 40 卡/公开策略验收？** 三副均为合法 40+ 额外（斩机/耀圣 40 主+15 额外，英雄 40+15），后手 LP8000、真实洗牌抽卡、对手放弃可选项、原 ocgcore 回放；模式统计：斩机 H1 19/100、R21 P2 1、P5 6、R22 全 0；耀圣 H1 11、P2 21、P5 22、R22 全 0；英雄 H1 0、R22 全 0；R21 英雄不适用。完整 300 种子主比较未跑完，当前为 100 种子正式规模 + 30 调试种子。
18. **自动构筑数据？** `deck_analysis_{tag}.json` 输出角色计数、独立供给候选、补全对、通召竞争、自肃、共享 effect 组、重叠卡、桥接卡、稀缺节点、结构 must-stay 候选、替代类；明确频率/度数不等于价值，must-stay/稀缺保留 unknown，未做删除后胜率验证。
19. **工程/可复现/可读产物？** CLI `python -m experiments.circular_v2.r22.run_r22 {discover,graph,plan,eval,visualize,openings,analyze}`；静态 HTML `visual_{zhanji,yaosheng,hero}.html`；中文手册 `R22_MANUAL_ZH.md`；玩家路线 `zhanji_route_player_zh.md` 与机器回放 `replay_seed14003_machine.json`；JSON/CSV 结果在 `r22_results/`；新增回归测试见 `experiments/circular_v2/tests/test_r22_*.py`。
20. **负结果与剩余问题？** R22 局部战术/超图/修复在正式 100 种子 0 胜，显著低于 H1（斩机 p=3.8e-6，耀圣 p=9.8e-4）与 R21 P5（斩机 p=0.031，耀圣 p=4.8e-7）；根因是规划状态/素材条件欠建模、搜索分支爆炸、动作到引擎提示的多义性、缺少完整回合/阻抗策略；开发样例成功不等于泛化。详见下文“负结果分析”。

## 关键结果汇总（正式 100 种子，14201–14300）

| 卡组 | H1 胜 | R21 P2 | R21 P5 | R22 最高（所有方法） | 备注 |
|---|---:|---:|---:|---:|---|
| 斩机 | 19 (12.5–27.8%) | 1 | 6 | 0/100 | R22 状态多为 planner_time_limit/exhausted |
| 耀圣 | 11 (6.3–18.6%) | 21 | 22 | 0/100 | R22 多 max_attempts/planner 失败；hyper 47 op_not_available |
| 英雄 | 0 | N/A | N/A | 0/100 | R22 多 exhausted；hyper prompt_mismatch 20 |

配对精确 McNemar（R22 各法与基线）：zhanji H1 vs R22 p=3.8147e-6，R21 P5 vs R22 p=0.03125，R21 P2 vs R22 p=1；yaosheng H1 vs R22 p=0.0009766，R21 P2 vs R22 p=9.54e-7，R21 P5 vs R22 p=4.77e-7；hero 0 vs 0 p=1。完整表 `eval_official_summary.csv` / `eval_official_all.json`。

## 负结果分析

1. **规划分支爆炸**：卡牌级具体需求 + 通用素材使 173–476 条边彼此大量同构，`planner.py` 最佳优先在 0.8s–? 内频繁 `time_limit`/`exhausted`（斩机 repair 89/100 time_limit，英雄 75/100 exhausted）。
2. **执行语义缺口**：抽象状态没有完整覆盖触发条件、素材索敌、提示窗口顺序；hyper 在耀圣 47/100 执行 `op_not_available`，斩机 12/100 `prompt_mismatch`，英雄 20/100 `prompt_mismatch`。这些不是最终伤害问题，而是动作在真实提示中不可用/顺序不一致。
3. **修复反馈作用有限**：每失败一次只把一条战术标 suspect 并重规划；正式评估 5 次尝试内大多未能跳出同类抽象错误，且 `avoid` 后搜索空间仍被同构边淹没。
4. **局部 DB 过拟合开发种子**：500–2500 轨迹窗口只覆盖部分起手/对手互动；失败轨迹提升在 in-sample 14003 成立，但 holdout 中胜利轨迹极少（斩机 4/76、耀圣 1/78、英雄 1/80 源轨迹），DB 中可用胜源边少（169/10/14）。
5. **结论**：局部战术+资源超图方向有可验证的组合能力，但目前未超过完整路线搜索；不能把开发单例成功或 H1 独立胜改名为 R22 组合胜。后续应先补执行提示/条件语义与搜索剪枝（或更大预算的分层规划），再谈泛化。

## 未完成与限制（诚实记录）

- 正式主比较只跑到 100 种子（另 30 调试种子），未完成 300 种子；5/15/30/60 分钟预算曲线在 100 种子处饱和，未做更大规模外推。
- 独立消融目前覆盖 empty/single/win_only/failure_only/balanced/cross/hyper/repair 与 E0–E7 探索、A/B/C/D 失败轨迹；Lua V2 开关、局部抽取组件、替代/守恒/迁移的逐项独立消融未全部单独运行。
- 峰值内存只记录指标进程 RSS（psutil，约 22MB 基线），未对每个 worker/执行峰值做完整采样；CPU 为 20 逻辑核环境。
- 对任意 YDK，库函数可直接调用；`run_r22` CLI 的 `--deck` 仍以三副预置卡组为主，通用评估入口未做完整 CLI 参数化。

## 交付物索引

- `ROUND21_STATISTICS_CORRECTED.md`、`r21_statistics_corrected.json`、`attack_restriction_counterexample.json`
- `LOCAL_TACTIC_MODEL.md`、`RESOURCE_GRAPH_REPORT.md`、`COLD_START_EVALUATION.md`、`CROSS_DECK_GENERALIZATION.md`
- `RESEARCH_SURVEY_R22.md`、`R22_MANUAL_ZH.md`、`zhanji_route_player_zh.md`
- `r22_results/`：DB/graph/equivalence/deck_analysis/openings/eval/failed_trajectory/third_deck_provenance/performance/code_audit/replay/visual HTML
- 代码：`experiments/circular_v2/r22/`，`attack_rules.py`，r18/r16 调用点修复；测试 `experiments/circular_v2/tests/test_r22_*.py`
