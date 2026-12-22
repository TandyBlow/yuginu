# R7 逐决策诊断表（默认 DFS，300 节点/30 秒）

列: step | legal_action_count(filtered) | correct_rank | visited | pruned | cumulative_nodes | nodes_before_correct_action | failure_reason

| step | legal | rank | visited | pruned | cumulative_nodes | nodes_before | failure_reason |
|---:|---:|---:|---|---|---:|---:|---|
| 0 | 2 | 1 | True | False (None) | 1 | 1 | reached_and_correct_taken |
| 1 | 2 | 1 | True | False (None) | 2 | 1 | reached_and_correct_taken |
| 2 | 2 | 1 | True | False (None) | 3 | 1 | reached_and_correct_taken |
| 3 | 10 | 1 | True | False (None) | 4 | 1 | reached_and_correct_taken |
| 4 | 3 | 1 | True | False (None) | 5 | 1 | reached_and_correct_taken |
| 5 | 4 | 1 | True | False (None) | 6 | 1 | reached_and_correct_taken |
| 6 | 2 | 2 | True | False (None) | 7 | None | correct_action_not_explored_budget |
| 7 | 6 | 4 | False | False (None) | None | None | state_not_reached |
| 8 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 9 | 7 | 1 | False | False (None) | None | None | state_not_reached |
| 10 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 11 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 12 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 13 | 14 | 6 | False | False (None) | None | None | state_not_reached |
| 14 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 15 | 3 | 1 | False | False (None) | None | None | state_not_reached |
| 16 | 3 | 3 | False | False (None) | None | None | state_not_reached |
| 17 | 4 | 1 | False | False (None) | None | None | state_not_reached |
| 18 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 19 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 20 | 3 | 1 | False | False (None) | None | None | state_not_reached |
| 21 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 22 | 7 | 1 | False | False (None) | None | None | state_not_reached |
| 23 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 24 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 25 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 26 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 27 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 28 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 29 | 5 | 1 | False | False (None) | None | None | state_not_reached |
| 30 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 31 | 6 | 6 | False | False (None) | None | None | state_not_reached |
| 32 | 8 | 3 | False | False (None) | None | None | state_not_reached |
| 33 | 4 | 2 | False | False (None) | None | None | state_not_reached |
| 34 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 35 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 36 | 7 | 2 | False | False (None) | None | None | state_not_reached |
| 37 | 3 | 1 | False | False (None) | None | None | state_not_reached |
| 38 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 39 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 40 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 41 | 4 | 1 | False | False (None) | None | None | state_not_reached |
| 42 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 43 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 44 | 7 | 6 | False | False (None) | None | None | state_not_reached |
| 45 | 4 | 2 | False | False (None) | None | None | state_not_reached |
| 46 | 3 | 1 | False | False (None) | None | None | state_not_reached |
| 47 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 48 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 49 | 6 | 1 | False | False (None) | None | None | state_not_reached |
| 50 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 51 | 2 | 2 | False | False (None) | None | None | state_not_reached |
| 52 | 4 | 1 | False | False (None) | None | None | state_not_reached |
| 53 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 54 | 6 | 2 | False | False (None) | None | None | state_not_reached |
| 55 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 56 | 2 | 1 | False | False (None) | None | None | state_not_reached |
| 57 | 3 | 3 | False | False (None) | None | None | state_not_reached |
| 58 | 2 | 2 | False | False (None) | None | None | state_not_reached |
