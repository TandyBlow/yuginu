# ROUND10 报告：构筑优化数学模型审计、战术数据库偏差研究与反常规构筑验证

分支：`experiment/circular-v2-solver`，基线提交：`005095c`。未合并 `master`，未修改原始卡组或 MDPro3 安装。
R8/R9 源码、R9 结构化结果和历史 107 项回归测试保留；新增 R10 测试后当前全套回归共 **138 项通过**。
R10 代码在 `experiments/circular_v2/r10/`，结果在 `experiments/circular_v2/r10_results/`，均未改动 R9 冻结源。

## 一、先回答 11 个问题

1. **R9 的 82.34% 可靠吗？修正值是多少？**
   **不完全可靠。** R9 程序卡组 full=82.342920% 的整数分子/分母本身可复现（541823/658008），
   但旧目标匹配把终场快照只按“来源目标名”归类，导致 `full` 高于 `pair`；另外手牌损失把 `any(...)` 最佳选择写成“随机”。
   按 R10 通用终场蕴含模型修正后（同一组 R9 路线，未加新路线）：
   - 程序：full **82.344288%**、pair **82.646108%**、hana **82.742307%**、crystal **82.742307%**；
   - 原始：full **57.263741%**、pair **72.646077%**、hana/crystal **75.782665%**。
   加入 R10 新发现并真实引擎验证的路线后（扩展库 E，27 条 full 路线）：
   - 程序 R9 卡组：full **85.384828%**、pair **86.785267%**、hana **90.622606%**、crystal **90.440238%**、user_end **16.831710%**；
   - 原始卡组：full **60.301546%**、pair **75.045896%**、hana **89.681736%**、crystal **84.455964%**、user_end **17.064990%**。
   修正后的核心不变量 `full <= pair <= hana <= crystal` 成立；R9 原记录中 full>pair 是归类 bug，不是真实概率。
   完整目标对比（含 15 个单额外目标）在 `r10_results/audit/coverage_comparison.{json,csv}`。

2. **为什么 R9 的 full 会高于 pair？**
   旧代码（`r9/library.py` / 旧 goal 匹配）把路线和来源目标绑定，`pair` 只取来源名称为 `pair` 的路线；
   很多已验证 full 终场的快照天然包含鲜花+水晶翼，却没有被重新检查“是否也满足 pair/hana/crystal”。
   R10 `goal_model.py` 对每条已验证路线的真实终场快照做通用区域/计数/资源/条件检查并做目标蕴含：
   `full -> pair -> hana/crystal`，因此不可能再出现 full>pair。
   另外旧模型忽略 `full_normal` 的 `normal_used`；R9 原目标下 full_normal 未被显式约束，修正后程序 full_normal=46.923898%、原始=33.882111%（R9 旧库），扩展库下分别为 56.748% / 44.268%。

3. **随机弃牌修正后构筑怎么变？**
   R9 `scenarios.py` 的 s1/s2 实际是“存在一种弃牌选择”的主动最优（`any`），不是随机。
   R10 实现 active / random / adversarial 三个精确组合模型（物理牌副本计数、弃牌不进牌堆、可进墓地资源、同名牌按物理副本计）：
   - R9 路线库、k=1：程序 active **82.344288%**、random **72.032498%**、adversarial **38.711991%**；
     原始 active **57.263741%**、random **49.197943%**、adversarial **23.212484%**。
   - R9 旧报告写的程序 s1/s2=82.343%/73.793%、原始 56.232%/53.891% 必须撤回“随机”措辞，它们是 active 上界；
     真正随机 k=1/k=2 是程序 72.032%/51.775%、原始 49.198%/37.468%，对抗性 k=1/k=2 是 38.712%/5.077%、23.212%/3.177%。
   - 扩展库 E、k=1：程序 active/random/adversarial = **85.384828/76.028559/45.547167%**；
     原始 = **60.301546/51.872348/24.337394%**。
   R10 重优化在 active 与 random 目标下都没有从 expanded_full 移到新卡组（active k=1 在本牌池等于 full 覆盖；
   random 目标从 expanded 与 program_r9 两个起点 hill climb 的局部最优都是同一副 86.203%/random 77.094% 卡组）；
   这是负结果：当前局部搜索/路线结构下，考虑随机弃牌没有产生新的推荐比例，但改变了绝对概率和原结论。
   详见 `r10_results/audit/coverage_comparison.json`、`r10_results/reoptimize/decks.json`、`random_loss_deep.json`。

4. **程序删掉狱神轴的真实原因？**
   不是“狱神卡都弱”，而是 **R9 战术数据库与语义抽取不完整导致路线看不见**：
   - R9 的 starter 组合没有把 `10266279 狱神影精` 放入矩阵；单卡配置缺失；
   - `r8/filters.py` setcode 比较用 `sc & s == s`，高位 setcode（`12375297` 同时有耀圣/狱神，`10266279` 高位）识别失败；
   - `actions_effects.effect_ops` 对同时含 special_summon 与 to_hand 的效果（`97556336`）只走特殊召唤、不产生检索分支；
   - 执行器 SELECT_OPTION 总是选第一个选项（`1190` 加手），没有按 locale 文本/选项动作选匹配动作（应选 `1152` 特殊召唤）；
   - `25661743` 多选效果（从卡组/额外送墓 + 可选加手）被误当普通 search；
   - 规划器 `normal_summon` 只考虑非中心区，缺少中心区放置变体（`12375297` 需要中心）；
   - `102/704` 的灵摆从手牌放置、PZONE 效果和内置特殊召唤程序尚未建模，导致它们自身单卡路线为 `abstract_model_not_found`。
   R10 用上述通用修复（不写卡名规则）重跑发现：627 条定向 + 120 条自然行，267 engine_verified，新增 69 个 route signature；
   `97556336` strict 单卡可达 14 个目标（含 hana/crystal 和多个单额外目标），`25661743` strict 单卡 12 个目标（hana 等，不含 full/pair）；
   `102/704` 本身单卡仍未建模，但它们在 **16 个双卡 full 路线**中作为手牌 cost/组件参与（102/704 分别出现在 5/4 条 full 路线的实际 cost，eligible 17/15 条）。
   扩展库重优化因此重新引入 `10266279×2`，但仍把 `975/256/704` 降到 0（优化目标下 102 的 generic cost 资格更高）；
   这不是“人类直觉认为狱神必须带”，而是模型覆盖和路线资格的结果。详见 `r10_results/yushen/yushen_diagnosis.json` 与 `r10_results/discovery/matrix_r10.json`。

5. **第三张红阵、第三张小黄的真实边际收益/损失？**
   exchange 固定参考槽位、保持 40 张主卡、逐个替换伙伴计算 `V(D-{b}+{a})-V(D)`；所有数值为 full 覆盖概率的差值（报告换算为百分点）：
   以 R9 program 卡组为例（2→3 步；中位数/最好伙伴/最坏伙伴）：
   - 红阵 `24092792`：**+1.33pp**（范围 -1.92~+1.36pp；最好释放小丑与锁鸟，最坏释放小红）；
   - 绿阵 `64491754`：**+3.23pp**（-0.02~+3.25pp）；
   - 小黄 `85976588`：**+1.98pp**（-1.27~+2.00pp）；
   - 小鸡 `12375297`：**+2.01pp**（-1.24~+2.04pp）；
   - 小绿 `56651978`：**+2.13pp**（-1.12~+2.16pp）。
   0→1 对红/绿/黄/小鸡约 +74~+78pp（小绿约 +29pp）、1→2 约 +8~+10pp，2→3 明显递减；释放伙伴若是核心 starter（如小红/小绿）则第三张可能是负收益。
   原始卡组因 0/1/2 起点不同，红阵/小黄 2→3 中位数约 +1.5pp/+2.0pp，但释放核心伙伴时同样可大幅为负。
   完整 0→1/1→2/2→3 按伙伴表在 `r10_results/exchange/focus_marginals.csv`、汇总在 `exchange.json`。

6. **去掉其他狱神件后，两张无垢者的角色？**
   `97556336 无垢者 米底乌斯` 在扩展库 full 路线中 required 5 条、actual cost 1 条、generic eligible 15 条；
   死卡模式（程序卡组，给定手牌含该卡）：禁止主动效果 A 损失约 0.005%，禁止作素材 B 0%，禁止作费用 C 0.736%，
   完全禁止参与 D 0.596%，换成保留 generic cost 的惰性占位 E 约 0.005%。
   因此两张无垢者主要是 **泛用手牌 cost 资源**，其次是少量主动/组合路线；重复副本的冗余价值存在但很小
   （2+ 手牌时移除一张损失 0%，移除全部条件损失约 2.04%）。
   结论：去掉其他狱神件后它不是“完全死卡”，但也不足以支持带满 3；扩展库优化把它降到 0 并用 10266279 的 generic cost 资格替代，
   这与 dead-card 模式结果一致。详见 `r10_results/deadcard/deadcard.json`、`deadcard_summary.csv` 和 `yushen_diagnosis.json`。

7. **随机删掉已知战术会怎样改变推荐构筑？**
   在扩展库 E 的 27 条 full 路线上做固定种子消融（A R9 原库、B 修正 R9、C 只耀圣、D 含狱神、E 全发现；
   F 独立路线随机删 10/20/50%，T 按 tactic trace 删除；I 删除某 starter 全部路线；J 删除某目标来源路线）：
   - 10%/20% 的独立删除和 trace 删除，推荐卡组保持同一局部最优（102×2、123/135/240/566/595/644/859 各 3）；
   - 50% 独立删除两个固定 seed 中一个（s202）改变为 240×2/256×1，另一个仍保持原推荐；
   - 删除 135/595/644 路线改变目标覆盖但多数仍收敛到相近卡组；删除 566 路线改变为 704×2 的卡组；
   - 删除 `full` 来源只余 2 条路线，目标覆盖骤降但仍能优化出局部卡组；
   - D（只含狱神路线）覆盖目标 69.658% 低于 E 的82.6%（同一 240 eval 预算），说明缺少耀圣路线时局部最优不同。
   注意本次消融优化从原始卡组单起点、240 evals 预算；所有变体同池/同变量/同预算，因此比较的是同一局部搜索下的稳定性，
   不是全局最优证明。完整表在 `r10_results/ablation/ablation.json`。

8. **哪些卡对具有真实引擎可验证的协同/替代？**
   两层证据：
   - R10 发现矩阵中 16 对双卡 full 已验证组合（合并 R9 矩阵后 17 对），按 strict 单卡可达性分类：
     **5 对互补协同**（单卡都不能达 full，双卡可达 full）、6 对“一侧单卡已 full/另一侧补组件”、6 对无单卡路线观察。
     互补协同例子：`25661743+59581480`、`10266279+59581480`、`12375297+59581480`、
     `59581480+70488851`、`59581480+97556336`（均为真实引擎 full 验证；单卡 256 只到 hana/crystal、595 不达 full）。
   - 固定参考槽位二阶交互 `I(A,B)=V11-V10-V01+V00`：156 个可负担组合（4 组参考槽位×4 基准卡组，受同名 3 张限制）；
     full 覆盖最大正交互 +0.59pp（原始卡组 24092792+85976588），最大负交互 -0.43pp（原始 12375297+85976588）；
     tactic union 最大正交互 +2.25pp（25661743+97556336）；代表正/负案例已做 8 seed 真实引擎配对验证，
     未观察到数学预测与引擎相反的结果（`I_engine` 小样本噪声为 0/0.125；数学边际本身小于 1pp，8 seed 不足分辨，
     但逐 seed 的 math/engine 成功率一致）。具体战术原因是路线依赖：如 256 与 595 分别只能到中继/半场，合起来补足 full 所需材料；
     123/859 都集中在卡组检索/放置与 generic cost 槽，替换固定手坑时正交互被共享资源抵消。
   详见 `r10_results/synergy/synergy.json`、`synergy_matrix.csv`、`synergy_engine.json`、`pair_engine_synergy.json`。

9. **修正后的程序卡组是什么，与 R9/原始人类卡组差异？**
   自动优化输出（未手填比例；主卡 40，固定 17 张手坑/泛用不变，固定额外 15）：
   - `expanded_full`（扩展库 E，86.203055% full）：`10266279×2, 12375297×3, 13597785×3, 24092792×3, 56651978×3,
     59581480×3, 64491754×3, 85976588×3` + 固定 17；
   - `program_r9`（R9 程序，扩展库下 85.384828%）：`123×3,135×3,240×3,566×3,595×3,644×3,859×3,975×2` + 固定 17；
   - 原始人类卡组（原始额外 14，扩展库下 60.301546%）：`102×1,123×2,135×3,240×1,256×3,566×3,595×3,644×2,704×2,859×1,975×2` + 固定 17。
   差异：扩展程序把 R9 的 `975×2` 换成 `102×2`，并把 123/240/644/859 等核心堆到 3；原始人类仍保留更多 256/704/102 和更少的红阵/小黄/小鸡/绿阵。
   `corrected_consistency` 在修正 R9 路线库 B 上优化，得到与 expanded 相同的卡组（B 目标覆盖 83.156132%，E 下 86.203055%）。
   `active_loss`/`random_loss` 深搜后仍未离开 expanded 卡组；这本身是当前局部目标下的非支配结果。
   所有算法卡组都有 `.ydk`：`r10_results/reoptimize/{original,program_r9,corrected_consistency,expanded_full,active_loss,random_loss,pareto_*}.ydk`。

10. **程序能否识别反常规但有效的构筑？**
   能识别一部分，但不能宣称模型已足够完整。最直接的反常规证据是程序自动选择
   `10266279×2`、删掉人类带的 `975×2`/`256×3`/`704×2` 并把 `240/644/859/123` 堆到 3；
   在冻结的 150 seed（600 次真实引擎开手，4 副卡组配对）独立验证中：
   - 原始卡组 engine lower bound **64.67%**（math 58.67%），program_r9 **84.00%**（math 83.33%），
     expanded_full **83.33%**（math 83.33%）；expanded 对原始配对差 +18.67pp，95% CI [+10.72,+26.62]；
   - 数学精确覆盖与样本有抽样波动（程序 exact 86.20% vs 150 seed 83.33%）；
     没有出现 `math_true_engine_unknown`（0/150 全部卡组为 0）；出现 9/150 原始卡组的 `math_negative_engine_true`
     （固定路线库漏掉引擎可行替代路线，主要来自手牌直接使用 123 等），程序仅 1/150；未知主要是 budget/abstract_model_not_found，不冒充不可达。
   因此：程序能在当前卡池/语义覆盖内找到比人类更符合数学目标的反常规比例，且真实引擎没有否定主结论；
   但 102/704 的灵摆语义未建模、unknown 仍存在，不能把“程序没找到”当绝对不可达。

11. **模型是否具备扩大卡池/研究 40 张全异构建的条件？**
   接口已具备：`DeckConstraints(main_size=40, max_copies=3, fixed_cards={}, allowed_pool=[], forbidden_cards=[],
   card_bounds={}, banlist={}, min_copies={}, max_copies_per_card={}, extra_cards=[], fixed_extra=True, extra_size=15)`，
   支持 0~3 及逐卡 min/max、禁卡/限制卡；小数学环境已验证包含单调性：
   max1/2/3 可行副数 7/357/728、最优覆盖分子 50/100/100、D1⊆D2⊆D3 且 `max V1<=max V2<=max V3`（`constraints/monotonicity.json`）。
   当前耀圣卡池只有 19 个不同卡号（固定+可变），40 张全异构建 **不可行**（需要 40 个不同 code）；
   不能用无关卡填充而不改变语义，所以未伪造 40 张全异构筑。扩大卡池时需同时扩充真实引擎可发现的 tactic/route 库，
   并保留固定额外/禁卡表；搜索层可用穷举小池、缓存 `CoverageCache`、hill climb、并行进程和增量重算。

## 二、R9 数学模型审计（`r10_results/audit/`）

- **基线复现**：R9 存储 82.342920/71.733322/32.905223/20.877558 与整数公式一致（`r9_math_audit.json`），
  说明旧结果不是 float 误差；问题是目标蕴含、`normal_used`、`extra_min` 和场景模型。
- **目标通用匹配**：`goal_state.py` 从真实 final_summary 构建 field/faceup_szone/set_szone/hand/grave/removed/overlays Counter，
  支持区域计数、`total`/`deck` bounds、`normal_used`、矛盾目标；`goal_model.py` 提供 normalize/implies/intersection/equivalence。
  路线闭包按最终状态匹配所有适用目标，`route_signature` 对相同 hand/deck/extra/generic 约束去重并合并 tactic_ids；
  `probability_r10.py` 提供 union、all、per-goal、蕴含违规检查。
- **extra_min bug**：R9 覆盖忽略 `extra_min`。原始卡组额外缺 `5559570` 时，旧计算对 `t0015_s1_5559570`
  高报 74.730398%→修正后 0%；`t0006/t0008` 52.810908%→16.212873%。R10 已按额外卡组约束过滤。
- **counterfactual `search_target_shortage_prob`**：R9 该公式代数上恒为 0（`audit_r9_counterfactual.py`），已记录为审计发现，不作为 R10 推荐依据。
- **修复后前后对照**（同一程序/原始卡组，修正 R9 库 vs 扩展库）：

| 卡组 | 阶段 | full | pair | hana | crystal | full_normal | user_end |
|---|---|---:|---:|---:|---:|---:|---:|
| program_r9 | R9 记录 | 82.343 | 71.733 | 32.905 | 20.878 | — | — |
| program_r9 | 修正 R9 库 | 82.344 | 82.646 | 82.742 | 82.742 | 46.924 | 0.000 |
| program_r9 | 扩展 R10 库 | 85.385 | 86.785 | 90.623 | 90.440 | 56.748 | 16.832 |
| original | R9 记录 | 56.232 | 65.659 | 32.629 | 19.250 | — | — |
| original | 修正 R9 库 | 57.264 | 72.646 | 75.783 | 75.783 | 33.882 | 0.000 |
| original | 扩展 R10 库 | 60.302 | 75.046 | 89.682 | 84.456 | 44.268 | 17.065 |

（原始卡组使用原始额外 14 张，程序卡组使用候选额外 15 张；完整逐目标见 `coverage_comparison.csv`。）

## 三、P0 随机弃牌（`r10/discard_core.py`、`discard.py`、`probability_r10.py`）

- 三个模式严格定义：active=存在弃牌选择使某路线可行；random=按物理副本组合 `∏C(h_i,d_i)/C(5,k)` 加权，
  匿名无关牌用 `-1` 计数；adversarial=所有弃牌结果都可行。被弃牌从手牌移除、不回到牌堆；同名牌按物理副本计；
  可选 grave 资源模型区分送墓/除外/回牌组/回手。
- 已知答案测试（`tests/test_r10_discard.py`）覆盖：1 starter+4 死牌 random=4/5、adversarial=0；
  1 starter 重复 2 张+3 死牌 random/active/adversarial=1.0，k=2 random=0.9；
  2 个可替代不同 starter（牌库 `{1:1,2:1,3:3}`）k=1 三者均 1，k=2 random=0.9、adversarial=0，k=3 random=0.7；
  送墓资源模型 active/random 与“不回牌堆”均通过。
- 对 R9 手牌损失结论的修正见问题 3；旧 `scenarios.json` 保留作历史记录，R10 重算结果另存。

## 四、P0 名称/身份核对（`r10/identity.py`、`audit/identity_audit.json`）

- 统一身份模块从 `cards.cdb` 读 code→name，从 locale `strings.conf` 读别名；声明检查自动报错。
- 正确映射：`小鸡=12375297 耀圣诗之狱神精`，`学弟=97556336 无垢者 米底乌斯`；小红=13597785、小蓝=59581480、小绿=56651978、小黄=85976588、
  红阵=24092792、绿阵=64491754、狱神影精=10266279、混绝狱神=70488851、绝解狱神门=25661743、调狱神=5914858。
- 审计 84 个唯一卡号、47 个引用文件、0 个 cards.cdb 缺失；唯一错误是 `ROUND9_REPORT.md` 55/57 行把“小鸡”写成 97556336。
  数字结果文件本身 alias-free，19/19 name/code 行与数据库一致，**数值结果不受名称错误影响**。
  `学弟` 在 R9 报告中未出现；17 个 code 缺 Lua 脚本（含惰性填充牌及 5559570 等）已单列；
  发现 R9 报告对 `975` strict 结果描述过时（见问题 4）。所有数值路径无按卡名分支。

## 五、P0 狱神轴诊断（`r10_results/yushen/yushen_diagnosis.json`）

- 发现矩阵 `matrix_r10.json`：627 定向行 +120 自然行；状态 engine_verified 267、budget_exhausted 215、abstract_only 34、
  abstract_model_not_found 231；耗时 216.97s；合并世界 173 条唯一 signature。
- 单卡/配置：975 strict 14 目标通过、any_cost 15、archetype 13；256 strict 12、any_cost 13、archetype 10；
  102/704 strict/any_cost/archetype 均 21 行 abstract_model_not_found（原因：灵摆从手牌放置未建模/效果未抽取）；
  123 strict/archetype 未建模但双卡组合很多。
- 指定终场可达（任配置 verified 行数）：鲜花/水晶翼/红阵/电光赛道名将/小绿在手：
  975 = 43/37/23/5/14；256 = 24/16/14/5/10；102 = 42/42/20/2/20；704 = 35/33/16/2/16。
- 双卡 full 已验证 16 对（含 102/704/256/975 与耀圣 starter 的多对组合，列表见 JSON）；
  手牌 cost 协同记录 105 行（如 102/704 作为 644 特殊召唤手牌 cost，非其自身效果）。
- 结论：R9 删除狱神轴是路线覆盖缺失；R10 扩展后 102 作为 generic cost 被重新纳入，704/975/256 在当前优化目标下仍可为 0；
  这是“模型能看见什么”限制，不是对卡牌的绝对评价。

## 六、战术数据库覆盖消融（`r10_results/ablation/ablation.json`）

- 30 个变体同池、同变量、同 hill climb（原始起点、240 evals、8 rounds、8 进程），记录目标覆盖、全库 E 独立指标、
  与 R9/原始卡组距离、逐卡变化：
  A R9 原库 15 路线；B 修正 R9 15；C 耀圣-only 14；D 含狱神 13；E 全发现 27；
  F10/20/50 独立随机删路线（seed 101/202）；T10/20/50 按 trace 去重后删；I 删 9 个 starter 路线；J 删 4 个目标来源。
- 结果摘要：E 目标 82.6%（full 82.6%、union89.672%、random1 73.407%）；10%/20% 随机删路线多数保持同一推荐；
  50% 独立删 s202 变为 `240×2/256×1`（full 84.019%、union92.281%、random1 74.742%）；
  D 目标仅 69.658%（full81.372%）、I_delete_566 81.990%、I_delete_644 81.372%、J_delete_full 仅 2 路线目标9.566%。
- 所有变体的完整 deck hash/卡数差/指标在 JSON；结论：当前推荐对 10~20% 已知路线缺失较稳定，50% 或删核心 starter 路线会改变；
  该局部分析不能证明全局稳定性。

## 七、副本数边际价值（`r10_results/exchange/`）

- 对 original、program_r9、corrected_consistency、expanded_full 四副卡组，保持主卡 40，穷举所有可兑换 `D' = D-{b}+{a}`：
  矩阵 567 行、焦点 2085 行、1241 唯一牌组；指标含 full/pair/union/strict single/two-card/duplicate draw/hand loss/
  starter strip recovery/unknown opening ratio；`exchange.json` 8.7MB，CSV 9.1MB+。
- 焦点卡覆盖 2nd/3rd 红阵/绿阵/小黄/小鸡/小绿/小红/小蓝、2nd 无垢者、1st 狱神影精/混绝狱神/绝解狱神门；
  每步给出 0→1、1→2、2→3 的释放伙伴、释放槽位和全部指标差值，见 `focus_marginals.csv`。
- 关键：副本边际强依赖释放伙伴（替换手坑 vs 核心 starter 符号可反转），整体递减；3rd 红阵/小黄在 program 下约 +1.3~+2.0pp 中位收益，
  但释放核心时可为负；不能脱离伙伴单独声称“第三张必带”。

## 八、二阶协同/替代（`r10_results/synergy/`）

- 4 组固定参考槽位（`14558127/14558127`、`42141493/70088809`、`9742784/97268402`、`14558127/42141493`）
  ×4 基准卡组，数学先算全部可负担组合 156 个（568 个不可负担：受同名 3 张上限约束），逐指标 `I`；
  最大 |I_full| <1pp，union 正交互最高 +2.25pp；完整 `synergy_matrix.csv`。
- 真实引擎：`synergy_engine.json` 对正/负 top 案例做 8 seed 配对开手（四格 D00/D10/D01/D11 共 128 次）；
  math/engine 逐 seed 一致，未出现数学正而引擎明确不可达；小样本不足以分辨 <1pp 的交互，作为机制抽查而非独立功效检验。
- 引擎互补协同对来自 discovery matrix 的 17 对完整分类：`pair_engine_synergy.json`，
  5 对互补、6 对单侧 full/另一侧补组件、6 对无单卡路线；战术原因包括中继素材互补、通召/检索点竞争和 extra deck 目标共享。

## 九、死卡重定义（`r10_results/deadcard/`）

- 不做“死卡负分”；对实际手牌 H 和物理卡 c 计算 `V(H)-V(H without c)` 的 A-E 模式：
  A 禁止主动效果、B 禁止作召唤素材、C 禁止作发动费用、D 完全禁止参与、E 换成保留 generic 手牌 cost 的惰性占位。
  按精确手牌状态枚举（original 24882 状态、program/expanded 12662 状态），输出条件概率与 overall 概率。
- 结果示例（program 卡组）：小红 A 53.7%、B 29.5%、C 0.02%、D 29.4%、E 24.4%（主动 starter 主导）；
  小蓝类似；绿阵/红阵主要价值在作为终场需求/费用；无垢者主要 generic cost（C 0.74%、D 0.60%、E 0.005%）；
  原始卡组红阵在手上条件覆盖 0，因为旧 full 路线要求从卡组检索/放置红阵而模型无“从手牌直接盖放”路线，
  这是路线位置模型的真实缺口（不能解释为红阵死卡）。
- 重复副本：报告 `remove_one_loss_cond_2plus` 与 `remove_all_loss_cond_2plus`，如 program 小红/小蓝 2+ 手牌时移除全部损失约 50%，
  单张移除通常 0%；证明“两张同名”价值主要在防断 starter 而非线性翻倍。
- Shapley 未做：当前路线/手牌空间下全排列高阶边际成本高，且单卡 A-E 与重复/联合移除已给出可解释分解；作为后续工作。

## 十、战术库自强化偏差（`r10_results/selfbias/`）

- 审计发现：矩阵覆盖/优化器只依赖已发现路线，存在“0 贡献→删除→不再发现”的闭环风险；
  R10 用独立研究卡组（`yushen_heavy`、`balanced`、`under_explored_focus`，均 40 张合法）与独立搜索预算做抗偏实验：
  12 条研究搜索行（engine_verified/abstract_model_not_found/budget_exhausted），找到 4 个可嵌入路线签名，其中 1 个为
  旧 173 路线之外的新 signature（可嵌入且合法）；旧历史路线全部保留。
- 每张 variable code 的探索覆盖状态在 `exploration_status.csv`：所有 11 个 code 均有 >=16 次尝试；
  102/704/975/256/123 的 required/actor/cost/eligible 路线数分别记录；704 无自身 actor route，归为 generic_cost_or_material_only，
  自动生成 6 条可达性问题的 `reachability_questions.json`（全部指向 704，hint 为缺少灵摆手牌放置/PZONE 效果/内置特殊召唤语义）。
- 将新发现的 1 条路线加入后重算所有候选卡组覆盖：全部候选 delta 0（`recompute_after_new_tactics.json`），
  并输出一次 hill climb 结果；不影响主推荐，但保留探索闭环和问题生成器。

## 十一、重新优化耀圣比例（`r10_results/reoptimize/`）

- 算法输出（非手填）：original、program_r9、corrected_consistency、expanded_full、pair、hana、crystal、full_normal、user_end、
  goal_union、active_loss、random_loss 共 12 个候选与 Pareto 前沿 11 个非支配点；主卡 40、固定 17、固定额外 15、同名≤3。
- 指标表见第七节；`decks.json` 含每副的 hash、主卡计数、全部指标；ydk 全部写出。
- 负结果：active/random 深搜未使推荐离开 expanded_full；修正 R9 库与扩展库在单起点局部搜索下收敛到同一卡组；
  current Yaosheng 卡池无法 40 张全异，未用无关牌填充。

## 十二、通用约束接口与单调性（`r10_results/constraints/monotonicity.json`）

- `DeckConstraints` 已实现 40 张/同名 3 张/禁限/逐卡 bounds/固定卡/额外固定与合法校验；
  小环境穷举验证 max_copies=1/2/3 的可行集合嵌套与最大值单调（7/357/728 副，50/100/100 分子）。
- 当前池仅 19 个不同卡号，40 张全异不可行；接口在更大合法池上可直接复用。
- 小池穷举耗时 0.107s；大池按 `optimize()` 自动切换到 hill climb（5000 阈值）。

## 十三、真实引擎独立验收（`r10_results/engine_verify/`）

- 开发集：`dev` 4 seeds、`dev20` 20 seeds（40.7s）验证固定路线重放、重规划、冻结流程和 R10 语义补丁，确认无崩溃、
  math_positive 未被引擎否定。
- 冻结：`freeze_r10.json` 固定四副卡组 counts/hash、R10 路径库版本、搜索配置
  `max_routes=8, max_expansions=1000, time_limit=5s, greedy/goal_count`；冻结后未改评估/搜索代码，未用 held-out 调参。
- 独立 held-out：150 个未参与开发/优化的 seed（900000–900149），四副卡组配对共 600 次真实开手，219.5s：

| 卡组 | n | 数学样本率 | engine lower bound | fixed replay | replan-only | unknown/150 | math_neg_engine_true |
|---|---:|---:|---:|---:|---:|---:|---:|
| original | 150 | 58.67% | **64.67%** [56.74,71.86] | 58.67% | 6.00% | 53 | 9 |
| program_r9 | 150 | 83.33% | **84.00%** [77.30,89.01] | 83.33% | 0.67% | 24 | 1 |
| expanded_full | 150 | 83.33% | **83.33%** [76.55,88.45] | 83.33% | 0.00% | 25 | 0 |
| corrected_consistency | 150 | 83.33% | **83.33%** [76.55,88.45] | 83.33% | 0.00% | 25 | 0 |

- 配对差（engine）：original−program_r9 = -19.33pp（95%CI [-25.94,-12.73]），original−expanded = -18.67pp（[-26.62,-10.72]），
  program_r9−expanded = +0.67pp（[-6.14,+7.48]，不显著）。
- 未观察到 `math_true_engine_unknown`；`unknown_budget` 来自 replan budget_exhausted/abstract_model_not_found，单独记录；
  9/1 个 `math_negative_engine_true` 是真实 tactic-recognition 遗漏（如手牌直接使用 123 的替代路线），不等同于不可达。
- 精确数学覆盖与 tactic-recognition error 分开报告：数学覆盖率、固定路线 replay、replan-only、unknown、负样本反例均分别列出。

## 十四、性能、结构化产物与复现

- 运行时间（单机 Windows，工作树，20 CPU；未计外部下载）：
  discovery 216.97s；reoptimize 191.76s；ablation 292.83s（opt 216.93s）；exchange 511.49s（eval 510.83s，1241 唯一牌组）；
  synergy 133.15s；synergy_engine 63.06s；deadcard 6.35s；selfbias 9.81s；selfbias_recompute 10.87s；yushen 3.58s；
  coverage_compare 7.96s；engine_verify held-out 219.49s，dev20 40.70s。汇总在 `r10_results/performance.json`。
- 测试：`python -m unittest discover -s experiments/circular_v2/tests -t . -p 'test_*.py'` → **Ran 138 tests ... OK**
  （原有 107 项 + R10 31 项：goal probability、discard、identity/semantics、deck constraints、audit regressions）。
- 产物：
  - `r10_results/audit/{r9_math_audit.json,identity_audit.json,recompute_r9.json,coverage_comparison.json,coverage_comparison.csv}`
  - `r10_results/discovery/matrix_r10.json`
  - `r10_results/yushen/yushen_diagnosis.json`
  - `r10_results/ablation/ablation.json`
  - `r10_results/exchange/{exchange.json,exchange_matrix.csv,focus_marginals.csv}`
  - `r10_results/synergy/{synergy.json,synergy_matrix.csv,synergy_engine.json,pair_engine_synergy.json}`
  - `r10_results/deadcard/{deadcard.json,deadcard_summary.csv}`
  - `r10_results/selfbias/{selfbias.json,reachability_questions.json,exploration_status.csv,recompute_after_new_tactics.json}`
  - `r10_results/reoptimize/{decks.json,*.ydk,random_loss_deep.json}`
  - `r10_results/constraints/monotonicity.json`
  - `r10_results/engine_verify/{freeze_r10.json,engine_verify.json,engine_verify.csv,progress.jsonl,dev/,dev20/}`
  - `r10_results/performance.json`
- 复现命令（工作树根目录，`PYTHONIOENCODING=utf-8 PYTHONPATH=.`）：

```bash
cd D:/others/yuginu/build/circular-v2-solver
python -m experiments.circular_v2.r10.audit_r9
python -m experiments.circular_v2.r10.coverage_compare
python -m experiments.circular_v2.r10.discovery
python -m experiments.circular_v2.r10.yushen
python -m experiments.circular_v2.r10.reoptimize
python -m experiments.circular_v2.r10.random_reopt
python -m experiments.circular_v2.r10.ablation
python -m experiments.circular_v2.r10.exchange
python -m experiments.circular_v2.r10.synergy
python -m experiments.circular_v2.r10.pair_synergy
python -m experiments.circular_v2.r10.synergy_engine
python -m experiments.circular_v2.r10.deadcard
python -m experiments.circular_v2.r10.selfbias
python -m experiments.circular_v2.r10.selfbias_recompute
python -m experiments.circular_v2.r10.constraints_demo
python -m experiments.circular_v2.r10.performance
python -m experiments.circular_v2.r10.engine_verify --dev --n 4
python -m experiments.circular_v2.r10.engine_verify --start 900000 --n 150
python -m unittest discover -s experiments/circular_v2/tests -t . -p 'test_*.py'
```

## 十五、结论边界与负结果

- R9 82.34% 只能作为“旧目标口径下的复现值”；修正目标口径后 full 82.34%/pair 82.65%，扩展路线库后 full 85.38%/pair 86.79%。
- R9 手牌“随机损失”数字是 active 上界，不能继续当随机结论；正确随机/对抗概率显著更低。
- 狱神轴删除是语义/路线覆盖不足的产物，不等价于卡牌无效；扩展库重优化仍会删除部分狱神件，说明“发现更多路线”也不保证每张卡保留。
- 协同/边际收益依赖释放伙伴和路线口径；大范围 `|I|<1pp` 的 slot 交互不能被小样本引擎检验分辨，
  真实引擎可验证的是 17 对 full 双卡组合和互补分类，而不是所有概率边际。
- 当前局部 hill climb 在消融/随机损失/active 目标下多次停在相同局部最优；未做全局最优证明，
  也未实现 40 张全异构建（池只有 19 个卡号）；未修改原卡组、MDPro3 和冻结的 R8/R9 源。
