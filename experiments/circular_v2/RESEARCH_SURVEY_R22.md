# R22 方法调研：规划、超图、技能发现与卡牌组合

本文档记录 R22 设计前调研的规划/学习/卡牌组合方法、公开入口 URL、适用边界以及对
本实验代码的实际复用位置。调研不替代实验；未采用的方法明确标注为未采用/未实现。

## 1. 经典规划表示与搜索

| 方法 | 公开入口 | 核心表示/机制 | 局限（对本项目） | R22 复用 |
|---|---|---|---|---|
| STRIPS (Fikes & Nilsson 1971) | https://en.wikipedia.org/wiki/STRIPS , https://doi.org/10.1016/0004-3702(71)90010-5 | 状态=原子集合；动作=前置/添加/删除表 | 离散原子无法表达数量、对象绑定、区域、共享 HOPT/素材身份 | 资源前置/消耗/产出因子的思想落到 `r22/flow_build.py`、`plan_apply.py`；不把对象绑定丢掉 |
| PDDL (McDermott et al. 1998) | https://en.wikipedia.org/wiki/Planning_Domain_Definition_Language , https://www.aaai.org/Papers/AI/1998/AI98-001.pdf | 类型化对象、谓词、参数化动作、条件效果 | 表达完整卡牌规则成本高；引擎是最终事实源，PDDL 抽象易漏触发/提示序 | 参数化动作/对象变量 → `op_model.py` 的 op 角色与 `plan_state.py` 的绑定/要求 |
| POP / 偏序计划 (McAllester & Rosenblitt 1991) | https://en.wikipedia.org/wiki/Partial-order_planning | 只约束因果顺序，避免无关步全序化 | 资源消耗/互斥/条件触发需要额外约束；无引擎验证仍会乐观 | 计划修复与步骤顺序感知（`repair.py` 失败反馈保留步骤，不永久删除战术） |
| HTN (Erol, Hendler & Nau 1994) | https://en.wikipedia.org/wiki/Hierarchical_task_network | 高层任务分解为子任务/方法 | 需要人工任务分解库；卡牌没有给定 HTN 方法库 | 未直接采用；本研究只做底层 action/tactic 组合，避免人工给“强连招”宏 |
| Graphplan (Blum & Furst 1995/1997) | https://en.wikipedia.org/wiki/Graphplan | 分层规划图、互斥关系、回溯提取计划 | 状态/资源爆炸；规则状态空间远超玩具域 | 仅概念参考“资源可用层”；实际用最佳优先资源超图搜索 `planner.py` |
| 删除松弛 / h_FF / h_add (Hoffmann & Nebel; Bonet & Geffner) | https://en.wikipedia.org/wiki/Delete_relaxation , https://en.wikipedia.org/wiki/Heuristic_search | 忽略删除效果做放松启发式 | 忽略消耗会严重高估；卡牌资源不可逆（素材/通召/HOPT） | 不把删除松弛结果当合法性；只在 `planner._progress` 用作排序启发，执行仍由 ocgcore 判定 |
| 新颖度搜索 / Iterative Width (Lipovetzky & Geffner 2012) | https://en.wikipedia.org/wiki/Bounded_cost_search 等搜索条目；检索 "Iterative Width novelty search" | 按状态原子新颖度(1/2-width)控制扩展 | 需要定义原子抽象；对同一可见状态的不同隐藏/提示窗口需特殊处理 | R22 探索 E4/E5 novelty bank (`novelty.py`) 对效果/资源转换抽象；非直接 IW 实现 |
| 因果图 / 因果切片 (Helmert 2004; 程序切片) | https://en.wikipedia.org/wiki/Causal_graph , https://en.wikipedia.org/wiki/Program_slicing | 依赖图/回溯切片保留影响目标的步骤 | 只给相关性不给可执行性；事件顺序≠因果 | `flow_sim.py` 因果边（事件触发/资源消耗/跨步移动）+ `flow_build.py` 资源切片；执行验证在 `executor.py` |
| 资源约束规划/调度 (RCPSP / planning with resources) | https://en.wikipedia.org/wiki/Resource-constrained_project_scheduling | 资源容量/消耗/产生、时间与冲突 | 通常不表达对象身份、区域、HOPT、连锁窗口 | `resource`/`generic_card` 计数+区域+身份绑定；`plan_apply.py` 检查 HOPT/自肃/素材约束 |

## 2. 超图、Petri 网、与图式规划

| 方法 | 公开入口 | 机制 | 局限 | R22 复用 |
|---|---|---|---|---|
| 有向超图 | https://en.wikipedia.org/wiki/Hypergraph | 超边连接多重输入/输出节点 | 静态可达≠真实规则合法；需引擎反例 | `graph.py`：节点=区域/资源/约束；边=局部战术，含 P/C/O/R/B 明细；`planner.py` 在超边上做资源守恒/绑定更新 |
| AND/OR 图搜索 | https://en.wikipedia.org/wiki/And%E2%80%93or_graph , https://en.wikipedia.org/wiki/AND-OR_tree | 或节点选择、与节点需全部满足 | 无资源消耗/对象同一性/引擎反馈 | 概念上用于把“多前置资源同时满足”视作 AND；实现为 planner 超边应用 |
| Petri 网 / 有色 Petri 网 | https://en.wikipedia.org/wiki/Petri_net | 库所 token、变迁消耗/产生、并发 | 计数 token 不自动表达“同名卡对象/素材/连锁时点”；复杂状态需扩展网 | 只借用 token 消耗/产生守恒思想；`flow_sim.py`/`graph.conservation` 做卡差与消耗检查，不声称完整 Petri 语义 |
| 宏算子 / 选项 / 技能发现 (Korf 1985; Sutton, Precup & Barto 1999) | https://en.wikipedia.org/wiki/Macro_operator , https://people.cs.umass.edu/~barto/courses/cs687/Sutton-Precup-Barto-1999.pdf | 从轨迹抽取可复用动作片段；option/skill 带前置/策略 | 片段可能过拟合轨迹、带未建模前置；组合爆炸 | `extract.py`/`extract_ops.py` 从任意轨迹（含失败）抽稳定窗口局部战术；去重合并签名；`discover.py` |
| 目标回归 (Waldinger 1977; regression planning) | https://en.wikipedia.org/wiki/Goal_regression 检索 | 从目标反向需前置 | 反向需逆动作语义；卡牌影响双向/可选/随机 | 规划目标是前向资源超图；目标谓词 `plan_state.goal_met`（lethal/资源/召唤等）；不用手工逆规则 |
| 规划图/松弛组合与 CEGAR | https://en.wikipedia.org/wiki/Counterexample-guided_abstraction_refinement | 抽象搜索→真实反例→细化抽象 | 每步真实引擎代价高；抽象语言需能表达失败原因 | `repair.py` 用真实执行失败（`op_not_available`/`prompt_mismatch`/`goal_not_met`）标记 suspect 并重规划（不永久删除战术），记录 trust |
| 程序合成 / 语法归纳 | https://en.wikipedia.org/wiki/Program_synthesis , https://en.wikipedia.org/wiki/Inductive_programming | 从输入输出例合成程序/规则 | 卡牌规则不可从少量轨迹可靠归纳完整语义；需搜索空间/DSL | 未采用完整程序合成；R22 只从引擎轨迹抽取操作序列+资源因子，不伪造规则 DSL |

## 3. 数据挖掘与卡牌/构筑相关

| 方法 | 公开入口/检索 | 机制 | 局限 | R22 复用 |
|---|---|---|---|---|
| 频繁子图挖掘 gSpan (Yan & Han 2002) | https://doi.org/10.1109/ICDM.2002.1183905 | 频繁连通子图模式 | 仅频率≠战术价值；忽略规则条件/时序 | 不直接用 gSpan；`extract.merge_into` 按签名做局部战术频繁计数与 support 去重 |
| 技能/选项发现与组合迁移 | https://en.wikipedia.org/wiki/Hierarchical_control , 检索 "option discovery skill composition" | 复用低层技能组合新任务 | 迁移需验证前置/资源/身份；不能把历史答案当技能 | R22 冷启动从当前 deck 生成轨迹抽技能，超图融合后规划；`repair.py` + `executor.py` 验证 |
| 卡牌游戏 AI / 自动构筑 | https://github.com/edo9300/ocgcore (YGOPro/ocgcore 规则引擎) , https://en.wikipedia.org/wiki/Magic:_The_Gathering , https://en.wikipedia.org/wiki/Hearthstone | 规则引擎模拟、启发式/RL 决策、卡组搜索 | 多数工作依赖人工卡池/评分或深度 RL 算力；规则/隐藏信息公平难保证 | 只把 ocgcore 当规则 oracle（`r17` arena/`r16` duel），不读历史路线；战术/资源发现完全从当前 deck 模拟+引擎产生 |
| 深度 RL / AlphaZero 风格搜索 (Silver et al. 2017) | https://www.nature.com/articles/nature24270 | 价值/策略网络引导 MCTS | 巨大训练量、可复现/公平性/冷启动审计困难；本项目不训练外部策略 | 未采用；R22 保持确定性、可审计的符号/资源规划；在线策略对照复用 R21 公开策略基线 |

## 4. 采用决定与剩余缺口

- 采用：轨迹抽取局部战术（宏算子/技能思想）+ 资源约束超图 + 前向最佳优先搜索 +
  真实引擎执行反例反馈（CEGAR/信任修复）+ 严格冷启动 guard。
- 暂不采用：PDDL 全规则翻译、完整 Petri 网、RL 训练、程序合成；原因是规则语义以
  ocgcore 为准、全量规则翻译/学习成本高且难以保证信息公平。
- 已知局限：触发条件/素材限制文本解析仍不完整（`unmodeled` 要求被 planner 拒绝而非
  假装满足）；卡牌隐藏信息/随机牌序只在模拟状态中抽象，最终必须由真实引擎验证；
  hypergraph 路径只是候选，不是合法性证明。
