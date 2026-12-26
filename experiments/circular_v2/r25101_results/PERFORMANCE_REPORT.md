# 性能与状态报告（P17）

## 基本指标

```json
{
 "pool": {
  "main": 12278,
  "extra": 2274,
  "total": 14552,
  "proc_groups_seconds": 0.0
 },
 "formal_first_layer": {
  "moves": 1,
  "states": 122,
  "seconds": 0.3,
  "states_per_second": 406.7
 },
 "state_key_ms": 0.0129,
 "r2510_search": {
  "expanded": 470,
  "visited": 7833,
  "seconds": 16.58,
  "stop_reason": "depth",
  "n_routes": 60
 },
 "formal_discover": {
  "expanded": 1940,
  "visited": 19895,
  "seconds": 29.85,
  "stop_reason": "depth",
  "n_routes": 145,
  "first_layer": 122,
  "verified": 9,
  "verification_failures": 3
 },
 "route_optimizer": {
  "candidates": 60,
  "route_successes": 96,
  "verified": 88,
  "seconds": 43.35
 },
 "memory_rss_mb": 416.9,
 "seconds": 0.43
}
```

## 冷/热缓存

- 索引参数（冻结 perf.json，其中 252.36s 已撤回）：`{'cache_file_mb': 28.73, 'cache_load_seconds': 0.297, 'cache_cards': 14552, 'cache_hit_rate': 1.0, 'query_cold_seconds': 0.024, 'query_hot_seconds': 0.0, 'index_full_build_seconds': 252.36, 'index_workers': 10, 'index_n_cids': 14552, 'index_errors': {}, 'sample_extract_seconds_per_card': 0.0613, 'sequential_estimate_seconds': 892.5, 'multiprocess_speedup_est': 3.54, 'rss_mb': 448.4, 'levels': [{'depth': 1, 'children': 16, 'kept': 16, 'visited_total': 17, 'level_seconds': 0.702, 'new_cap_signatures': 15, 'score_max': 12.75}, {'depth': 2, 'children': 10, 'kept': 10, 'visited_total': 27, 'level_s`
- 冷启动重建：`{'log': '_r25101_index_cold.log', 'elapsed_s': 306.13, 'n_cids': 14552, 'errors': 0}`
- 注：上表 `r2510_search` 为 R25.10 冻结记录（已撤回）；修复缓存后冷启动实测 377 展开/9.56s，未缓存冷启动 42 展开/20.62s，见 `R2510_REPRODUCTION.md`。

## 统一状态

`VERIFIED`, `PROVEN_IMPOSSIBLE`, `BUDGET_EXHAUSTED`, `UNSUPPORTED`, `ENGINE_REJECTED`, `NOT_ATTEMPTED`, `UNKNOWN`

## 预算与截断

- 形式搜索：`max_expansions`、`time_limit`、`max_depth`、`per_branch_cap`、`frontier_cap` 均显式记录在结果 JSON 的 `stats.budget`。
- 人工评分/候选截断/签名去重/结果16截断：形式路径已移除；旧 R25.10 保留作对照。
- `PROVEN_IMPOSSIBLE` 仅在 `stats.stop_reason == exhausted` 且有限搜索域完整枚举时给出。
