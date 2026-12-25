# 反向资源推导与初始资源最小集（P0-VII/VIII + 数学正确性 XVII）

## 1. 求解器与独立 oracle

- 受测算法：`r251/hypergraph.py` + `r251/hypergraph_sets.py`（AND-OR 超图反向推导，Derivation 携带 `init/consumed/groups/targets/forbids/first/sources`；`joint()` 做多目标合取、共享/消耗/次数组/否定约束检查、antichain 最小集）。
- 独立 ground truth：`r251/oracle.py` + `r251/scenarios.py`（独立前向状态穷举：枚举初始资源子多重集 → 逐动作 BFS 到组合目标态 → 最小集），不共享受测算法的判定代码。
- 覆盖 A–Z 共 27 个场景（A 分无初始资源/有一个初始资源两例）：A 无初始资源循环、B 一卡满足两条件、C 一实体不能支付两次、D 可重复属性条件、E 通召权竞争、F 共享使用次数、G 检索目标全在手牌、H 先特召后自锁顺序、I 先开锁再用资源、J 素材合法/非法、K Link 值 vs 素材数冲突、L 同调等级动态变化、M Xyz 素材赋予效果、N 三候选阻抗共享两资源、O 联合目标省初始资源、P 各自可行联合不可行、Q 少起始卡多卡组目标、R 随机访问不能保证、S 可选触发、T 跨回合陷阱、U 一效果多分支互斥、V 资源循环+次数重置、W 同卡同效果联合贡献、X 非标准胜利、Y 对手资源条件矛盾、Z 0 候选无法满足 6 目标。

结果（`math_oracle.json`）：**27/27 匹配**。其中反例场景确认了朴素的“独立边打平”会出错的位置：C（需 X:2 而非 X:1）、F/U（共享次数组 limit 1 导致联合不可达）、P（各自可行、联合不可达）、Y（`needs_no` 与另一分支初始冲突）、O/W（去重同一动作派生避免重复计数）、Q（存在 `{S}` + 2 个卡组目标 与 `{A,B}` + 0 个目标 两个不可比方案）。

## 2. 真实卡组的反向/提供者推导现状

- 提供者/需求字段已经由 `action_compile` 统一产出（R/C/E/L/T），`actions.providers(cids, cap_spec)` / `resource_providers(cids, subtype)` 可按能力/资源在卡组池内查提供者（斩机 40 张 64 actions 中 43 个带 cap）。
- **未完成**：真实卡上的多层反向展开（卡组检索 → 场 → 额外 → 初始手牌）尚未做成通用求解器；`hypergraph.solve` 目前面向抽象资源场景，真实卡场景仅做到：① 通过正向搜索找到合法多步路线并真实引擎验证（拉普拉斯）；② 通过 Z1 对账核对能力/需求字段。这一缺口在 `ROUND251_REPORT.md` 问题 29/30 中标记为未解决。
- 初始条件区分字段（命名卡/泛用 cost/属性身份/数量）已在 R/C 与 `probability.named_groups_probability` 中体现；Zhanji 五卡路线的手牌概率示例见 `probability_check.json`：P(≥1 圆武)=0.33755（222,111/658,008），P(圆武 + 另一只 Lv4 斩机怪兽)=0.09798，P(圆武 + 超阶乘)=0.03548；小样本 `{A×2,B×3,filler×5}` 手 3 的 DP 与穷举一致（39/120=0.325）。
- 共享资源观察量 `S(G1,G2)=K(G1)+K(G2)-K(G1 AND G2)` 的抽象语义由 O/Y 场景验证；真实卡上的 K(G) 数值未计算（依赖上一项缺口）。
- 概率标签严格分离在 `probability.LABELS`：`abstract_coverage_probability / proven_sufficient_lower_bound / real_engine_sampled_rate / solver_found_rate / undecided_rate`，当前只有抽象覆盖概率有数值，其余为 None，不把抽象覆盖当成真实可用率。
