# 性能与消融（R25.10.2 P13）

- 预算: `{"growth_expansions": 400, "time_limit": 12.0, "ablation_expansions": 400}`
- 稳定性(重复运行): `{"same_tags": true, "same_units": true, "same_n_states": true}`

## 1-5 张有效牌手牌增长

| 有效牌数 | 手牌 | 状态 | 扩展 | 访问 | 去重 | 支配剪枝 | 求解s | 墙钟s | 峰值KB | 终场路线 | 标签数 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | [98567237, 32864, 487395, 549481, 732302] | DEPTH_BOUNDED | 46 | 92 | 49 | 0 | 0.33 | 26.804 | 54268.8 | 3 | 5 |
| 2 | [98567237, 96576187, 32864, 487395, 549481] | BUDGET_EXHAUSTED | 400 | 914 | 752 | 0 | 4.26 | 31.567 | 69973.0 | 3 | 5 |
| 3 | [98567237, 96576187, 97651498, 32864, 487395] | BUDGET_EXHAUSTED | 400 | 1266 | 751 | 0 | 5.34 | 32.954 | 74403.7 | 3 | 5 |
| 4 | [98567237, 96576187, 97651498, 60764609, 32864] | BUDGET_EXHAUSTED | 400 | 1417 | 1033 | 0 | 6.22 | 7.912 | 23670.5 | 3 | 5 |
| 5 | [98567237, 96576187, 97651498, 60764609, 19000848] | BUDGET_EXHAUSTED | 400 | 1511 | 1250 | 0 | 7.02 | 33.904 | 77552.1 | 3 | 7 |

## 独立开关消融

| 配置 | 状态 | 扩展 | 访问 | 去重 | 支配剪枝 | 求解s | 墙钟s | 路线 | 标签 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|
| ab_abstract_only | BUDGET_EXHAUSTED | 400 | 1266 | 751 | 0 | 4.47 | 4.86 | 0 | [] |  |
| ab_base | BUDGET_EXHAUSTED | 400 | 1266 | 751 | 0 | 5.14 | 32.916 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_base_repeat | BUDGET_EXHAUSTED | 400 | 1266 | 751 | 0 | 2.99 | 3.439 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_budget_100 | BUDGET_EXHAUSTED | 100 | 301 | 140 | 0 | 0.98 | 1.186 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_budget_200 | BUDGET_EXHAUSTED | 200 | 623 | 336 | 0 | 2.42 | 2.91 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_continue_past_original_depth | BUDGET_EXHAUSTED | 400 | 1266 | 751 | 0 | 3.22 | 18.449 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_no_alt_search | DEPTH_BOUNDED | 400 | 955 | 785 | 0 | 5.01 | 6.451 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_no_dominance | BUDGET_EXHAUSTED | 400 | 1266 | 751 | 0 | 4.09 | 30.147 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_no_material_reselect | BUDGET_EXHAUSTED | 400 | 1266 | 751 | 0 | 4.88 | 5.5 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_no_merge | BUDGET_EXHAUSTED | 344 | 1567 | 0 | 0 | 12.01 | 12.589 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |
| ab_prefix_first_step | BUDGET_EXHAUSTED | 400 | 1291 | 675 | 0 | 3.73 | 4.201 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] | prefix=1290 |
| ab_stop_at_original_depth | DEPTH_BOUNDED | 400 | 1266 | 751 | 0 | 3.21 | 18.833 | 3 | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |  |

## 引擎与缓存

- 抽象+引擎验证: `{"route_id": "r25102-a90e82f9e1d3", "executed": true, "checks_all": true, "zones_match_model": true, "seconds": 0.103, "prompts_or_trace_steps": 37, "prompts_per_second": 359.2}`
- 真实引擎贪心 rollout: `{"ok": true, "prompts": 200, "actions": [], "zones": {"hand": [32864, 487395], "mzone": [46640168], "szone": [], "grave": [96576187, 97651498, 97651498], "removed": [98567237], "extra": [2463794, 49867899, 28143384, 46640168]}, "seconds": 0.02, "core_errors": []}`
- 跨手牌静态能力缓存: `{"seconds": 5.381, "static_cache_hits": 13540, "static_cache_misses": 0, "entries": 16, "safe": "card capability/actions are count-independent"}`
- 未接入开关说明: `{"disable_demand_propagation": "full-hand solver has no backward demand propagation; P7 demand is an external query over extra/grave, not a search switch", "real_engine_direct_search": "measured engine verification + greedy real-engine rollout; exhaustive real-engine branching search not implemented here"}`

## 备注

- 纯抽象求解不调用引擎；引擎验证成本按单路线 replay 计。
- 求解s 取 `stats.seconds`；墙钟s 含 `tracemalloc` 跟踪开销，用于内存峰值测量。
- 消融只用于定位开销，不将任何人工经验写入正式求解。
