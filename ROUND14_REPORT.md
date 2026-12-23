# ROUND14 报告：基于战术可达概率与期望等待抽数的无人工赋分牌效数学模型

分支：`experiment/circular-v2-solver`（基线提交 `44b9233`，R13 之后继续）。
代码：`experiments/circular_v2/r14/`；结构化结果：`experiments/circular_v2/r14_results/`；测试：`experiments/circular_v2/tests/test_r14_core.py`、`test_r14_duel.py`。
核心约束：**没有任何卡的强度分/人工权重表**。所有数值来自状态规则、物理无放回手牌概率、精确 DP/MDP 或固定种子采样；目标由可执行状态谓词给出。

复现：

```bash
python -m experiments.circular_v2.r14.run_r14
python -m experiments.circular_v2.r14.run_r14 --with-duel   # 额外重跑约 207s 的 14 卡组 MiniDuel 套件
python -m pytest experiments/circular_v2/tests/test_r14_core.py experiments/circular_v2/tests/test_r14_duel.py -q
python -m pytest experiments/circular_v2/tests -q
```

全量测试：**182 passed in 77.35s**（原有 163 项 + R14 新增 19 项）。全流程耗时（不含已生成的 duel_suite）：
theory 0.26s、effect 0.19s、goal 10.97s、real 17–20s、counterexamples 0.03s；duel_suite 14 卡组 207.5s、RSS 21.9→109.8 MB。真实卡组阶段 RSS ~301–304 MB（主要来自 R10 world / R13 solver 加载）。

---

## 一、对 15 个问题的直接回答

1. **最小初始手牌数 K 是否合适？**
   适合做“最小资源门票 + 见证手牌”的诊断，不适合单独做牌/卡组排序或价值分。
   人对 G1/G2/G3 的 K 分别为 1/1/3，G3 的 h=3 可达手牌集合只有 1 个；`starter` 与 `starter2` 的 K 和 F 曲线完全相同，`p1` 单独 K 不可达、`p1+p2` 才可达。
   但 K 只回答“存在”，忽略概率、牌组规模、对方干扰与时间；例如 `draw_engine`（K=1，F3=0.95）与 `lethal_res`（K=2，F3=0.60）相比，K 更小、F 更高，但对 adversarial 真实胜率只有 0.047 vs 0.232。结论：K 适合验证路线/找最小起手见证，不可单独赋分。

2. **F(D,G,h) 是否反映投入价值？**
   反映“随机 h 张起手可达目标”的精确概率，但**不等于效果激活价值，也不等于单卡投入价值**。
   固定状态效果价值（允许−禁止效果）`starter` 为 1.0；而牌组中单个槽位用 `starter` 替换 `blank` 的 F(h=3) 增量只有 0.3（effect_value.json）。复制边际递减：0→1 份 +0.2679、1→2 份 +0.1786、2→3 份 +0.1071；`starter` 换成 `starter2` 完全不变（F3=0.3），换成 `p1` 降到 0.15。F 还会因抽到检索目标/废件而下降（第 4 类反例）。结论：投入价值应是固定牌组张数与目标下 F/K/R 的边际，并配合同效替代与重新优化；效果价值必须单独计算。

3. **等价手牌数是否稳定？**
   不稳定，且**不能强制单调/单根**。`model_equiv.py` 明确返回 `exact_point / bracket_root / plateau / multiple_roots / out_of_range / no_root`。
   例：`search+T` 的 F 曲线 `[h0=0, h1=.25, h2=.3333, h3=.25, h4=0]`，目标 0.3 得到两个根 1.6 与 2.4（拒绝硬选）；平坦区间 `[.5,.5,.5]` 返回 plateau [0,1,2]；同 F3=0.8214 的 3 张启动件在 N=8 牌组中等价手牌是 3.0，在 N=40 牌组中是 3.5745；耀圣 `program_r9` full 的 F5 超出 `original` 参考曲线范围，返回 `out_of_range`。等价手牌数必须绑定（目标、参照曲线、牌组张数）。

4. **期望等待抽数能否统一效果？**
   只能统一为**状态-目标-时间预算相关的截断量**，不能给每张卡一个固定等待分。
   `R_H(s,G)=E[min(T_G,H)]` 对随机无放回抽牌精确成立，已验证 `R_H=Σ_{k=0}^{H-1}P(T_G>k)`；同时分开保存首次命中分布、即时可达率、截至 k 曾可达率、P(T=∞)、未知状态概率。
   但同一效果在不同时间/LP 下价值不同：`burn` 在对方 LP=1000 时可达(致命)、8000 时不致命；同一无效在 combo 未结算时保存 4 点损失，已结算成两个 draw2 后只保存 2 点（theory check 15）。等待也不是可加的：race 模型中相同（甚至绝对值相等）的期望等待变化在不同 H 下产生不同胜率，7 组参数出现顺序翻转（如 N=8,Ms=2,Mo=2：H=2 自身改善 +0.165 vs 延阻对方 +0.027，H=8 变为 +0.134 vs +0.161）。

5. **什么时候检索优于随机抽二？**
   当需要的是一张明确的必需牌、且检索目标仍在牌组中时，检索严格占优：精确 MDP 中单必需牌 `search_start`=1.0 vs `draw2`=0.6；当需要同回合拿到两张不同/两份资源时，`draw2` 可一次命中多张而占优：需要两张 starter 时 `search_start`=0.0 vs `draw2`=0.2。若检索目标已全部上手，检索失效（手牌 `{search,T}`：unreachable；`{search,blank}`：reachable）；此时增加一张 T 拷贝反而把 h=2 可达率从 0.333 提到 0.5（theory checks 5、9、14）。

6. **三次无效能否折算成等效资源？**
   不能。无效的价值是威胁树上的减损函数，不是线性资源。minimax 表：单个 draw2 威胁下 0→1→2→3 次无效的边际为 `[2,0,0]`；三个独立 draw2 威胁下为 `[2,2,2]`；combo 威胁为 `[4,0,0]`（第 2/3 次无效不再增加）；无效代价 1 时为 `[1,0,0]` / 三个独立威胁 `[1,1,1]`。对方有 2 个独立补点时，1 次无效价值从 5 降到 0（setup 7）。因此“3 次无效≈3 份等效手牌/资源”没有依据，必须按目标与对方威胁结构计算。

7. **破坏、除外、弹回有什么差别？**
   本轮的精确模型只覆盖了“破坏”及其送墓/破坏收益，以及 GY/除外的费用与效果区域；**bounce 与 banish 作为去除手段未实现，不能据此宣称三者等价**。已实现部分给出明确差异：破坏 `gift` 触发对方从牌组特召 `res`，对方场面未净减少（清场目标 unreachable），破坏普通 `res` 才可达；可见卡差在破坏 gift 后为 −1，破坏普通 res 为 0；破坏的前后状态与目标可达性都不同。除外的费用/资源流已在卡片效果层支持，但对手场的除外/弹回终点状态没有进入 MiniDuel，是明确的未覆盖项。

8. **自肃是否应自动给负分？**
   否。自肃应以“动作集合被限制”进入状态，而不是人工扣分；价值取决于路线是否真的需要被限制的动作。虚拟环境中 `restrict no_ss`、`ss_only:<name>`、场面上限通过 `legal_actions` 过滤体现；如果目标路线不需要特殊召唤，自肃对可达性没有影响，若路线必须 ss 则直接封死。`lock_draw` 等限制卡只有在你实际走需要 ss 的路线时才体现代价；不能脱离目标/路线给“自肃=-固定分”。

9. **如何自动检测砖？**
   以目标/路线为单位做零/负边际检测，而不是全局贴“砖”标签：
   - 不出现在任何最小 K 见证或可达手牌集合的贡献路径上；
   - 固定牌组张数替换为等效空白后，F/K/R 不改善或改善低于替代品；
   - 增加手牌张数反而使 F 下降（`search+T` 的 F：h2=.3333 → h3=.25；h4=0）；
   - 需要区分“自然上手是砖、留在牌组是检索目标”：多一张 T 会把检索战术 h2 从 .333 提到 .5（第 5 类反例）。所以砖是 **goal-relative** 的，同一张卡对 A 目标为砖，对 B 目标是关键目标；应按每个目标同时报告“上手坏/在牌组好”的符号。

10. **第二张、第三张同名卡的价值是多少？**
    没有固定值，取决于在手牌/牌组中的角色与目标：
    - `starter`（非 HOPT）：F3 边际 0→1 +.2679、1→2 +.1786、2→3 +.1071，递减但为正；
    - 同名 HOPT：手牌 `hopt_draw x1` 与 `x2` 的 MDP 值都是 3/10（手里第二张不增加当回合动作），但牌组多投入仍提高“起手有它”的概率（牌组存在手牌 x2 与 x1 的 hand MDP 对比 `draw2`：.3→.4）；
    - 魔女路线：3 个不同激活者（每张 1 份）把 F5 从 5.47e-5 提高到 1.596e-4；第二张魔女拷贝把 F5 提到 1.079e-4；
    - 互补组合 `p1+p2` 在 h2 的交互项 +.0667（单独都为 0），替代品 `starter+starter2` 交互项 −.0667（F2 从各 .2667 合成 .4667，低于相加 .5333）；配对 MC（3000 样本、seed 7）交互项 CI 分别 [.0459,.0621] 与 [−.1227,−.0620]。所以第 2/3 张价值必须针对目标、同名 HOPT 规则与替代品竞争来算。

11. **不同目标能否直接比较？**
    不能强行合并。G1/G2/G3 的可达手牌集合给出可证偏序：G3 ⊆ G1、G3 ⊆ G2（真包含关系验证通过），但 G1 与 G2 不可比：h3 可达集合大小 15 vs 11，G1-only 11 个、G2-only 7 个；F3 为 .446 vs .268；`starter` 在 G1 边际 .446，在 G2 为 0，`starter_fin2` 正好相反。G3 需三张牌同时满足 K=3、可达集合只有 1 个。G5（本回合致死，lethal_starter F3=.3）与 G6（顶住对方下一回合，有 neg 时 1.0、无 neg 0.0）是不同固定状态目标；G7 有限回合胜率随 H=2→4 从 .100→.185（lethal_starter）而变化。结论：只在可证蕴含/集合包含时能比，其他情况保留多目标/多指标，不加人为权重。

12. **哪个指标最符合有限回合真实胜率？**
    没有一个达标；单战术指标与真实胜率的相关性弱且会反向。
    14 个 MiniDuel 卡组、hand3、horizon4 的精确 DP：
    - 对 random 对手：F3 ρ=+0.418（误判率 .349）、R_H4（越低越好）ρ=−0.198、K ρ=−0.215、等价手牌 ρ=−0.418、可见卡差 ρ=−0.349、合法动作数 ρ=+0.058；
    - 对 adversarial：F3 ρ=−0.155、R_H4 ρ=−0.505（越慢反而胜率越高，因慢速身体抗干扰）、可见卡差 ρ=−0.662、K ρ=−0.430、合法动作数 ρ=+0.138；公开信息 minimax 类似（F3 ρ=.035、CA ρ=−.635）。
    找到 62 对“等待更快但真实胜率更低”、8 对“展开更高但更易被干扰”、56 对“可见卡差更高但胜率更低”。因此答案是：都只能作诊断特征，不能替代有限回合胜率；需要保留多指标并按对手模型/终局条件重评。

13. **哪些反例推翻了假设？**
    自动搜索 11/11 类全部找到并保存（`counterexamples.json`），最关键的翻盘：
    1) 模型偏好反向：`draw_engine` F3=.95、R_H4=1.983，`lethal_res` F3=.60、R_H4=3.133；对 adversarial 真实胜率 .047 < .232；具体同起手/同对手手牌 trace 也复现（draw_engine 输、lethal_res 赢）。
    2) 战术完全等价但真实胜率不同：`fragile_spells` 与 `search_engine` 的 F 曲线、K=1、R_H 全等，真实胜率（random .216 vs .366；adv .027 vs .060）不同；
    3) 多抽反而更低：`search+T` F h2=.333→h3=.25；
    4) 废件改善战术：T 1→2 份，h2 从 .333→.5；
    5) 移除强卡反而提高 F：牌组 {starter,fin,destroy,blank×2} 的 F2=.30 < 移除 destroy（N=5→4）后的 .333（解释为牌组规模不固定时的分母效应，警示投入价值必须固定张数）；
    6) HOPT 重复无新增当回合效果（x2=x1=.3）而抽二 x2>.x1；全不同互补胜过同名重复；等价手牌数多根/牌组规模漂移；目标已达成后额外资源 MDP 边际为 0；不同目标排名反转（G1/G2）；破坏 gift 帮对方；对方有补点时单无效价值归 0；相同期望等待变化在不同 H 下顺序翻转。

14. **是否仍依赖人工终场？**
    是，真实卡组部分仍有明确依赖：
    - 斩机：使用 R9 已保存的 14 条路线 DB（手工/前序引擎挖掘），F5=.33755 必须依赖 extra 可用性与牌组中 2 张关键牌；13/14 条可用，1 条因 extra 缺卡判为不可用；无圆武时 F5=0。
    - 耀圣：使用 R10 world 的 173 条路线与 `hana/crystal/pair/full` 等目标（包含人工 `user_end` 类目标），F5 full 为 original .662 / program_r9 .877 / expanded_full .877 / R11 candidate .877 / alt975 .868；our route predicate 忽略了 generic 检索步的逐卡合法性（需额外语义/引擎验证）。
    - 魔女：D 路线显式 4 张手牌 [36458063, 78700060, 7672244, 423585/替代] 及“对方手牌/场面≥1”条件；真实引擎 3 条（核心+两替代激活者）均 L0–L6 通过（5.14s/0.78s/0.72s），但引擎验证的是声明起手 + 标准 opp_hand=5，不是从 40 张合法牌组概率抽 5；概率模型另外在构造的合法 40 张牌组上算 F/R。
    - 自动目标生成目前只对虚拟卡定义做模板枚举（burn/ATK/altwin/对手可发动法术事件），不能自动从真实规则/卡池生成完整终场；“减少人工终场”的集合偏序、G5–G7 与 race 检查给出了方向，但还没实现真实卡池的目标反推。

15. **距离无人工赋分自动组卡还缺什么？**
    - **目标生成**：从真实规则/有限回合终局反推目标集与对手事件集，替代手写 `hana/crystal/full` 终场；目前只有玩具规则模板与手工路线库；
    - **完整真实语义**：弹回/除外/连续效果/计数物/里侧与表侧/时机与连锁/复杂条件仍需补齐（R13 report 已列语义缺口；R14 也未实现 bounce/banish 的去向对比）；
    - **路线与牌组联合搜索**：把真实 40 张牌组的路线概率、费用、卡名 HOPT、场地/额外限制与对手响应纳入优化；当前真实实验是读取历史 route DB + 引擎验证，不是 R14 新搜全卡池；
    - **对手与不完全信息**：MiniDuel 的 adversarial 规则是对已发牌状态的完美信息策略，不是隐藏信息下的稳健最优策略；真实卡组需要对手策略库、无效/手坑/补点与时机建模；
    - **可扩展的精确/采样估计**：40 张牌组的全状态等待 DP 状态数爆炸，本轮耀圣等待用 5000 次固定种子 MC（给出 Wilson CI），需要更好的计数 DP/缓存与误差控制；
    - **多目标决策**：已证实单一战术指标与 true win 弱/反向相关，需保留 F/K/R/等价手牌/真实胜率等不相容指标，用 Pareto/集合偏序而非人为权重合成；并把这套评价接入无强度先验的搜索/优化流程；
    - **工程**：R14 是独立数学实验模块，未恢复 GA、未优化全池搜索；要把路由发现、引擎验证、概率模型、对手评估组成可迭代闭环，还要处理 R13 已暴露的搜索截断/生成顺序/CEGAR 规则泛化。

---

## 二、四个数学模型（代码事实源）

1. **K(D,G)**：`model_hand_size.py::min_hand_size`，枚举手牌多重集并调用精确 DFS oracle，返回最小 h、状态（reachable/proven_unreachable/unknown）与见证；支持 blank 替换与 remove 两种卡贡献。
2. **F(D,G,h)**：`model_reach.py` 分开三类估计：`reach_exists_fraction`（精确存在性枚举，按物理手牌 C(N,h) 加权，不计未来牌序运气）、`reach_mdp_probability`（可见信息策略的精确 MDP，Fraction 概率，随机未来抽牌，不偷看牌序）、`reach_exists_mc`（固定种子采样 + Wilson CI）；另有 `physical_bruteforce` 独立按物理子集暴力校验，与枚举误差 <1e-8。`duel_tactic` 在 MiniDuel 上做同类精确枚举、K、等待 DP。
3. **等价手牌数**：`model_equiv.py`，不假设单调；逐段括号求线性根并同时返回 brackets、根范围、monotonicity、plateau、out_of_range、multiple_roots、deck_size/单位说明；验证了 plateau、多根、越界与不同 N 的漂移。
4. **期望等待**：`model_waiting.py::waiting_exact`，在物理有序前缀上做整数 DP（不靠近似公式），保存首次命中分布、`P(T>k)`、`ever_reachable_within`、`P_T_infinity`、`immediate_reachability_by_k`（含 reachable/unreachable/unknown 质量）、H 敏感性与恒等式校验；对单调的封闭式做了 (N+1)/(M+1)、r(N+1)/(M+1) 精确对照；`waiting_mc.py` 提供固定种子采样与精确值误差报告；`race.py` 用负超几何/竞赛概率做双方非可加性检验。

---

## 三、15 项理论校验（`theory_checks.json`，15/15 通过）

| # | 内容 | 关键结果 |
|---|---|---|
| 1 | 独立单卡启动件超几何 | h=1..4 F=0.375/0.642857/0.821429/0.928571，枚举=公式=暴力，MC 误差记录 |
| 2 | 首中期望 (N+1)/(M+1) | N=8,M=3 精确 2.25；R_H(H=1,2,3,5,8,10)=1/1.625/1.982/2.232/2.25/2.25；恒等式全对 |
| 3 | 第 r 张资源期望 r(N+1)/(M+1) | r=2→3.6、r=3→5.4，P_T_inf=0 |
| 4 | 随机抽二的距离变化 | 前 2.3333，枚举后期望 0.6667，变化 1.6667（非朴素 2） |
| 5 | 检索 vs 抽二 | 单必需牌 1.0 vs .6；两资源 0.0 vs .2 |
| 6 | 1 vs 3 次无效非线性 | 单威胁边际 [2,0,0]；三独立威胁 [2,2,2]；combo [4,0,0]；cost1 [1,0,0] |
| 7 | 对方补点 | 无补点 1 次无效价值 5；有 2 个独立启动时降为 0 |
| 8 | 破坏送墓收益卡 | 破坏 gift 后目标 unreachable、卡差 −1；破坏普通 res reachable、卡差 0 |
| 9 | 抽到废件降低成功 | search+T 的手牌 F(h2)=.3333 > F(h3)=.25（非单调） |
| 10 | 功能相同替代卡 | starter / starter2 / 混合 F 曲线全等，K=1 |
| 11 | 两张单独无用组合 | p1、p2 单独 F2=0，合起来 .0667，交互 +.0667 |
| 12 | 一卡多战术 | h2 双计 0.2000；dual 边际使 union 提高 |
| 13 | 同名 HOPT | hopt_draw x1=x2 3/10；draw2 x2 2/5 > x1 3/10 |
| 14 | 检索对象全上手失效 | {search,T} unreachable，{search,blank} reachable；T 2 份 h2=.5 |
| 15 | 同效果不同时间价值 | burn LP1000 reachable / LP8000 unreachable；negate 价值 4→2 |

补充 effect_value（`effect_value.json`）：
- 固定状态：starter 允许−禁止=1.0；burn LP1000=1.0、LP8000=0.0；starter 与 starter2 同在时 starter delta=0（替代完全覆盖）。
- 牌组投入：starter 换 blank F3 .3→0；换 starter2 不变；换 p1 降至 .15、K 2；复制边际 .2679/.1786/.1071。
- 协同：p1+p2 正交互 +.0667(h2)/+.15(h3)，替代品负交互 −.0667/−.15；配对 MC（seed 7, 3000 样本）交互项 CI 分别 [.0459,.0621]、[−.1227,−.0620]。
- 固定张数重新优化：移除 starter 先补 blank 后 F3=0、K 不可达；在相同 6 张槽位重新枚举得到最佳混合 deck `{fin:1, starter:1, p1:1, p2:1, search_start:1, blank:1}`，F3=0.5。局部效果 1.0 与槽位投入 .3 明确分离。

---

## 四、可枚举虚拟游戏与真实胜率对照

### 4.1 TacticLab（牌效/资源模型）
`vgame_types.py` 声明式卡池（res/fin/fin2/T/starter/starter2/search/draw2/hopt_draw/mill/gy_starter/p1+p2/solo/brick/dual/lock_draw/destroy/burn/gift/red_array…），不含任何强度字段；规则由 `vgame_actions/vgame_rules_low/vgame_effects` 执行，HOPT、自肃、区域、条件、费用、检索/送墓/除外、对手破坏收益都进入状态。Oracle 对“我方有利的内部抽牌结果”做存在性搜索，MDP 对随机牌序做精确期望（Fraction）。

### 4.2 MiniDuel（独立终局）
`duel_cards/state/actions/solver/tactic.py`：双方 4000 LP、起手 3、先手不抽牌、后手回合开始抽 1、每回合最多 1 次攻击、牌组耗尽判负、altwin 特殊胜利、burn 2000、neg 响应无效、starter 特召 big、destroy 破坏送墓收益等；`duel_solver.py` 的 DP 对一切起手分布精确求和，分别评估 random / 贪心公开信息策略（priority 只看 public_view）与 adversarial（对已发完整状态选择最优动作，但不偷看未来抽牌；不是隐藏信息稳健策略，因此已在报告中分开标注）。14 个候选牌组（`duel_decks.py`）全部无强度分，仅规则定义。`duel_metrics.py` 输出 F 曲线、K、等价手牌、R_H、P_T_inf、合法动作数、期望终局可见卡差与三种真实胜率；`duel_analysis.py` 计算 Spearman 与成对误判率并自动提取三类反例（62/8/56 对）。

### 4.3 终局与目标比较 G1–G7（`goal_compare.json`）
- G1 鲜花 / G2 水晶翼 / G3 鲜花+水晶翼+红阵：F3=.4464/.2679/.0357，K=1/1/3，R_H4=2.774/3.321/3.964，可达 h3 手牌集合 15/11/1；G3⊆G1、G3⊆G2 成立，G1/G2 互不包含（11 vs 7 个差异手牌）；边际排名完全反转（G1: starter=.446, starter_fin2=0；G2 相反）。
- G5 本回合致死：lethal_starter F3=.3、K=2；其余被选牌组在该目标下 proven unreachable（F3=0）。
- G6 顶住对方一回合（对手手牌 burn2+big+res）：空场生存 0.0；只有 big 生存 0.0；big+neg 生存 1.0。
- G7 有限回合胜率：lethal_starter H2 胜 .10、H4 胜 .185；spell_high .00→.077；resilient_bodies .00→.109。
- 自动目标生成：由虚拟卡定义枚举出 lethal_damage（burn2、big ATK=3000）、special_victory（altwin）以及对对手可发动法术的 stop_opponent_event（burn2/starter）；已明确这些模板不能覆盖真实复杂终场。
- race 非可加性：90 个配置中 79 个自身改善更优、11 个延阻对方更优、0 平；7 个参数组随 H 顺序翻转；等绝对期望距离变化的例子：N=8,Ms=1,Mo=2,H=2 时自身改善胜率+.192 vs 延阻对方+.0156（期望等待变化 −1.5 vs +1.5）。

---

## 五、自动反例搜索 H（`counterexamples.json`，11/11）

搜索协议：遍历小卡组/手牌多重集/规则组合/物理手牌/trace，以及已有 14 卡组对；每类保存规则、牌组、手牌、顺序/抽牌示例、数学计算、终局结果、动作日志（有则保存）和错误原因。类型与关键结果：

1. **模型偏好但真实胜率更低**：draw_engine(F3=.95,R_H4=1.983,true_win_adv=.047) vs lethal_res(F3=.60,R_H4=3.133,true_win_adv=.232)；同起手/对手 trace：draw_engine opp_win（LP 2000:1000，10 步），lethal_res self_win（LP 2000:0，10 步）。
2. **战术等价但真实胜率不同**：fragile_spells 与 search_engine 的 F 曲线、K=1、R_H 完全相等，但 random 胜率 .216 vs .366，adversarial .027 vs .060；控制项：真正规则相同的 starter/starter2 F/K/真实胜率全等。
3. **更多无效无新增收益**：单威胁 0..3 无效 saved=[0,2,2,2]、边际 [2,0,0]；combo [0,4,4,4]；三独立威胁 [0,2,4,6]。
4. **更多抽牌反而降低成功**：search+T 曲线 h1..4 =.25,.333,.25,0；物理 2 手牌明细：search+blank reachable（witness 仍有动作），search+T unreachable；顺序例 `[search, blank, T, blank]`。
5. **废件改善某些战术**：T 1→2 份，h2 .3333→.5；明细手牌逐项保存。
6. **移除强卡提高指标**：D={starter,fin,destroy,blank×2}（N=5）F2=.30、F3=.30；移除 destroy（N=4）F2=.333、F3=.25；记录为“牌组张数变化的分母反例”，投入价值比较必须固定 N 并用替代基准。
7. **同名重复浪费**：HOPT hand x1=x2=3/10（MDP），非 HOPT draw2 x2=2/5 > x1=3/10；牌组复制扫描显示存在率仍提高（.267→.467→.6→.667）。
8. **全不同胜过重复**：p1+p2 deck F=[0,0,.0667,.15,.2]，p1×2 deck 全 0；见证手牌 `{p1,p2}` reachable、`{p1,p1}` unreachable。
9. **等价手牌数异常**：非单调曲线目标 .3 多根 1.6/2.4；同 F3=.8214 在 N=8 等价 h=3，在 N=40 等价 h=3.5745。
10. **目标已达成时额外资源价值 0**：base field={fin}，MDP 值 1.0；加 starter 后仍 1.0，delta=0。
11. **不同目标排名反转**：G1/G2 的 starter 与 starter_fin2 边际完全反向；附 race H 翻转示例。

---

## 六、真实卡组实验 F（`real_decks.json` / `real_decks.csv`）

状态口径严格分开：**抽象路线库**（只按路线 hand_min/deck_min/extra_min 的集合并验证）、**真实引擎验证**（重放/历史记录）、**搜索未找到**（固定配置无解）、**预算耗尽**（exhausted=True）、**可证不可达**。所有正式牌组 40 主卡组、≤15 额外（R10 original 额外 14 张，合法；其余 15 张）。

### 6.1 斩机（原神.ydk，40 主/14 额外）
- R9 路线库 14 条，筛 extra 后 13 条可用；1 条 `extra_13203964` 因额外缺卡在可用性上判不可达。
- 全部路线 hand_min 都是 `{36521307:1}`：K=1；F(h=1..5)=.075/.1462/.2136/.2773/.33755，与精确超几何完全一致；R_H(H=1/2/3/5/10)=.6624/1.2681/1.8203/2.7773/4.4489，P_T_inf=0。
- 关键卡边际：移除 36521307 使 F5 1→0 且可用路线 13→0；移除 27182739 减 11 条路线但 F5 仍 .33755（剩余路线仍只需圆武）；移除 87804365/17946349/16360142 各减 1 条路线，F5 不变——展示“路线覆盖”与“起手可达率”是不同维度。
- 状态分类：abstract route DB 13/14；保存的 R9 `known_r8_outcomes.verified=13`；R13 row 圆武 plans_found=3 但该配置 engine L1 前置步骤失败（R13 报告），超阶乘/耀圣在本轮 R13 配置 0 方案且搜索正常结束（search_complete_no_plan，非全池不存在证明）；无预算耗尽行。

### 6.2 耀圣（5 个合法牌组）
| 牌组 | any_goal F5 / R_H5 / P_T_inf | full F5 / R_H5 / P_T_inf | hana F5 | crystal F5 | pair F5 |
|---|---|---|---|---|---|
| original | .9361 / .1246 / 0 | .6616 / 1.3356 / .1694 | .9192 | .9077 | .8092 |
| program_r9 | .9210 / .1696 / 0 | .8770 / .2864 / .0020 | .9210 | .9192 | .8910 |
| expanded_full | .8783 / .2550 / 0 | .8770 / .2658 / .0032 | .8783 | .8783 | .8778 |
| r11_candidate | .8783 / .2550 / 0 | .8770 / .2658 / .0032 | .8783 | .8783 | .8778 |
| r11_alt975 | .9015 / .2072 / 0 | .8684 / .3366 / .0150 | .9015 | .9005 | .8834 |

- 等待为 5000 次固定种子（seed 7）随机排列 MC（保存 Wilson 95% CI；例如 original full P_T_inf=.1694 CI [.1593,.1801]）；any/full 使用全部 40 张抽牌（“all_draws”）判断首次命中。
- 目标依赖明显：original 的 any_goal F5 最高（.936），但 full F5 只有 .662 且 P_T_inf=.169；program_r9/expanded_full 的 full F5≈.877；结果与 R11 保存的真实引擎 full 目标验证率方向一致（original 5/12 vs program_r9 10/12 vs expanded_full 11/12；R11 的其它候选如 corrected_consistency 11/12、alt975 类 10/12、program_r9_3rd_102 8/12）。
- 状态分类：R11 保存记录中 budget_exhausted 为 original 6/12、program_r9 2/12、expanded_full 1/12（其它 variants 亦在 JSON）；search_not_found/abstract_only 记录在 `status_classification`；没有宣称任何 full-goal 牌组整体不可达。对 full/pair 的 `static_possible_full_hand=False` 仅说明当手牌=整副牌时 deck_min 牌已不在牌组，并非不存在起手成功手牌。

### 6.3 魔女的一击（R13 verified 4 卡路线）
- 由 R10 original 主卡组构造的合法 40 张牌组（4–6 个特殊槽 + 合法填充；max copies=3）上，路线要求 3 张固定核心 + ≥1 张激活者：
  - original_423585 / sub_3019642 / sub_3376703：F5=5.47106e-05、K=4、R_H5=4.99725、P_T_inf=0，三者曲线完全一致（每张 1 份替代激活者在抽象概率上等价）；
  - three_activators：F5=1.595725e-04、R_H5=4.99269；
  - two_witch_copies：F5=1.079014e-04；
  - no_activator：F5=0、K 不可达、P_T_inf=1（路线缺必需卡）；
  - 参考“最高覆盖”曲线上的等价手牌：original/sub=4.17266，two_witch=4.59233，three_activators=5.0；no_activator 多根/平坦退化。
- 真实引擎（本轮现场重跑，seed 7，replay=True）：
  - core 423585：L0–L6 全 true，初始手 [36458063,78700060,7672244,423585]，576 nodes、5.14s；
  - sub_3019642：L0–L6 全 true，初始手 [36458063,78700060,7672244,3019642]，570 nodes、0.78s；
  - sub_3376703：L0–L6 全 true，初始手 [36458063,78700060,7672244,3376703]，570 nodes、0.72s。
  三条路线都要求对方手牌/场面≥1；引擎按标准 opp_hand=5 验证，抽象概率未乘该条件。
- 桥接说明：真实引擎验证的是声明 4 张起手 + 标准泛用对方手牌；40 张合法牌组的 F/R 是独立计算的路线概率，不是同一引擎抽牌实验。两者分别满足“真实规则可执行”与“随机起手概率”，不能混为一次采样。

### 6.4 状态分类汇总（`real_decks.json.status_classification`）
- **抽象路线库**：斩机 13/14 路线、F5=.33755；耀圣 5 牌组 × 5 目标与等待 MC；魔女 6 变体的精确组合公式。
- **真实引擎验证**：魔女 3/3 L6（本轮 live）；耀圣/R11 保存记录 5/12、10/12、11/12 等；斩机 R9 `verified=13`（保存）+ R13 抽象计划 L1 失败记录。
- **搜索未找到**：R13 固定配置下 87804365 与 13597785 为 0 方案且 exhausted=False（只对该配置/候选池有效，不是全卡池不存在证明）。
- **预算耗尽**：R11 耀圣各 variant 的 budget_exhausted 计数（original 6/12、program 2/12、expanded 1/12 等）；R13 历史 row 36458063 exhausted=True、plans_found=3（本轮 live core exhausted=False）。
- **可证不可达**：斩机 extra_13203964（本牌组额外缺卡）；魔女 no_activator（路线必需激活者缺失，F=0/P_T_inf=1）；虚拟环境中不存在 0 份启动件或明确 unreachable 的小例子。

---

## 七、工程、可视化与可复现

- 16 个测试文件全绿：新增 19 项测试覆盖：15 项理论校验、精确枚举 vs 物理暴力、等待恒等式/非单调、等价手牌多根/平台/越界、negation 饱和、race 翻转、真实路线组合公式与 deck_min 非单调、MiniDuel 起手/终局概率和=1、burn 致死/altwin 特胜/牌组耗尽/neg 响应、oracle/等待、trace 动作日志、效果允许/禁止、目标已达成零边际、规则移除、无强度字段断言。
- 结果文件：`theory_checks.json/csv`、`effect_value.json/csv`、`goal_compare.json`、`duel_suite.json/csv`、`duel_win_rates.json`、`real_decks.json/csv`、`counterexamples.json/csv`、`r14_summary.json`；SVG：`probability_curves.svg`、`waiting_RH_sensitivity.svg`、`negation_values.svg`、`duel_F_curves.svg`、`goal_race_nonadditivity.svg`、`real_F_curves.svg`。
- 所有采样固定 seed（7 等）、保存 samples/seed/elapsed/CI；精确计算使用整数权或 Fraction，避免浮点累计误差；缓存不落大文件，未改 MDPro3 安装，未覆盖历史结果；所有文件按职责拆分 ≤200 行（拆分保持行为；`pytest` 验证 182 通过）。

## 八、未解决问题与诚实边界

- 真实卡组概率目前只基于**显式路线需求**（hand_min/deck_min/extra_min），未把 R10 路线中的 `generic` 检索步骤逐条重新验证，也未覆盖 40 张牌组的手牌/牌组消耗冲突之外的资源时序；R11/R9 的真实引擎记录区分了来源，不能把抽象路线库的数字当引擎实测率。
- 真实卡组的等待 MC 是固定种子 5000 次采样（带 Wilson CI），不是 40 张牌组全状态精确 DP（状态数超过 `waiting_exact` 的 300k 向量阈值时会返回 `too_many_states`）；精确 DP 只在虚拟小牌组上完整做。
- MiniDuel 只建模一个攻击/回合、简化响应连锁、无弹回/除外终点效果、无复数连锁/时点系统；adversarial 是完美信息已发牌策略，不代表隐藏信息下的稳健最优对手；`greedy` 使用公开信息 priority，但仍不是完整游戏 AI。因此只能作为“模型与终局差异”的反例发现环境，不能替代真实对局 AI。
- 破坏/除外费用/GY 已进入部分模型，但**弹回 vs 除外 vs 破坏的完整去向对比尚未实现**，第 7 问的结论是范围受限的。
- 自动目标生成仍局限于玩具卡定义的模板；真实目标（`full` 等）和路线库来自 R10/R11/R13 历史产物，所以第 14 问“仍依赖人工终场”的答案是明确的“是”。
- 无 CEGAR/引擎闭环接入 R14 的真实牌组概率模型；无 GA/全池搜索/完整终局 AI；这些按任务要求保持暂停。
- `r14_results/real_decks.json` 中 `yaosheng` 的等价手牌数按 original 同目标曲线参照，部分 variant 因 F5 超出 original 曲线返回 `out_of_range`，这是模型如实报告不可比，而不是数值错误。

---

## 九、文件索引

- 数学/模型：`common.py`、`hand_combos.py`、`model_hand_size.py`、`model_reach.py`、`model_equiv.py`、`model_waiting.py`、`waiting_mc.py`、`interference.py`、`race.py`
- 虚拟环境：`vgame_types.py`、`vgame_state.py`、`vgame_rules_low.py`、`vgame_effects.py`、`vgame_actions.py`、`vgame_engine.py`
- 理论校验：`theory_checks_a.py`、`theory_checks_a2.py`、`theory_checks_b.py`、`theory_checks_b2.py`、`verify_theory.py`
- MiniDuel：`duel_cards.py`、`duel_decks.py`、`duel_state.py`、`duel_spells.py`、`duel_actions.py`、`duel_solver.py`、`duel_tactic.py`、`duel_trace.py`、`duel_metrics.py`、`duel_analysis.py`
- 目标/反例/牌效：`goal_compare.py`、`goal_metrics.py`、`counterexamples.py`、`counterexamples_search.py`、`counterexamples_duel.py`、`counterexamples_small.py`、`counterexamples_model.py`、`effect_value.py`、`effect_ops.py`
- 真实卡组：`real_math.py`、`real_routes.py`、`real_engine.py`、`real_status.py`、`real_decks.py`、`real_yaosheng.py`
- 总入口：`run_r14.py`；测试：`experiments/circular_v2/tests/test_r14_core.py`、`test_r14_duel.py`
