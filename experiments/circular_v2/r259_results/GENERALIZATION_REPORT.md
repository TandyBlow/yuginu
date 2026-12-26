# GENERALIZATION_REPORT — R25.9

## 池规模泛化（实验 B）

| pool | size | tactics | pass | starters | pairs |
|---|---|---|---|---|---|
| mixed_50 | 50 | 0 | 0.00 | 0 | 0 |
| mixed_100 | 100 | 8 | 0.67 | 3 | 28 |
| mixed_200 | 200 | 1 | 0.04 | 1 | 0 |
| mixed_500 | 500 | 9 | 0.28 | 4 | 36 |
| mixed_1000 | 1000 | 2 | 0.06 | 2 | 1 |

## 固定目标（实验 C）

- 36458063 (魔女的一击) pool=all verified=0 partners=[]
- 36521307 (斩机 圆武) pool=all verified=2 partners=[42429678, 66102515]
- 9396662 (冰结界的镜魔师) pool=all verified=0 partners=[]
- 38339996 (救援ACE队 脉冲灭火员) pool=all verified=3 partners=[37617348]
- 14531242 (红色独眼巨人) pool=heldout verified=0 partners=[]

## 冻结留出池（实验 E）

- verified=6 failed=6 novelty={"unclassified_unknown": 6}
- freeze: {"pool": "heldout", "pool_file_sha256": "2e610eec232ead3539a4484bdad9e6ebbb178f02123838cbbc1098628e50ab7f", "pool_sha256_field": "5d06233aa2f45da8407519e7c7b74bfd807b263bee7c4c120b10a36d5cda7c49", "seed": 259, "budget": {"max_starts": 16, "max_plans": 6, "max_verify": 12, "time_limit": 60.0, "extra_max_verify": 4}, "frozen_before_discovery": true}

## 消融（P11）

```json
{
 "baseline": {
  "n_tactics": 8,
  "stats": {
   "discover": {
    "pool": "mixed_100",
    "starts": 16,
    "plans_checked": 57,
    "n_candidates": 38,
    "n_skipped_starter": 0,
    "n_tried": 12,
    "n_verified": 8,
    "n_failed": 4,
    "elapsed_s": 18.66
   },
   "extra": [
    {
     "target": 39138610,
     "kind": "link",
     "material_sets": 160,
     "attempts": 0,
     "ok": 0,
     "fail": 0
    },
    {
     "target": 28168628,
     "kind": "link",
     "material_sets": 0,
     "attempts": 0,
     "ok": 0,
     "fail": 0
    },
    {
     "target": 27315304,
     "kind": "synchro",
     "material_sets": 160,
     "attempts": 0,
     "ok": 0,
     "fail": 0
    },
    {
     "target": 27420823,
     "kind": "xyz",
     "material_sets": 0,
     "attempts": 0,
     "ok": 0,
     "fail": 0
    },
    {
     "target": 6840573,
     "kind": "fusion",
     "material_sets": 160,
     "attempts": 4,
     "ok": 0,
     "fail": 4
    }
   ],
   "extra_attempts": 4
  },
  "n_pairs": 28,
  "kind_counts": {
   "D_identity": 7,
   "G_lock_conflict": 10,
   "G_lock_ok": 18
  },
  "n_linked_pairs": 0,
  "n_joint_gain_pairs": 0,
  "n_multi_relation_pairs": 2,
  "verified_composed": 0,
  "composed_by_kind": {}
 },
 "no_extra_connection": {
  "n_tactics": 8,
  "n_extra_tactics": 0,
  "delta_tactics": 0
 },
 "no_identity_reuse": {
  "n_pairs": 28,
  "kind_counts": {
   "D_identity": 2,
   "G_lock_conflict": 10
  },
  "n_linked_pairs": 0,
  "n_joint_gain_pairs": 0,
  "n_multi_relation_pairs": 2
 },
 "no_cost_event_relation": {
  "n_pairs": 28,
  "kind_counts": {
   "D_identity": 7,
   "G_lock_conflict": 10,
   "G_lock_ok": 5
  },
  "n_linked_pairs": 0,
  "n_joint_gain_pairs": 0,
  "n_multi_relation_pairs": 2
 },
 "no_cross_theme": {
  "n_cross_pairs": 23,
  "n_same_pairs": 5,
  "cross_joint_gain": 0,
  "same_joint_gain": 0,
  "note": "disable cross-theme = drop cross pairs from composition"
 },
 "no_backward_planning": {
  "backward_n_verified": 0,
  "backward_enablers": 6,
  "forward_starter_only_n_verified": 0,
  "target": 9396662
 },
 "no_engine_feedback": {
  "static_candidates": 38,
  "engine_verified": 8,
  "engine_failed": 4,
  "note": "without engine verification all candidates would be kept; engine feedback filters/orders them"
 },
 "no_three_component": {
  "triples_found": 0,
  "triples_checked": 56,
  "note": "disabling triple search loses these; if 0 then no triple gain in this pool"
 },
 "no_copy_optimization": {
  "optimized_p_combo": 0.7377,
  "optimized_p_one_card": 0.7418,
  "fixed_one_copy_p_combo": 0.3048,
  "fixed_one_copy_p_one_card": 0.3376,
  "n_evals": 81
 },
 "random_candidates_same_budget": {
  "n_verified": 6,
  "n_failed": 6,
  "stats": {
   "pool": "mixed_100",
   "starts": 16,
   "plans_checked": 51,
   "n_candidates": 38,
   "n_skipped_starter": 0,
   "n_tried": 12,
   "n_verified": 6,
   "n_failed": 6,
   "elapsed_s": 3.15
  },
  "n_joint_gain_pairs": 0,
  "baseline_n_verified": 8
 },
 "elapsed_s": 27.24
}
```

## 结论

- 搜索组件（额外连接、反向规划、cost/事件关系、身份复用、三组件、张数优化、随机对照）的可见差异以上表数字为准；若某消融差异为 0（如三组件），说明当前池未出现该现象，不夸大。
- 目标发现对反向使能器（enabled_by）敏感；禁用后只剩目标单卡出发，验证数变化见 no_backward_planning。
