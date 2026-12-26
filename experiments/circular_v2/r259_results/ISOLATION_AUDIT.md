# ISOLATION_AUDIT — R25.9

- summary: {"n_core_files": 32, "flagged_core_files": [], "runtime_pool_isolation_ok": true, "solver_history_read_count": 0}

## 核心模块扫描

```json
[
 {
  "file": "poolindex.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "universe.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "universe_enablers.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "extra_planner.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "extra_materials.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "tactic_discover.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "discover_target.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "tactic_model.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "tactic_model_util.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "composition_rel.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "composition_effect.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "composition_relations.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "composition.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "counterfactual_set.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "counterfactual_extra.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "joint.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "joint_cf.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "recipes.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "recipes_req.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "recipes_fill.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "recipes_counts.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "handeval.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "build_core.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "build_discover.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "build_select.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "deck_verify.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "poolpatch.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "semcache.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "engine_choose.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "engine_pending.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "engine_play.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 },
 {
  "file": "engine_checks.py",
  "exists": true,
  "suspicious_tokens": [],
  "hardcoded_cids": []
 }
]
```

## 运行时池隔离

```json
{
 "probe_nonpool_card": 89631139,
 "probe_in_pool": false,
 "patched_returned_nonpool": [],
 "patched_query": [],
 "patched_result": [
  14558128,
  80611581,
  23434538
 ],
 "all_in_pool": true,
 "deterministic": true,
 "patched_flag": true
}
```

## 历史结果读取检查

```json
[]
```

## 冻结清单

文件: `r259_results/freeze/manifest.json`；含卡池/语义缓存/模块 SHA256。
