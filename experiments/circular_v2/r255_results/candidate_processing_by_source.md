# R25.5 候选处理统计（按来源）

数据源：`experiments/circular_v2/r255_results/pool_validation_{50,100,200}.json` 的 `by_source` / `total`。

## pool 50 (candidate_total=529, raw=563, sampling=complete_semantic_supported_coverage)

| source | deduped | semantic_supported | semantic_unsupported | compilable_resource_req | plan_attempted | plan_generating | plan_failed | engine_attempted | engine_executed | engine_verified | counterfactual_confirmed | engine_failed | not_attempted | budget_exhausted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| grave_dump | 52 | 52 | 0 | 52 | 52 | 14 | 38 | 14 | 0 | 11 | 2 | 3 | 0 | 0 |
| hand_cost | 3 | 3 | 0 | 3 | 3 | 1 | 2 | 1 | 1 | 0 | 0 | 1 | 0 | 0 |
| multi_step_resource_conversion | 200 | 86 | 114 | 86 | 86 | 23 | 63 | 11 | 0 | 2 | 1 | 9 | 0 | 12 |
| revive | 38 | 38 | 0 | 38 | 38 | 7 | 31 | 7 | 0 | 4 | 0 | 3 | 0 | 0 |
| search | 22 | 22 | 0 | 22 | 22 | 14 | 8 | 14 | 0 | 10 | 7 | 4 | 0 | 0 |
| set_place_field | 12 | 12 | 0 | 12 | 12 | 8 | 4 | 8 | 0 | 8 | 8 | 0 | 0 | 0 |
| special_summon | 167 | 128 | 39 | 128 | 128 | 44 | 84 | 17 | 0 | 13 | 3 | 4 | 0 | 27 |
| triggered_effect_relation | 35 | 35 | 0 | 35 | 35 | 8 | 27 | 8 | 0 | 8 | 4 | 0 | 0 | 0 |
| TOTAL | 529 | 376 | 153 | 376 | 376 | 119 | 257 | 80 | 1 | 56 | 25 | 24 | 0 | 39 |

## pool 100 (candidate_total=1057, raw=1135, sampling=stratified_by_source_n=10)

| source | deduped | semantic_supported | semantic_unsupported | compilable_resource_req | plan_attempted | plan_generating | plan_failed | engine_attempted | engine_executed | engine_verified | counterfactual_confirmed | engine_failed | not_attempted | budget_exhausted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| extra_material | 10 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| grave_dump | 164 | 164 | 0 | 164 | 10 | 2 | 8 | 2 | 0 | 1 | 1 | 1 | 154 | 0 |
| hand_cost | 6 | 6 | 0 | 6 | 6 | 2 | 4 | 2 | 1 | 1 | 1 | 1 | 0 | 0 |
| identity_reveal | 23 | 23 | 0 | 23 | 10 | 1 | 9 | 1 | 0 | 1 | 1 | 0 | 13 | 0 |
| multi_step_resource_conversion | 200 | 74 | 126 | 74 | 10 | 1 | 9 | 1 | 0 | 1 | 1 | 0 | 64 | 0 |
| revive | 113 | 95 | 18 | 95 | 10 | 4 | 6 | 4 | 1 | 1 | 0 | 3 | 85 | 0 |
| search | 51 | 51 | 0 | 51 | 10 | 7 | 3 | 7 | 1 | 4 | 4 | 3 | 41 | 0 |
| set_place_field | 20 | 20 | 0 | 20 | 10 | 7 | 3 | 7 | 0 | 7 | 6 | 0 | 10 | 0 |
| special_summon | 380 | 317 | 63 | 317 | 10 | 2 | 8 | 2 | 0 | 1 | 0 | 1 | 307 | 0 |
| triggered_effect_relation | 90 | 90 | 0 | 90 | 10 | 1 | 9 | 1 | 0 | 1 | 1 | 0 | 80 | 0 |
| TOTAL | 1057 | 840 | 217 | 840 | 86 | 27 | 59 | 27 | 3 | 18 | 15 | 9 | 754 | 0 |

## pool 200 (candidate_total=3916, raw=4108, sampling=stratified_by_source_n=10)

| source | deduped | semantic_supported | semantic_unsupported | compilable_resource_req | plan_attempted | plan_generating | plan_failed | engine_attempted | engine_executed | engine_verified | counterfactual_confirmed | engine_failed | not_attempted | budget_exhausted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| extra_material | 31 | 0 | 31 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| grave_dump | 885 | 882 | 3 | 882 | 10 | 6 | 4 | 6 | 0 | 3 | 3 | 3 | 872 | 0 |
| hand_cost | 93 | 93 | 0 | 93 | 10 | 1 | 9 | 1 | 1 | 0 | 0 | 1 | 83 | 0 |
| identity_reveal | 251 | 251 | 0 | 251 | 10 | 4 | 6 | 4 | 1 | 1 | 1 | 3 | 241 | 0 |
| multi_step_resource_conversion | 200 | 70 | 130 | 70 | 10 | 10 | 0 | 10 | 0 | 10 | 2 | 0 | 60 | 0 |
| other_relation | 18 | 18 | 0 | 18 | 10 | 3 | 7 | 3 | 1 | 2 | 1 | 1 | 8 | 0 |
| revive | 354 | 320 | 34 | 320 | 10 | 1 | 9 | 1 | 0 | 1 | 1 | 0 | 310 | 0 |
| search | 204 | 204 | 0 | 204 | 10 | 4 | 6 | 4 | 0 | 3 | 2 | 1 | 194 | 0 |
| set_place_field | 163 | 47 | 116 | 47 | 10 | 4 | 6 | 4 | 0 | 4 | 1 | 0 | 37 | 0 |
| special_summon | 1228 | 1108 | 120 | 1108 | 10 | 2 | 8 | 2 | 0 | 2 | 2 | 0 | 1098 | 0 |
| triggered_effect_relation | 489 | 416 | 73 | 416 | 10 | 4 | 6 | 4 | 0 | 4 | 2 | 0 | 406 | 0 |
| TOTAL | 3916 | 3409 | 507 | 3409 | 100 | 39 | 61 | 39 | 3 | 30 | 15 | 9 | 3309 | 0 |
