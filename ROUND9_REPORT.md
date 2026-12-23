# ROUND9 报告：战术依赖、开手概率与自动副本数优化

分支：`experiment/circular-v2-solver`，基线提交：`7984258`。未合并 `master`，未修改原游戏安装与原卡组。
R8 冻结源文件与 manifest 未改动；R8 修正验收见 `ROUND8_ACCEPTANCE_CORRECTED.md` 与
`experiments/circular_v2/r9_results/r8_acceptance_corrected/targeted.json`。

## 一、开头先回答 11 个问题

1. **R8 固定小红 starter bug 是否存在，修正验收结果？**
   **存在。** `r8/acceptance_runner.py:114` 对所有 elf 目标复用
   `elf_spec = core.starter_spec(core.ELF_CAND, 13597785)`，导致 9 个声明其他 starter 的验收项实际跑的是 13597785。
   修正后（每目标独立 strict spec，declared/actual/engine hand 三重校验，`grave_contains` 补检查）26 项状态为：
   `engine_verified=14, budget_exhausted=5, abstract_model_not_found=6, partial_condition=1`。
   旧 20 full / 6 budget 结果中 **15 项保留，11 项撤回**：9 项 wrong starter，
   1 项 `math_optional_0_link` 旧条件漏 `grave_contains=74652966`（新 partial_condition），
   1 项 `math_optional_1_field` 重跑为 budget_exhausted（提高预算到 5000 exp / 30s 可找到 9 步真实引擎路线）。
   逐项见 `ROUND8_ACCEPTANCE_CORRECTED.md` 与 `r9_results/r8_acceptance_corrected/experiment_audit.json`。

2. **7 张耀圣 starter 各自能独立到达哪些终场，额外组件需求？**
   真实引擎结果在 `r9_results/r9_starters/matrix.json`（833 条矩阵行 + 160 条自然起手行，共 993 行，325 条 engine_verified；自然行因候选/原始两配置同主卡各记一遍）。
   - **13597785 花诗（小红）**：strict 单卡 9 个目标通过，含 `pair`（鲜花+水晶翼，13 步）和
     `full`（鲜花+水晶翼+红阵+绿阵+手牌 56651978，16 步）；加任意 cost / 本家组件后分别 11 / 8 个目标。
     与 25661743、64491754、70488851 的双卡起手也能 `full`。
   - **59581480 波诗（小蓝）**：strict 单卡 9 个目标通过（不含 `pair`/`full`）；
     加 12375297 后 9 个目标含 `pair`（12 步）与 `full`（17 步）；与 12375297、70488851 等双卡起手可 `full`。
   - **56651978 风诗（小绿）**：**不能算 strict 单卡**；真实引擎 strict 单卡 0 个目标通过（初始只有 `to_ep`），
     它需要另一张耀圣卡作为手牌/场上 cost。加 12375297 后 7 个目标通过（含 50954680，5 步）。
     自然 5 张起手 seed 1001（手牌含 56651978 与 12375297）`full` 通过（13 步）。
   - **64491754 绿阵**：strict 单卡 0 个目标通过；加任意 cost 后 9 个目标、加 12375297 后 8 个目标含 `full`（15 步）。
     与 12375297、70488851 等双卡可 `full`。
   - **97556336 无垢者**：strict、任意 cost、本家组件三种起手均 0 个 engine_verified（strict 有 2 条 abstract_only）。
   - **70488851 混绝狱神**：三种起手均 0 个 engine_verified；与 13597785、59581480 组双卡可 `full`。
   - **25661743 绝解狱神门**：三种起手均 0 个 engine_verified；与 13597785 组双卡可 `full`。
   详细逐行字段（declared/actual/engine initial hand、remaining deck、extra、deck_hash、config_hash、seed、
   script_source、goal、plan、witness entries/trace、final summary、remaining resources、budget/unresolved）
   均在 `matrix.json` 的 `rows/natural_rows` 中；失败原因明确分为 `budget_exhausted`、`abstract_only`、
   `abstract_model_not_found`，没有把未通过写成成功。

3. **数学约束能否在不再跑引擎的情况下判断开手可行性？**
   **可以判断已验证路线的开手可行性，但存在边界误差。** 路线约束以 `r9/constraints.py` 从已验证 tactic 抽出
   `hand_min / deck_min / extra_min / generic`；`r9/probability.py` 用整数超几何精确计算覆盖。
   32 个自然随机开手样本（seed 2000–2031）中：
   程序卡组 `true_positive=25, unknown_budget=7`，原始卡组 `true_positive=23, unknown_budget=9`；
   没有观察到 math True 却被引擎否定的 false positive；7 个 targeted 样例中 6 个一致，
   1 个 `search_target_exhausted` 出现 false negative（引擎找到了手牌直接使用 12375297 的替代路线），
   已作为新 tactic dependency 抽出并写回 `r9_results/validation/new_dependency.json`；加回后覆盖从 82.342920% 变为 82.344288%。

4. **数学预测与真实引擎误差多少？**
   32 样本的程序卡组数学/引擎 verified 率均为 25/32 = 78.125%（Wilson 95% CI [0.612, 0.890]），
   原始卡组为 23/32 = 71.875%（CI [0.546, 0.844]）；同时精确公式覆盖率分别为 82.342920% 与 56.232447%
   （32 个 seed 的样本率与精确值有抽样波动，100 seed 复查原始卡组约 56%）。
   误差来源主要是未验证/预算耗尽（记为 unknown，不冒充不可达）、抽象规划器过近似、以及个别路线约束缺少
   “手牌直接使用检索目标”的替代路径；未观察到已证伪的固定路线数学 True 而引擎明确不可达的例子。

5. **程序推荐的小红/小蓝/小绿/小黄/小鸡/红阵/绿阵数量与原因？**
   代码映射按卡号：小红 `13597785`、小蓝 `59581480`、小绿 `56651978`、小黄 `85976588`、
   小鸡 `97556336`、红阵 `24092792`、绿阵 `64491754`。程序卡组（40 张主卡）为：
   `13597785×3, 59581480×3, 56651978×3, 85976588×3, 97556336×2, 24092792×3, 64491754×3`，
   另 `12375297×3`，`10266279/25661743/70488851×0`，固定 17 张（8 种手坑/泛用）不变。
   原因（精确边际与路线参与见 `r9_results/counterfactual/counterfactual.json`）：
   - 135：7 条 hand routes，`0->1` 边际 +28.39%，是主要 starter/supplement。
   - 595：6 条 hand routes，边际 +5.40%，主要作为副 starter 与 generic cost。
   - 566：2 条 hand routes + 10 条 deck routes，`0->1` +26.92%，需要组件时也能补路线。
   - 859：0 条 hand routes、15 条 deck routes、12 条 generic routes，`0->1` +71.04%，几乎所有路线要求卡组检索/放置。
   - 975：0 条 hand/deck routes，12 条 generic routes，边际仅 `0->1 +0.36%, 1->2 +0.23%`，所以保留 2 张而不追 3。
   - 240：15 条 deck routes，`0->1` +71.50%，是终场核心，取 3。
   - 644：3 条 hand routes + 12 条 deck routes，`0->1` +74.11%，取 3。
   - 123：15 条 deck routes，`0->1` +71.04%，取 3；10266279/25661743/70488851 在路线中没有直接需求且优化后覆盖率不增，取 0。

6. **每张卡 +1/-1 的覆盖影响？**
   完整逐卡表在 `r9_results/comparison/per_card.csv` 和 `comparison.json`。
   `-1` 用 40 张内替换成惰性占位卡保持牌组大小；`+1` 是额外增加一张的 41 张牌组边际（标 `*` 的表示超过假设的最多 3 张限制）。
   关键值（program 覆盖 82.342920%）：
   - 135 `-1` 78.487%，`+1` 84.481%；595 `-1` 78.497%，`+1` 84.477%；
   - 566 `-1` 79.746%，`+1` 83.428%；644 `-1` 78.579%，`+1` 84.395%；
   - 123 `-1` 80.824%，`+1` 81.756%*；240 `-1` 81.015%，`+1` 81.599%*；
   - 859 `-1` 80.824%，`+1` 81.756%*；975 `-1` 82.111%，`+1` 81.300%；
   - 10266279/25661743/70488851 在 program 为 0，`-1` 不适用，`+1` 分别 81.300% / 81.096% / 81.300%（均为 41 张稀释，未超过现覆盖）。
   固定手坑/泛用（9742784、14558127、23434538、42141493、59438930、70088809、94145021、97268402）
   主要作为 generic cost 替代品出现（9742784、97268402 还各出现在 1 条已验证 full 路线的 hand_min 中，
   是具体示例里的通召/组件用法），单张 `-1/+1` 影响较小（约 82% 上下）。

7. **哪些卡是 combo 组件、替代 starter、当前条件下近似 dead？**
   - combo 组件（在路线中直接使用）：13597785、59581480、56651978、12375297、24092792、64491754、85976588；
     其中 240/644/859/123 主要是 deck 需求，135/595/566 可 hand 起手或作 cost。
   - 替代 starter / 补充：135 与 595 可 strict 单卡；566 需要另一张耀圣（如 12375297）作 cost 才能启动；
     644 需要另一张牌作 cost/配合；双卡路线还有 566+123、644+123、595+123、566+644 等。
   - 当前条件下接近 dead / 仅泛用 cost：97556336（无 hand/deck 路线，只有 12 条 generic routes，死手概率 5.77%，
     但替代恢复概率 17.95%，不能简单当“死卡”扣分）；10266279/25661743/70488851 在优化卡组中为 0；
     固定手坑/泛用中 6 种只在 generic cost 资格集中，9742784/97268402 各有一条 full 路线的 hand_min 用法。
     这里只按当前 tactic DB 与路线约束分类，不把搜索未发现当作绝对不可用。

8. **程序能否生成真正可执行的 40 张耀圣卡组？**
   **能生成第一版。** `experiments/circular_v2/r9_results/deck_optimization/program_deck.ydk`（40 主卡，17 固定 +
   23 可变；15 额外沿用 `耀圣_candidate.ydk` 的固定额外，未做额外卡组优化）。合法性由 `r9/deck_config.py`
   校验：`x_i∈{0,1,2,3}`，`sum(main)=40`；实验假设同名最多 3 张。16 seed 真实引擎样本 12/16 verified（75%，
   Wilson CI [0.505, 0.898]），32 seed 样本 25/32 verified（78.125%）；数学覆盖 82.342920%。
   限制：额外卡组固定、固定 17 张不变、语义模型仍有未覆盖分支；见问题 11。

9. **推荐卡组与原始卡组在独立测试下如何比较？**
   程序预测先写入 `r9_results/comparison/freeze_program.json`，再计算原始与对照组，避免用原始牌表反推。
   相同公式与 16 seed（2000–2015）真实引擎样本对照：

   | 卡组 | 主卡 | full 数学覆盖 | engine_verified | 说明 |
   |---|---:|---:|---:|---|
   | program | 40 | 82.343% | 12/16 | 自动优化结果 |
   | original (`耀圣.ydk`) | 40 | 56.232% | 9/16 | 原主卡相同，额外 14 张 |
   | yaosheng_45 | 45 | 53.214% | 7 TP + 2 FN（另有 7 unknown） | 额外 5 张稀释；FN 为手牌/替代路线未建模 |
   | duplicated_components | 40 | 82.343% | 13/16 | 把核心组件堆到 3 的对照，接近 program |
   | reduced_starters | 40 | 54.949% | 8/16 | 135/595/566 各 1，补组件 |
   | random_legal_median | 40 | 0.0% | 0/16 | 20 个合法随机组均值 18.683%，最大 68.348% |

   程序覆盖提升来自把 123/240/644/859 等 deck 需求组件从 1–2 张堆到 3 张，并把低边际的 10266279/25661743/70488851
   降到 0；但它不是对所有目标都更高（`hana` 32.905% vs 32.629%、`crystal` 20.878% vs 19.250% 接近，
   `pair` 71.733% vs 65.659%），且 16 样本 CI 有重叠，不能只凭覆盖率宣称综合竞技强度更强。

10. **每题/每副优化要多久，卡池能否扩大？**
    - 单路线全 11 变量穷举 100,298 副：约 5.17s（缓存命中 92,106 / miss 8,192）。
    - 8 变量子集 + 全部 15 条路线穷举 2,472 副：约 109.24s（约 44ms/副）。
    - 11 变量 hill climb：261 evals 5.39s、418 evals 7.94s；单路线/整副概率分别约 0.074ms / 44.45ms（15 路线）。
    - 语义抽取约 0.72s（tracemalloc 峰值约 16.6MB）；发现阶段 starter matrix 993 行 195.64s。
    - 卡池可以扩大，但当前全 11 变量多路线穷举约需 100k×44ms 级别；可用缓存（`CoverageCache`）、
      route subset 预筛、branch-and-bound/整数规划、并行 worker 和增量单卡更新扩展；当前已实现缓存与局部搜索。

11. **缺失能力与距离“围绕任意卡自动组卡”的距离？**
    已具备：真实引擎战术发现、结构化 tactic 库、资源流依赖、精确整数开手概率（多路线 OR 不求和）、
    子集穷举 + 局部搜索、引擎重放验证、逐卡反事实与对照表、通用约束/概率在斩机上的迁移。
    仍缺失：更多 Lua 语义模式（动态属性比较、选择目标/回卡组选择、融合程序如 92422871、LP 门槛、部分连锁分支）；
    路线约束尚不能自动处理“同名卡从手牌替代卡组检索目标”、额外卡组依赖在概率中的显式约束、路线约束与真实引擎的
    完全等价；对手/干扰场景目前只做了确定性手牌丢失对照，没有真实对手行为模型；额外卡组未优化；没有把
    每次新发现替代路线自动闭环写回并重跑全流程（R9 做了一轮闭环：validation 抽出新 dependency，
    performance_run 加回并重跑 hill climb，结果见问题 3/§八）。
    因此：在耀圣固定卡池 + 固定 17 张/额外卡组假设下，已经完成“第一版 40 张可执行卡组”；
    对任意新卡/任意卡池的全自动组卡还需要补语义覆盖、路线约束精化、优化器剪枝和完整反馈循环。

## 二、P0：R8 验收修复与审计

- 修正实现：`experiments/circular_v2/r9/acceptance_corrected.py`、`acceptance_targets.py`、`specs.py`、`solver.py`；
  R8 文件未改（保持 freeze manifest 哈希）。
- 修正点：
  1. 每个目标按声明 starter 建 strict spec，不再复用小红；
  2. filler 从所有 step 角色屏蔽（`forbidden_action_only=False`），任意 discard-cost 必须使用独立 config
     （`config_hash` 区分，测试覆盖）；
  3. 记录 declared hand / actual hand / engine initial hand / remaining main deck / extra deck / deck hash /
     config hash / seed / script_source / goal / 真实结果；declared 与 actual 不一致抛错；
  4. `math_optional_0` 补 `grave_contains=74652966`，旧 full 撤回；
  5. R8 `case_condition_check` 漏 `grave_contains` 的问题在 R9 `check_summary` 修正；
  6. 补 `self_summon` 的 `EVENT_SPSUMMON_SUCCESS` 内存事件与执行器 cost 位置/顺序修正。
- 其他 R8 实验审计结论（详见 audit JSON）：
  `experiment_starters` 逐 starter spec 正确但有 `p0_legal_choices` 使用原始 spec 的小参数不一致；
  `experiment_compare` 独立 source，无跨模式污染；`experiment_routes/extension/extension_pairs/perf` 显式
  starter/deck；`experiment_tactics` 目录映射正确但缓存键 `(r5, extra)` 偏粗；`experiment_migration`
  明确使用 `ELF_ORIG`，但模板复用 47/47 消费仍缺终场 50954680，R9 禁用该模板路径，改用固定路线重放 + 重规划。
- 完整旧结果保留/撤回清单：`ROUND8_ACCEPTANCE_CORRECTED.md` §4 与 `experiment_audit.json`。

## 三、实验矩阵与独立战术数据库

- `r9_results/r9_starters/matrix.json`：7 starter × 单卡/任意 cost/本家组件/18 对双卡 + 自然 5 张开手。
  行分类：`pair_matrix` 156 engine_verified、132 budget_exhausted、39 abstract_only、149 not_found；
  `single_plus_any_cost` 31 verified；`single_plus_archetype` 32 verified；`single_strict` 18 verified；
  自然行 88 verified / 160（两副同主卡配置重复计数，实际 20 seed）。
- `r9_results/tactics/tactic_db.json` + `tactic_db.csv`：从所有 engine_verified 行抽出的结构化 tactic
  记录（192 条、15 个 canonical goal、等价类/替代路线分组，包含 resource_flow_events、具体 hand cost、
  generic hand costs、deck/extra/grave/zone/normal/restriction/count limit、achieved board、available effects、
  verification evidence、trace）；`resource_flow.py` 为每个事件生成 synthetic instance id，区分
  “使用卡/依赖卡/替代品/未验证条件”。本库由 matrix engine_verified 行 + `new_dependency.json`
  抽出（validation 发现的手牌 123 替代检索路线也在其中）。

## 四、反事实与开手概率

- 概率公式在 `r9/probability.py` 与 `r9/probability_union.py`：
  `sum(x_i)=N, sum(h_i)=5, P(H|D)=∏C(x_i,h_i)/C(N,5)`，分母/分子全整数；多路线同目标用 union
  精确枚举，绝不相加；同目标不同路线按等价约束分组，功能不同终场用 `goal_key` 分开。
  已与 brute force 小牌组（252 种手牌）和程序单路线（658,008 手牌）完全一致；支持 40 张与 45 张对照。
- 反事实 `r9_results/counterfactual/counterfactual.json` + `.csv`：对 program 的 8 个可变组件计算自然抽到概率、
  重复抽到概率、hand/deck/generic 路线数、作为 cost 的必要概率、固定路线失败但替代可行的恢复概率、
  随副本 3→2/1/0 的覆盖（惰性占位保持 40 张）、死手概率和边际覆盖；同时保留未证明/预算未知，不把
  死卡简单扣成负分。

## 五、数学-引擎验证与反例

- `r9_results/validation/validation.json` + `validation.csv`：32 seed 程序/原始卡组 + 7 个定向手牌；
  fixed route replay 与 greedy/astar 重规划分开记录；结果包括 confusion/outcome、failure reasons、CI、
  declared/actual hand 校验、每步真实引擎执行证据。
- 关键修正：validation 初期把剩余牌组当完整 40 张导致 false negative，已改为 `hand + remaining` 作为完整牌组；
  之后仅剩 `search_target_exhausted` 这一明确替代路线缺口，已抽出新 dependency；R9 patches 还修正了
  24092792 动态属性差过滤、cost 位置实例选择、未建模 self_summon 选择的保守 fallback。
- 模板复用：R8 迁移路径在 R9 不作为验证方法使用；固定抽象计划重放 + 真实引擎快照检查作为主证据。

## 六、自动副本优化与场景实验

- `r9_results/deck_optimization/optimization.json`：实验 A 单战术全覆盖穷举、实验 B 同目标多路线 union 子集穷举、
  实验 C 局部搜索与 Pareto 前沿（2 个非支配点）；程序卡组由优化产生而非手填，Ydk 见
  `r9_results/deck_optimization/program_deck.ydk`。
- 实验 D `r9_results/scenarios/scenarios.json`：确定性手牌损失场景（无对手概率模型）：
  程序卡组 normal 82.343%、丢 1 张随机 82.343%、丢 2 张 73.793%、指定 starter 掉 1 张后的条件覆盖约 65.6–73.7%；
  原始卡组分别为 56.232%、56.232%、53.891%、约 44.0–53.4%。程序卡组在核心 starter 被移除时仍有更高替代恢复，
  但这不是对手胜率估计。

## 七、斩机通用性

- `r9_results/generality/generality.json`：用同一 `constraints/probability/resource_flow` 抽取 R8 斩机已验证路线
  （14 条路线、13 条额外可用；13203964 需要额外卡组中不存在的 13203964）。圆武=36521307、西格玛=27182739、
  径武=17946349、超阶乘=87804365；在原 40 张 `原神.ydk` 上，直接抽到 3/2/1/0 张概率分别为
  33.755/23.718/12.500/0%，圆武/西格玛/径武/超阶乘均给出同表；圆武 3→2→1→0 的“任一已验证额外目标”覆盖为
  33.755%→23.718%→12.500%→0%；条件在手上时，圆武覆盖 100%，西格玛/径武/超阶乘因路线要求其在卡组而条件覆盖下降，
  说明手牌位置变化对资源约束的影响。超阶乘组合路线（圆武手牌 + 西格玛/超阶乘卡组）覆盖 26.946%；
  另验证了“超阶乘在手上直接盖放”的 1 步真实引擎替代，union 覆盖 39.446%，且手上有超阶乘时条件覆盖 100%。
  额外卡组依赖：30342076/46947713/59859086/85692042 等被多条路线依赖，移除额外卡组对应卡将使相关路线失效。
  缺失语义：92422871 融合程序未支持、16926971 搜索预算不足、4 张缺源卡；没有斩机专用评分或公式。

## 八、性能与复现

- `r9_results/performance/performance.json`：整数概率验证、brute force 交叉检查（synthetic 与 program 单路线均匹配）、
  确定性重复一致、发现/抽取/概率/优化/引擎耗时、cache hit/miss、visited decks、sample seeds 与 Wilson CI。
  当前记录：starter matrix 195.64s、optimization 131.05s、validation 17.11s、comparison 21.20s；
  validation 新 dependency 加回后覆盖 82.342920%→82.344288%，hill climb 32 evals 1.255s，收敛到同一卡组。
- 主要产物：
  - `experiments/circular_v2/r9_results/deck_optimization/program_deck.ydk`、`optimization.json`
  - `r9_results/r9_starters/matrix.json`
  - `r9_results/tactics/tactic_db.json`、`tactic_db.csv`
  - `r9_results/validation/validation.json`、`validation.csv`、`new_dependency.json`
  - `r9_results/counterfactual/counterfactual.json`、`.csv`
  - `r9_results/scenarios/scenarios.json`
  - `r9_results/comparison/comparison.json`、`per_card.csv`、`freeze_program.json`
  - `r9_results/generality/generality.json`
  - `r9_results/performance/performance.json`
  - `r9_results/r8_acceptance_corrected/targeted.json`、`REPORT.md`、`experiment_audit.json`
  - `ROUND8_ACCEPTANCE_CORRECTED.md`
- 复现命令（worktree 根目录执行，MDPro3 只读 `D:/software/MDPro3`）：

```bash
cd D:/others/yuginu/build/circular-v2-solver
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.acceptance_corrected
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.optimization_run
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.tactics_run
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.validation_run
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.counterfactual_run
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.scenarios_run
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.compare_run
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.generality
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r9.performance_run
python -m unittest discover -s experiments/circular_v2/tests -t . -p 'test_*.py'
```

## 九、结论边界

- R9 的成功标准限定为：在固定 17 张泛用/手坑、固定额外卡组、同名最多 3 张的实验假设下，由程序从自动发现的
  真实引擎 tactic 与可解释开手约束中生成并验证一版 40 张耀圣卡组；不是对所有对手、所有起手、所有卡池的
  完整自动构筑，也不是综合竞技强度排名。
- 所有 `engine_verified` 都来自真实 ocgcore 执行和快照检查；`abstract_only`、`budget_exhausted`、
  `abstract_model_not_found`、`unknown_budget` 均单独保留，不混写为通过；未证明的语义和替代条件仍标记为
  runtime/unverified。
