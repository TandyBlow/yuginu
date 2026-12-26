# PERFORMANCE_REPORT — R25.9

## 实测数据

```json
{
 "pool_index": {
  "mixed_50": {
   "load_s": 0.23,
   "n_cards": 50,
   "sem_cache_bytes": 227887
  },
  "mixed_100": {
   "load_s": 0.01,
   "n_cards": 100,
   "sem_cache_bytes": 451701
  },
  "mixed_200": {
   "load_s": 0.77,
   "n_cards": 200,
   "sem_cache_bytes": 1004307
  },
  "mixed_500": {
   "load_s": 1.57,
   "n_cards": 500,
   "sem_cache_bytes": 2718410
  },
  "mixed_1000": {
   "load_s": 2.88,
   "n_cards": 1000,
   "sem_cache_bytes": 4580564
  }
 },
 "discovery": {
  "mixed_50": {
   "elapsed_s": 13.34,
   "n_verified": 0,
   "n_tried": 3,
   "n_failed": 3,
   "plans_checked": 3,
   "engine_verifications_per_s": 0.24,
   "first_verified_proxy_s": 12.52
  },
  "mixed_100": {
   "elapsed_s": 17.7,
   "n_verified": 8,
   "n_tried": 12,
   "n_failed": 4,
   "plans_checked": 43,
   "engine_verifications_per_s": 0.72,
   "first_verified_proxy_s": 2.08
  },
  "mixed_200": {
   "elapsed_s": 35.17,
   "n_verified": 1,
   "n_tried": 28,
   "n_failed": 27,
   "plans_checked": 52,
   "engine_verifications_per_s": 0.84,
   "first_verified_proxy_s": 33.44
  },
  "mixed_500": {
   "elapsed_s": 57.72,
   "n_verified": 9,
   "n_tried": 32,
   "n_failed": 23,
   "plans_checked": 78,
   "engine_verifications_per_s": 0.58,
   "first_verified_proxy_s": 6.09
  },
  "mixed_1000": {
   "elapsed_s": 34.49,
   "n_verified": 2,
   "n_tried": 32,
   "n_failed": 30,
   "plans_checked": 54,
   "engine_verifications_per_s": 1.04,
   "first_verified_proxy_s": 15.38
  }
 },
 "depth": {
  "1": {
   "starter": 18595008,
   "plans": 0,
   "expanded": 2,
   "s": 0.0,
   "result_keys": [
    "expanded",
    "start",
    "universe_size"
   ]
  },
  "2": {
   "starter": 18595008,
   "plans": 3,
   "expanded": 7,
   "s": 0.0,
   "result_keys": [
    "expanded",
    "start",
    "universe_size"
   ]
  },
  "3": {
   "starter": 18595008,
   "plans": 8,
   "expanded": 13,
   "s": 0.0,
   "result_keys": [
    "expanded",
    "start",
    "universe_size"
   ]
  },
  "4": {
   "starter": 18595008,
   "plans": 10,
   "expanded": 14,
   "s": 0.0,
   "result_keys": [
    "expanded",
    "start",
    "universe_size"
   ]
  }
 },
 "budget": {
  "4": {
   "n_verified": 4,
   "n_failed": 0,
   "n_candidates": 38,
   "s": 0.44
  },
  "12": {
   "n_verified": 8,
   "n_failed": 4,
   "n_candidates": 38,
   "s": 1.39
  },
  "24": {
   "n_verified": 8,
   "n_failed": 16,
   "n_candidates": 38,
   "s": 3.1
  }
 },
 "order": {
  "n_base": 8,
  "n_reversed": 8,
  "overlap": 8,
  "jaccard": 1.0
 },
 "determinism": {
  "same_ids": true,
  "reversed_same": true
 },
 "deck": {
  "build_no_verify_s": 1.43,
  "exact_metrics_s": 0.055,
  "natural_200_classify_s": 0.006
 },
 "multiprocess": {
  "n_cards": 120,
  "serial_s": 20.9,
  "parallel8_s": 14.88,
  "speedup": 1.4,
  "cpu_count": 20
 },
 "elapsed_s": 62.07
}
```

## 说明

- 语义抽取缓存：全池 `sem_cards.json` 一次并行抽取后按卡复用；mixed_50..1000 抽取时间见缓存文件与性能表。
- 引擎验证吞吐、预算敏感性、顺序敏感性、确定性、多进程加速比均为实测值。
- 若某项为空/0，表示该池未触发或未测，不补写猜测值。
