# 模型 vs 求解器/真实引擎抽样验收（R25.11 P11/P15）

每牌组抽样 20 手（固定种子记录在 engine_acceptance.json），求解预算=200；以下为每牌组结果:

```json
{
 "low_slot_high_expand": {
  "vec": [
   0,
   2,
   3,
   3,
   3,
   3,
   0
  ],
  "slots": 14,
  "n_sampled": 20,
  "solver_expand_count": 19,
  "solver_expand_freq": 0.95,
  "wilson95": [
   0.7638641064874331,
   0.9911187805671267
  ],
  "model_expand_U": 0.9000316262245178,
  "model_expand_L": 0.9000316262245178,
  "engine_routes_checked": 19,
  "engine_ok": 18,
  "engine_ok_rate": 0.9473684210526315,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 12,
   "BUDGET_EXHAUSTED": 5,
   "DEPTH_BOUNDED": 3
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 },
 "high_coverage": {
  "vec": [
   2,
   3,
   3,
   2,
   3,
   3,
   3
  ],
  "slots": 19,
  "n_sampled": 20,
  "solver_expand_count": 19,
  "solver_expand_freq": 0.95,
  "wilson95": [
   0.7638641064874331,
   0.9911187805671267
  ],
  "model_expand_U": 0.9354050159454346,
  "model_expand_L": 0.9354050159454346,
  "engine_routes_checked": 19,
  "engine_ok": 18,
  "engine_ok_rate": 0.9473684210526315,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 4,
   "BUDGET_EXHAUSTED": 16
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 },
 "high_terminal_L": {
  "vec": [
   2,
   1,
   0,
   1,
   2,
   1,
   1
  ],
  "slots": 8,
  "n_sampled": 20,
  "solver_expand_count": 16,
  "solver_expand_freq": 0.8,
  "wilson95": [
   0.5839782779742402,
   0.9193436467288001
  ],
  "model_expand_U": 0.6393113732337952,
  "model_expand_L": 0.6393113732337952,
  "engine_routes_checked": 16,
  "engine_ok": 16,
  "engine_ok_rate": 1.0,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 13,
   "BUDGET_EXHAUSTED": 4,
   "DEPTH_BOUNDED": 3
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 },
 "normal_preserve": {
  "vec": [
   0,
   0,
   0,
   0,
   2,
   3,
   0
  ],
  "slots": 5,
  "n_sampled": 20,
  "solver_expand_count": 10,
  "solver_expand_freq": 0.5,
  "wilson95": [
   0.2992949144298199,
   0.70070508557018
  ],
  "model_expand_U": 0.5066443085670471,
  "model_expand_L": 0.5066443085670471,
  "engine_routes_checked": 10,
  "engine_ok": 10,
  "engine_ok_rate": 1.0,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 20
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 },
 "anti_grave_bounce": {
  "vec": [
   3,
   3,
   3,
   3,
   3,
   0,
   0
  ],
  "slots": 15,
  "n_sampled": 20,
  "solver_expand_count": 18,
  "solver_expand_freq": 0.9,
  "wilson95": [
   0.6989617935882066,
   0.9721341060158467
  ],
  "model_expand_U": 0.919256329536438,
  "model_expand_L": 0.919256329536438,
  "engine_routes_checked": 18,
  "engine_ok": 13,
  "engine_ok_rate": 0.7222222222222222,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 6,
   "BUDGET_EXHAUSTED": 11,
   "DEPTH_BOUNDED": 3
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 },
 "negative_control_zero": {
  "vec": [
   0,
   0,
   0,
   0,
   0,
   0,
   0
  ],
  "slots": 0,
  "n_sampled": 20,
  "solver_expand_count": 0,
  "solver_expand_freq": 0.0,
  "wilson95": [
   -1.1641658116749259e-17,
   0.1611301254949332
  ],
  "model_expand_U": 0.0,
  "model_expand_L": 0.0,
  "engine_routes_checked": 0,
  "engine_ok": 0,
  "engine_ok_rate": null,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 20
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 },
 "random_a": {
  "vec": [
   1,
   3,
   2,
   2,
   1,
   0,
   1
  ],
  "slots": 10,
  "n_sampled": 20,
  "solver_expand_count": 20,
  "solver_expand_freq": 1.0,
  "wilson95": [
   0.8388698745050667,
   0.9999999999999998
  ],
  "model_expand_U": 0.7417797446250916,
  "model_expand_L": 0.7417797446250916,
  "engine_routes_checked": 20,
  "engine_ok": 17,
  "engine_ok_rate": 0.85,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 2,
   "BUDGET_EXHAUSTED": 8,
   "DEPTH_BOUNDED": 10
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 },
 "random_b": {
  "vec": [
   1,
   2,
   2,
   1,
   2,
   0,
   0
  ],
  "slots": 8,
  "n_sampled": 20,
  "solver_expand_count": 12,
  "solver_expand_freq": 0.6,
  "wilson95": [
   0.38657794231520604,
   0.7811960325858073
  ],
  "model_expand_U": 0.6939611434936523,
  "model_expand_L": 0.6939611434936523,
  "engine_routes_checked": 12,
  "engine_ok": 11,
  "engine_ok_rate": 0.9166666666666666,
  "status_counts": {
   "EXHAUSTED_COMPLETE": 8,
   "BUDGET_EXHAUSTED": 5,
   "DEPTH_BOUNDED": 7
  },
  "sample_seed_policy": "sha256(tag|name|j) first 4 bytes"
 }
}
```

总运行秒数=90.57。样本量小于 300 是本轮冻结的成本限制，已如实报告覆盖率。
