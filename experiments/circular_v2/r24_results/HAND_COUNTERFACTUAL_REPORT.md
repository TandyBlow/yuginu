# R24 手牌反事实与组合价值报告

实现：`counterfactual.py`（`eval_subset`、`analyze_hand`、`minimal_winning`、`_shapley`、`_marginal`）、`virtual_experiments.py`、`real_hands.py`。

## 1. 定义与干预

对 5 张手牌实体 `{0,1,2,3,4}`（按手牌位置索引，同名不同位置是不同实体）：

- **全 32 子集**：`eval_subset(deck, cards, solver, depth, budget, choice_cap)` 对每个子集构造状态并求解，返回 `{hand, n_cards, nodes, truncated, effective, cap_count, cap_items, g, g_set}`。
- **显式能力谓词 G**（`G_PREDS`）：`started`（有初动）、`field_value`（产生有身板/终端价值的场面）、`two_same_level`（两只同等级怪可叠/同调）、`extra_summon_possible`、`terminal_interaction`（有终端干扰）、`normal_slot_and_field`（有场面且通召名额未用）、`has_usable_hand`、`retained_interaction_ge2`（保留 ≥2 手坑）、`grind_resource`（有坟场/除外后续资源）、`continues_after_cost`（支付代价后仍能执行）。另加 `effective`、`cap_ge1`、`cap_count`。
- **边际贡献** `Δ_i(S) = f(S∪{i}) − f(S)`：对每个谓词与 `cap_count` 在全部不含 i 的子集上计算（`marginals`）。
- **成对交互** `I_ij(S) = Δ_i(S∪{j}) − Δ_i(S)`：对全部不含 i,j 的 S 计算（`interactions`），并保留负值（非单调）计数 `negative_deltas`。
- **最小成功资源集**（`minimal_winning`）：使谓词为真的子集中不含更小子集为真的那些。给出“必要/替代/互补”的可证伪定义：
  - 必要：出现在所有最小成功集中；只对全部成功路线必要时才称“数学必要”（最小集是相对全部 32 子集穷举的，当深度/预算截断时只在该搜索范围内成立）。
  - 替代：存在多个最小成功集且互相不含。
  - 互补（协同）：两个实体单独都不成功，合起来成功（如 E1）。
  - 共同依赖：多个最小集都含同一实体。
  - 条件竞争：两个实体各自能进不同最小集，但在同一路线上不能同时用（由冲突分析补充，见 RESOURCE_CONFLICT_REPORT.md）。
  - 3+ 卡协同：最小集大小 ≥3（如 E2）。
  - 可选资源：出现在某些成功集但不在最小集里（不单独出现在任何最小成功集）。
- **Shapley**：只对显式能力谓词与 `cap_count` 计算（`_shapley` 对 n=5、遍历 2^n 子集，权重 `s!(n−s−1)!/n!`）。没有把 Shapley 泛化到任意主观分数。

## 2. 虚拟实验结果（depth=3、budget=60、choice_cap=1）

| 情景 | 关键能力 | 最小成功集（按手牌位置） | Shapley(cap) | 负边际 |
| --- | --- | --- | --- | --- |
| E1 两卡组合（无 1 卡初动） | started | `[[0,1]]` | `[0.5,0.5,0,0,0]` | 0 |
| E2 三卡组合（两手牌属性条件） | started / terminal_interaction | `[[0,1,2]]`、`[[0,1,3]]`、`[[0,2,3]]`、`[[0,1,4]]`、`[[0,2,4]]`、`[[0,3,4]]` | `[1.2,0.2,0.2,0.2,0.2]` | 0 |
| B1 需先有场怪的补点 | terminal_interaction | `[[0,1],[0,2],[0,3],[0,4]]` | `[0.8,1.05,0.05,0.05,0.05]` | 0 |
| B3 弃 G_DISCARD 补点 | terminal_interaction | `[[0,1]]` | `[1.3,0.55,0.05,0.05,0.05]` | 0 |
| B4 弃 G_DISCARD 魔法 | terminal_interaction | `[[0,1]]` | `[0.8,0.05,0.05,0.05,0.05]` | 0 |
| D4 卡组目标单用版 | terminal_interaction | `[[0]]` | `[1.0,0,0,0,0]` | 0 |
| D5 回手再检索 | terminal_interaction | `[[0,1]]` | `[0.5,0.5,0,0,0]` | 0 |

解读：E2 的 6 个最小集都含实体 0（`E3_A`，需要两手牌不同属性），其余两张来自 `E3_B/E3_C`（属性 1/4）与两张 `D_B`（任意两张作属性条件）组合，且 `E3_B/E3_C` 作为条件被展示后**不消耗**（留在手牌，见测试 `test_hopt_contention_and_reveal_requirement`），所以存在 6 种替代最小集。B3 中 0 号补点弃掉 1 号 `G_DISCARD` 触发其墓地检索得到 1 张终端陷阱，最小集 `[0,1]`；B4 是魔法弃 `G_DISCARD` + 检索。E1 的 0/1 单独都不能启动，合起来 `started`，互补为 1；D5 的 0 把 1 号 `D_B` 返回卡组再检索终端，两个都是必要。

## 3. 真实卡组指定手牌（32 子集全算）

`real_hands.py` 对斩机/耀圣各 4 类指定手牌做 `analyze_hand(depth=2, budget=40, choice_cap=1)`，`all_32_computed=true`；全部 `negative_deltas=0`。摘要（完整见 `real_hands_r24.json`）：

- 斩机 `deterministic_starter`（手牌：斩机方程式、斩机 径武、增殖的G、幽鬼兔、抹杀之指名者）
  - `effective` 最小集：`[[1],[2],[3],[4]]`（四张都可单独启动/保留干扰；0 号方程式不在任何最小集，是可选资源）
  - `started` 最小集：`[[1],[2],[3]]`；`terminal_interaction`：`[[1],[2],[3],[4]]`；`retained_interaction_ge2`：所有两两 `[1,2]…[3,4]` 组合；Shapley(cap) `[0.0, 2.3333, 0.3333, 1.3333, 1.0]`。
- 斩机 `multiple_starters`（方程式、径武、西格玛、G、幽鬼兔）
  - `started` 最小集 `[[1],[2],[3],[4]]`；`two_same_level` 只有 `[1,2]`；`normal_slot_and_field` 只有 `[2]`（西格玛自跳省通召）；Shapley(cap) `[0.0, 2.0833, 2.5833, 0.25, 1.0833]`。
- 斩机 `duplicate_starters`（备份员×2、径武、G、幽鬼兔）
  - `started` 最小集 `[[0],[1],[2],[3],[4]]`；`retained_interaction_ge2` `[[2,3],[2,4],[3,4]]`；注意 0/1 同名复制在最小集层面各自可单独成功、但同场使用受 HOPT/通召限制（冲突分析给出通召竞争/HOPT）。
- 耀圣 `deterministic_starter`（卢西娜、朱诺、G、狱神门、幽鬼兔）
  - `effective` 最小集 `[[0],[3],[4]]`；`field_value` 只有 `[0]`；`extra_summon_possible` 只有 `[0,4]`；Shapley(cap) `[2.7,0.2,0.2,1.2,2.7]`。
- 耀圣 `multiple_starters`（卢西娜、狱神门、蕾吉娜、朱诺、G）
  - `started` 最小集 `[[0],[2,3],[4]]`（蕾吉娜+朱诺两卡组合是 2 卡最小集，3+ 之外出现真正两卡协同）；Shapley(cap) `[2.5,1.0,1.0,0.5,0.0]`。
- 耀圣 `duplicate_starters`（卢西娜×2、朱诺、G、狱神门）：`effective` `[[0],[1],[4]]`，Shapley(cap) `[1.0,1.0,0.0,0.0,1.0]`。

## 4. 与冲突分析的分工与限制

- 反事实回答“哪些子集能达到某能力”，冲突回答“为什么某些组合不能同时实现/如何规避”（例如 `same_card_as_cost_and_retained_resource` 指该卡既要支付代价又要保留为资源）。
- 32 子集枚举用 `choice_cap=1`、depth=2/3、budget=40–60，预算耗尽时 `minimal_winning` 是“当前搜索边界内的最小集”，不是数学证明；求解器把每个子集的截断状态写进 `subsets[mask].truncated`。
- 真实手牌只对 4 类指定手牌做 32 子集；自然 100+100 手牌不做全 32 子集（成本见 HAND_PERFORMANCE_REPORT.md：单副 32 子集约 0.43s，全多重集 9h）。
- 未发现负边际（所有边际 ≥0），但保留并输出负边际的代码路径与计数；未来若出现“多一张卡反而更差”（例如自肃/卡手）会被记录而非丢弃。
