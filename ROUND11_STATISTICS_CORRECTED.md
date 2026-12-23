# R11 压制统计修正（同一样本口径）

原始结果保留在 `experiments/circular_v2/r11_results/suppression/suppression.json`，未修改。
旧口径把 A 的 n=11 比率（或下界）减去 B 的 n=可重放 比率，分母不同（如 9/11 - 6/9），且把未验证样本计入了 B 的样本。

## yaosheng_hana

总数 n=11，A 已知执行成功 9，A 未知 2；A 成功率（全样本界）[0.818182, 1.0]。
A 结局分布：`{"verified_exec_success": 9, "search_incomplete": 2}`

| budget | n_paired | n_unknown | A成功 | B成功 | 配对压制率(A-B) | 全样本下界 | 全样本上界 | B结局 |
|---|---|---|---|---|---|---|---|---|
| 0 | 9 | 2 | 9 | 9 | 0.0 | -0.181818 | 0.181818 | no_replay_record:2,verified_same_plan:9 |
| 1 | 9 | 2 | 9 | 7 | 0.222222 | 0.0 | 0.363636 | interrupted_with_interference:2,no_replay_record:2,verified_same_plan:7 |
| 2 | 9 | 2 | 9 | 6 | 0.333333 | 0.090909 | 0.454545 | interrupted_with_interference:3,no_replay_record:2,verified_same_plan:6 |
| 3 | 9 | 2 | 9 | 6 | 0.333333 | 0.090909 | 0.454545 | interrupted_with_interference:3,no_replay_record:2,verified_same_plan:6 |

同一样本内无干扰且原计划成功的样本数：b0=9, b1=0, b2=0, b3=0；观察到策略干扰的样本数：b0=0, b1=9, b2=9, b3=9。

## math_laplace

总数 n=11，A 已知执行成功 5，A 未知 6；A 成功率（全样本界）[0.454545, 1.0]。
A 结局分布：`{"verified_exec_success": 5, "semantic_or_model_failure": 2, "search_incomplete": 4}`

| budget | n_paired | n_unknown | A成功 | B成功 | 配对压制率(A-B) | 全样本下界 | 全样本上界 | B结局 |
|---|---|---|---|---|---|---|---|---|
| 0 | 5 | 6 | 5 | 5 | 0.0 | -0.545455 | 0.545455 | no_replay_record:6,verified_same_plan:5 |
| 1 | 5 | 6 | 5 | 5 | 0.0 | -0.545455 | 0.545455 | no_replay_record:6,verified_same_plan:5 |
| 2 | 5 | 6 | 5 | 4 | 0.2 | -0.454545 | 0.636364 | interrupted_with_interference:1,no_replay_record:6,verified_same_plan:4 |
| 3 | 5 | 6 | 5 | 4 | 0.2 | -0.454545 | 0.636364 | interrupted_with_interference:1,no_replay_record:6,verified_same_plan:4 |

同一样本内无干扰且原计划成功的样本数：b0=5, b1=0, b2=0, b3=0；观察到策略干扰的样本数：b0=0, b1=5, b2=5, b3=5。

## 修正后结论

- 瑶圣-花（yaosheng_hana）budget=2：配对 9 个样本中 A 9 成功、B 6 成功，配对压制率 3/9=0.3333；全样本上下界 [0.0909, 0.4545]（2 个未知样本）。
- 数学 Laplace（math_laplace）budget=2：配对 5 个样本中 A 5 成功、B 4 成功，配对压制率 1/5=0.2000；全样本上下界 [-0.4545, 0.6364]（6 个未知样本）。
- 历史文件中把未验证样本当作 B 的分母/未做配对产生的数值不可用于结论；未知统一保留为未知并给出保守上下界。
