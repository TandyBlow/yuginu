# DECK_OPTIMIZATION_REPORT —— 40 张全位置优化与冻结验收

## 1. 方法

- 目标函数：由 `tactics_db_refined.json` 非随机战术约束的精确 6 张起手覆盖率（`CoverageEngine` 并集去重），不引入任何人工卡牌强度分、固定起手数/固定 17 张、旧 GA 或神经网络。
- 起点：human（用户原卡组）、程序卡组（R10/R11，仅同体系）、random_legal（固定种子）、spread（尽量分散）、weak（剥离约束引用卡后用池内非引用卡补齐）。
- 搜索：利用约束等价类（hand_min/deck_min 单卡独立，其余按角色归属分桶）枚举类间单卡替换；精确覆盖并行评估；单卡爬山 +top-8 邻域双卡组合；多起点取最优；再以 `branch_bound_from` 做深度 2、节点预算 160 的优先分支定界（admissible coverage union bound 覆盖 hand_min 与 role 约束、叶子剪枝、全局上界=C(40,6)；受节点预算/深度限制，不宣称全局最优）。CP-SAT 未用（环境无 ortools）；概率上界 `coverage_upper_bound_numerator` 已验证≥精确值，用于排序与叶子剪枝。
- 池：`v2_expand_pool` 以 V2 index setcode 扩展主卡合法候选；zhanji=73 张不同卡，yaosheng=43 张不同卡；无随机填充。

## 2. 优化结果

| key | base% | best% | start | pool | tactics | ydk | elapsed_s |
|---|---|---|---|---|---|---|---|
| zhanji_cap3 | 2.869726 | 4.24515 | human+branch_bound | 73 | 2 | experiments\circular_v2\r19_results\decks\zhanji_r19_free.ydk | 6.66 |
| zhanji_cap2 | 2.869726 | 1.27856 | human | 73 | 2 | experiments\circular_v2\r19_results\decks\zhanji_r19_cap2.ydk | 3.02 |
| zhanji_cap1 | 2.869726 | 0.0 | human | 73 | 2 | experiments\circular_v2\r19_results\decks\zhanji_r19_singleton.ydk | 0.16 |
| yaosheng_cap3 | 84.984056 | 93.22386 | r11_candidate+branch_bound | 43 | 12 | experiments\circular_v2\r19_results\decks\yaosheng_r19_free.ydk | 83.48 |
| yaosheng_cap2 | 84.984056 | 60.969888 | human | 43 | 12 | experiments\circular_v2\r19_results\decks\yaosheng_r19_cap2.ydk | 38.83 |
| yaosheng_cap1 | 84.984056 | 0.440186 | human | 43 | 12 | experiments\circular_v2\r19_results\decks\yaosheng_r19_singleton.ydk | 3.84 |

### 起点汇总
| deck | start | best% | evaluated | two_card |
|---|---|---|---|---|
| zhanji_cap3 | human | 4.173167 | 333 | True |
| zhanji_cap3 | random_101 | 0.0 | 48 | False |
| zhanji_cap3 | random_202 | 0.0 | 79 | False |
| zhanji_cap3 | spread | 0.0 | 81 | False |
| zhanji_cap3 | weak | 0.0 | 39 | False |
| zhanji_cap2 | human | 1.27856 | 257 | False |
| zhanji_cap2 | random_101 | 0.0 | 71 | False |
| zhanji_cap2 | random_202 | 0.0 | 59 | False |
| zhanji_cap2 | spread | 0.0 | 81 | False |
| zhanji_cap2 | weak | 0.0 | 31 | False |
| zhanji_cap1 | human | 0.0 | 11 | False |
| zhanji_cap1 | random_101 | 0.0 | 27 | False |
| zhanji_cap1 | random_202 | 0.0 | 46 | False |
| zhanji_cap1 | spread | 0.0 | 47 | False |
| zhanji_cap1 | weak | 0.0 | 47 | False |
| yaosheng_cap3 | human | 92.546725 | 378 | False |
| yaosheng_cap3 | r11_candidate | 92.759471 | 318 | True |
| yaosheng_cap3 | random_101 | 0.0 | 74 | False |
| yaosheng_cap3 | random_202 | 80.30961 | 509 | True |
| yaosheng_cap3 | spread | 70.022718 | 620 | True |
| yaosheng_cap3 | weak | 0.0 | 66 | False |
| yaosheng_cap2 | human | 60.969888 | 131 | False |
| yaosheng_cap2 | r11_candidate | 60.543771 | 231 | False |
| yaosheng_cap2 | random_101 | 0.0 | 77 | False |
| yaosheng_cap2 | random_202 | 52.991366 | 324 | True |
| yaosheng_cap2 | spread | 38.013615 | 572 | False |
| yaosheng_cap2 | weak | 0.0 | 69 | False |
| yaosheng_cap1 | human | 0.440186 | 14 | False |
| yaosheng_cap1 | r11_candidate | 0.440186 | 40 | False |
| yaosheng_cap1 | random_101 | 0.440186 | 120 | False |
| yaosheng_cap1 | random_202 | 0.440186 | 50 | False |
| yaosheng_cap1 | spread | 0.440186 | 89 | False |
| yaosheng_cap1 | weak | 0.440186 | 114 | False |

- zhanji 自由 cap3 从 2.87% 提升到 4.24515%；cap2 因 deck_min 需要同名 2 张，最优下降；cap1 需要 2 张同名，覆盖率为 0。
- yaosheng 自由 cap3 从 84.98% 提升到 93.22386%（r11_candidate 起点）；cap2=60.969888%，cap1=0.440186%。cap1 池有 40 张不同卡，输出 singleton YDK（非随机填充）；覆盖率低说明单张同名限制与战术多次同名需求冲突。

### 分支定界
| deck | status | evaluated | nodes/visited | pruned_leaf | best% | sec |
|---|---|---|---|---|---|---|
| zhanji_cap3 | BUDGET_EXHAUSTED | 160 | 160/578 | 213 | 4.24515 | 2.62 |
| zhanji_cap2 | BUDGET_EXHAUSTED | 160 | 160/349 | 147 | 1.27856 | 1.41 |
| zhanji_cap1 | EXHAUSTED_WITHIN_DEPTH | 37 | 37/57 | 20 | 0.0 | 0.05 |
| yaosheng_cap3 | BUDGET_EXHAUSTED | 160 | 160/1202 | 0 | 93.22386 | 47.45 |
| yaosheng_cap2 | EXHAUSTED_WITHIN_DEPTH | 105 | 105/105 | 0 | 60.969888 | 24.1 |
| yaosheng_cap1 | EXHAUSTED_WITHIN_DEPTH | 94 | 94/94 | 0 | 0.440186 | 1.76 |
- 未强制保留狱神卡；优化仅按覆盖率选择，最终牌表由结果生成。

### 产出卡组（`experiments/circular_v2/r19_results/decks/`）

- `experiments\circular_v2\r19_results\decks\zhanji_r19_free.ydk`：16360142x3(斩机 减武), 20455229x3(防火防守者), 30118811x3(备份员@火灵天星), 36521307x3(斩机 圆武), 79015062x3(相连相系-协“艾”-), 86605184x3(防火守护者), 3723262x2(男巫@火灵天星), 71278040x2(并行超限龙) 等 24 种。
- `experiments\circular_v2\r19_results\decks\zhanji_r19_cap2.ydk`：94145021x2(小丑与锁鸟), 36521307x2(斩机 圆武), 16360142x2(斩机 减武), 3723262x2(男巫@火灵天星), 20455229x2(防火防守者), 86605184x2(防火守护者), 30118811x2(备份员@火灵天星), 79015062x2(相连相系-协“艾”-) 等 29 种。
- `experiments\circular_v2\r19_results\decks\zhanji_r19_singleton.ydk`：94145021x1(小丑与锁鸟), 17946349x1(斩机 径武), 36521307x1(斩机 圆武), 27182739x1(斩机 西格马), 16360142x1(斩机 减武), 87804365x1(斩机超阶乘), 14025912x1(斩机方程式), 57160136x1(电脑网挖矿) 等 40 种。
- `experiments\circular_v2\r19_results\decks\yaosheng_r19_free.ydk`：10266279x3(狱神影精-朱诺白化精), 12375297x3(耀圣诗之狱神精), 13597785x3(耀圣之花诗 卢西娜), 42141493x3(欢聚友伴·茸茸长尾山雀), 56651978x3(耀圣之风诗 蕾吉娜), 59581480x3(耀圣之波诗 狄娜), 64491754x3(耀圣之诗～回乡之平行体～), 70088809x3(调和之天救龙) 等 17 种。
- `experiments\circular_v2\r19_results\decks\yaosheng_r19_cap2.ydk`：13597785x2(耀圣之花诗 卢西娜), 59581480x2(耀圣之波诗 狄娜), 56651978x2(耀圣之风诗 蕾吉娜), 12375297x2(耀圣诗之狱神精), 10266279x2(狱神影精-朱诺白化精), 64491754x2(耀圣之诗～回乡之平行体～), 97556336x2(无垢者 米底乌斯), 70488851x2(混绝狱神 比托利姆) 等 26 种。
- `experiments\circular_v2\r19_results\decks\yaosheng_r19_singleton.ydk`：13597785x1(耀圣之花诗 卢西娜), 59581480x1(耀圣之波诗 狄娜), 85976588x1(耀圣之月诗 福尔图娜), 56651978x1(耀圣之风诗 蕾吉娜), 12375297x1(耀圣诗之狱神精), 10266279x1(狱神影精-朱诺白化精), 64491754x1(耀圣之诗～回乡之平行体～), 24092792x1(耀圣之诗～狂奏之狂想曲～) 等 40 种。

## 3. V_i(k) 贡献表

| deck | total_numerator | cards | all_partition |
|---|---|---|---|
| zhanji | 162945 | 24 | True |
| yaosheng | 3578286 | 17 | True |

- 定义：V_i(k)=胜利手牌中恰含 k 张卡 i 的组合数 / C(40,6)；对每张卡 Σ_k V_i(k)=总覆盖分子（已逐卡验证 partition）。完整表见 `v_table.json`。

## 4. 冻结独立验收

- 冻结：`acceptance_frozen_manifest.json`；样本种子 5001..5100，每牌组 100 个成对随机起手，预算 400/5.0s；优化器未消费验收种子。
| profile | variant | n | wins | rate | ci95 | budget_exhausted | mean_sec |
|---|---|---|---|---|---|---|---|
| zhanji | base | 100 | 0 | 0.0 | [0.0, 0.036995] | 100 | 5.024 |
| zhanji | free | 100 | 0 | 0.0 | [0.0, 0.036995] | 100 | 5.024 |
| zhanji | cap2 | 100 | 0 | 0.0 | [0.0, 0.036995] | 100 | 5.023 |
| zhanji | singleton | 100 | 0 | 0.0 | [0.0, 0.036995] | 100 | 5.026 |
| yaosheng | base | 100 | 8 | 0.08 | [0.041093, 0.149983] | 90 | 4.843 |
| yaosheng | free | 100 | 17 | 0.17 | [0.108935, 0.255482] | 83 | 4.755 |
| yaosheng | cap2 | 100 | 16 | 0.16 | [0.100952, 0.244204] | 83 | 4.745 |
| yaosheng | singleton | 100 | 4 | 0.04 | [0.015663, 0.098372] | 92 | 4.871 |

- zhanji free_minus_base: delta=0.0 CI=[-0.036995, 0.036995] a_only=0 b_only=0 n=100
- zhanji cap2_minus_base: delta=0.0 CI=[-0.036995, 0.036995] a_only=0 b_only=0 n=100
- zhanji singleton_minus_base: delta=0.0 CI=[-0.036995, 0.036995] a_only=0 b_only=0 n=100
- yaosheng free_minus_base: delta=0.09 CI=[-0.002879, 0.18392] a_only=17 b_only=8 n=100
- yaosheng cap2_minus_base: delta=0.08 CI=[-0.011566, 0.172758] a_only=15 b_only=7 n=100
- yaosheng singleton_minus_base: delta=-0.04 CI=[-0.114094, 0.03015] a_only=4 b_only=8 n=100
- 注意：随机起手实际搜索 0 胜/预算耗尽时，95% CI 上界仍宽；覆盖率是模型上界，不等于真实胜率。

## 5. 真实合法干扰实验

- 案例 D1_A_zhanji_vs_yaosheng_seed7；干扰牌 14558127（灰流丽），策略：对手首个合法连锁发动。
- 干扰发动：[{'step': 20, 'prompt': 'SELECT_CHAIN', 'label': 'chain:0:c14558127:d0:2:0'}]；路线在 {'at': 23, 'reason': 'no match for position:1', 'legal': ['no_chain']} 分叉。
| budget | win_after_ash | status | replan_sec | fixed_route_win |
|---|---|---|---|---|
| 120 | False | BUDGET_EXHAUSTED | 3.007 | False |
| 400 | False | BUDGET_EXHAUSTED | 5.007 | False |
| 1200 | False | BUDGET_EXHAUSTED | 10.018 | False |
- 负结果：无干扰路线必胜；真实灰流丽连锁后固定路线失败；分叉点重规划在 120/400/1200 预算均预算耗尽，未证明不可赢。不以人工权重把干扰计入优化目标；Pareto 表给出计算预算-结果权衡。

## 6. 局限

- 精确覆盖率基于提取的固定路线约束，是可达起手集合的下界/上界模型，不是完整游戏胜率；D2 子集实验中全量重规划发现更弱条件路线，说明当前约束覆盖不全。
- 优化为单卡/邻域双卡/多起点 + 深度 2 节点预算 160 的优先分支定界；未运行 CP-SAT（环境无 ortools），分支定界不保证全局最优。
- 卡池扩展仅按 V2 setcode；未系统检查禁限卡合法性；输出 YDK 同名 cap 由优化器强制。
- 实际随机起手搜索受预算限制，验收统计多为预算耗尽未知。

