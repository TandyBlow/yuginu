# TERMINAL_PERFORMANCE_REPORT

数据来源：`terminal_performance.json`（`python -m experiments.circular_v2.r25.perf_r25`，总耗时 168.889 s，包含 100+100 自然手牌与四档预算曲线）；硬件环境为当前 Windows 主机，未做跨机 benchmark。

## 单项耗时/吞吐

| 项目 | 结果 |
|---|---:|
| V2 全池静态扫描 | 13,227 卡 / 15.249 s = 867.4 cards/s |
| 单卡提取抽样（200 卡冷缓存） | 5.352 s，26.762 ms/卡，136/200 有 caps |
| 反向需求（100 手，两卡组） | 1,712.14 ms / 200 手 ≈ 8.56 ms/手 |
| 约束求解（斩机 base resolved，单次） | 90.77 ms（含 DFS 资源/事件/目标） |
| 斩机 9 个反事实完整重算 | 1,358.8 ms |
| R6 引擎逐项样本重跑 | 0.754 s（报告内 elapsed 0.85 s） |
| 单次发现峰值内存（tracemalloc） | 4.02 MB |
| 引擎重放 v2（11 手 original+alternative） | 约 6.6 s（`engine_replay_v2.json`） |
| 目标发现节点吞吐 | 斩机 1,475 nodes/s；耀圣 525 nodes/s（自然 100 手 C mode budget100） |

## 100 个自然手牌（C mode, budget=100）

| 卡组 | n | p_reached | p_terminal>0 | max imp | mean imp | mean co_usable | budget exhausted | duplicates | nodes | s | nodes/s | cache hits/misses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| zhanji | 100 | 0.00 | 0.97 | 6 | 3.30 | 3.79 | 96 | 1,608 | 9,643 | 6.537 | 1,475 | 224,250 / 5 |
| yaosheng | 100 | 0.94 | 0.99 | 7 | 6.35 | 7.04 | 4 | 503 | 6,300 | 12.001 | 525 | 101,726 / 1 |

注意：斩机 budget100 下 96/100 预算耗尽，p_reached=0 不能解释为不可达；耀圣 budget100 已 94% 达到 provider 目标，余下 4 手预算耗尽。

## 预算曲线（`budget_curve`，每档 2 手 × A/B/C + C 顺序稳定性）

| 卡组 | budget | reached/runs | new terminals | engine pieces | duplicates | budget rejections | mean imp | mean co | s | stability same best |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| zhanji | 100 | 0/6 | 4 | 15 | 93 | 6 | 3.333 | 3.667 | 0.413 | 1/2 |
| zhanji | 500 | 2/6 | 4 | 20 | 953 | 4 | 5.500 | 5.833 | 2.776 | 1/2 |
| zhanji | 2000 | 2/6 | 1 | 21 | 4,069 | 4 | 5.500 | 5.833 | 8.631 | 1/2 |
| zhanji | 10000 | 2/6 | 2 | 24 | 23,332 | 4 | 5.833 | 6.167 | 39.706 | 1/2 |
| yaosheng | 100 | 4/6 | 4 | 24 | 9 | 2 | 5.667 | 6.333 | 0.530 | 2/2 |
| yaosheng | 500 | 4/6 | 2 | 28 | 125 | 2 | 6.333 | 7.167 | 1.795 | 2/2 |
| yaosheng | 2000 | 4/6 | 0 | 28 | 1,042 | 2 | 6.333 | 7.167 | 5.734 | 2/2 |
| yaosheng | 10000 | 4/6 | 0 | 28 | 10,012 | 2 | 6.333 | 7.167 | 26.033 | 2/2 |

- 新增 terminal 随预算边际下降；斩机 10000 仍有 2 个新终场但 duplicates 23,332，说明排序/缓存需继续优化；未因“没有新结果”宣称穷尽。
- 顺序敏感性：逆转手牌顺序时斩机稳定性 1/2（有一手 A/C best 板变化，来自贪心 `_pay_gravecost` 按手牌插入顺序选送墓目标/评分顺序）；耀圣 2/2 相同。已在报告保留。
- 资源竞争/时序对比（`competition_vs_plain`）：zhanji yuuwu_single plain 5 → constraints indep6/co6/temp6/opp4/res4；five_card plain6 → 6/6/6/5/5；yaosheng huashi plain4 → 6/6/6/5/5；joint plain7 → 7/7/7/5/5。说明 plain field 计数与共同/时机/事件可实现不是同一数字。

## 对比与优化空间

- R24 基线：`r24_corrected.json` 的 old effective 0.99（yaosheng）vs 具体 terminal 0.86；R24 引擎重放 original 6/11 → alternative 8/11。
- 优化：cap_cache 命中率高（224,250/229k），节点吞吐主要受 `evaluate` 重复遍历 caps 与 `constraints.assess` 影响；建议下一步做 state→caps 增量缓存、按 provider 剪枝、对 `generic_extra_actions` 生成结果去重、以及把 V2 scan 的 25% helper tracing 并行化。当前未实现跨进程缓存与全池并行。
