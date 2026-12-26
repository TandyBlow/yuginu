# R25.10 冷启动复现报告

## 结论

R25.10 原始冻结产物已保留；原数字不能全部原样复现，原因与修正如下。

## 冷启动
- 删除 `r2510_results/cache/sem_full.json` 与 `r2510/__pycache__` 后重建 V2 索引：
  - `{'log': '_r25101_index_cold.log', 'elapsed_s': 306.13, 'n_cids': 14552, 'errors': 0}`
- 原始结果备份：`_out/r2510_frozen_backup/`；复现输出：`r25101_results/repro_uncached/` 与 `repro_fixed/`。

## 关键文件对比

| 文件 | 冻结 vs 未缓存 | 冻结 vs 修复后 |
|---|---|---|
| `discover_98567237.json` | False | False |
| `verified_routes.json` | False | False |
| `freeze.json` | False | False |
| `growth.json` | False | False |
| `perf.json` | False | False |
| `generality.json` | False | False |
| `analysis.json` | False | False |
| `necessity.json` | False | False |
| `interference.json` | False | True |
| `experiments.json` | False | False |

## discover 数字

| 运行 | expanded | visited | stop | seconds | routes |
|---|---|---|---|---|---|
| frozen | 470 | 7833 | depth | 16.58 | 60 |
| uncached | 42 | 59 | time_budget | 20.62 | 33 |
| fixed | 377 | 3961 | depth | 9.56 | 60 |

## 修复的代码问题（性能/结构，不改默认语义）

- r2510/extra_link.py: lru_cache on _setname_codes, _name_to_cids, parse_link_desc; lazy import DESC_ATTR/DESC_RACE breaks cycle
- r2510/extra.py: lru_cache on summon_blocked
- r2510/extra_rules.py: lru_cache on _desc_link_req
- r2510/search.py: removed duplicate identical make_state
- r2510/forward_move_ops.py: discard_choice_cap opt (default 6, unchanged; formal sets unlimited)

## 撤回的不可复现数字

- R25.10 discover expanded=470 visited=7833 seconds=16.58
- R25.10 discover 60 routes/verified 10 overall (fixed run: 60 routes, 15 verified after 3 growth rounds)
- R25.10 growth 1 round/budget_exhausted (fixed run: 3 rounds/depth)
- R25.10 index_full_build_seconds=252.36 (cold remeasure 306.13)

## 说明

- uncached cold run: 42 expansions in 20.62s, time_budget stop, different route set; root cause parse_link_desc/_name_to_cids full-table sqlite read per expansion
- fixed cold run: 377 expansions in 9.56s, top-3 routes identical (2ff7/5a0b/f78d), 8/10 frozen verified ids reproduced; remaining differences from time-budgeted growth and extra-cache source hash
- original frozen artifacts restored from backup; reproduction outputs kept under r25101_results/repro_uncached and repro_fixed

原始 `r2510_results` 文件已从备份用 `cp` 还原（未使用 `git checkout`），冻结哈希仍为 `916e1338...`。
