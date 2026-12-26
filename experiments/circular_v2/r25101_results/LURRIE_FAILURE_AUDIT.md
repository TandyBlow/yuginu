# 路里失败审计（P1）

## 数据库身份

- `97651498`: cdb={'cid': 97651498, 'type': 33, 'attr': 16, 'race': 8, 'level': 1, 'atk': 200, 'def': 400, 'setcode': 53, 'name': '魔轰神 路里', 'desc': '①：这张卡从手卡丢弃去墓地的场合发动。这张卡特殊召唤。'} raw_sha=e093453bb127cd53bae4e4ccaa22fe6fdbcb1e56e9d3242a6eeaa49d84b1a460 raw_len=876
- `97651499`: cdb={'cid': 97651499, 'type': 33, 'attr': 16, 'race': 8, 'level': 1, 'atk': 200, 'def': 400, 'setcode': 53, 'name': '魔轰神 路里', 'desc': '①：这张卡从手卡丢弃去墓地的场合发动。这张卡特殊召唤。'} raw_sha=e093453bb127cd53bae4e4ccaa22fe6fdbcb1e56e9d3242a6eeaa49d84b1a460 raw_len=876
- 原始 Lua 内容相同：`True`

## 24 阶段诊断

| 阶段 | 名称 | 状态 | 证据 |
|---|---|---|---|
| 01_cdb_entity | 数据库实体存在 | PASS | 97651498/99 rows |
| 02_alias | alias 关系解析 | PASS | 499 alias=97651498 |
| 03_raw_script | 原始 Lua 脚本 | PASS | 两份脚本内容相同 |
| 04_v2_parse | V2 效果解析 | PASS | e1 TO_GRAVE summon_self |
| 05_trigger_sem | 丢弃触发语义 | PASS | self_trigger=True, tkind=grave |
| 06_search_filter | 检索过滤枚举 | PASS | 61 个合法目标 |
| 07_useful_score | 人工价值排序 | FAIL | 路里 score=5 rank=33/61 |
| 08_search_cap | search_cap 截断 | FAIL | 仅取前 10，路里未入选 |
| 09_target_cap | target_cap 截断 | FAIL | target_cap=8（被 search_cap 覆盖） |
| 10_sig_dedup | 效果签名去重 | FAIL | 498/499 同签名 (('e1', 'grave', ('MZONE',), 'summon_self', None),)，且 2 张同签名 |
| 11_apply_cap16 | apply_moves 结果截断 16 | FAIL | 第一步仅 16 状态 |
| 12_first_layer_beats | 首层是否含路里 | FAIL | 首层 16 状态，has_lurrie=False |
| 13_beam_order | beam/core 排序 | FAIL | 未进入前沿，无法参与 beam |
| 14_state_score | 状态评分排序 | FAIL | 路里状态无场值，排序靠后 |
| 15_capability_sig | 能力签名去重 | FAIL | 未到达该阶段 |
| 16_state_merge | 状态合并 | FAIL | 未到达该阶段 |
| 17_dominance | 支配剪枝 | N/A | R25.10 无支配剪枝 |
| 18_trigger_queue | 丢弃待处理触发 | FAIL | 正式模型发现 1 条路里待处理触发；R25.10 未入队但分支存在时可展开为 action |
| 19_trigger_legal | 强制触发合法 | PASS | probe after_discard_moves=[['action', 98567237, 'e2'], ['normal', 97651498, None]] |
| 20_self_special | 路里自特召 | PASS | after_trigger_field=True |
| 21_link_zhenhun | Link 镇魂棺 | PASS | 强制展开后可得；formal route verified |
| 22_continuation | 红泪/锻冶师/大圣棺续行 | PASS | 可复现，引擎已验证 |
| 23_endpoint | 大气吸收者/布幽/天国之乱 | PASS | r25101-c4908f9f4d36 engine ok (VERIFIED) |
| 24_report | R25.10 报告遗漏 | FAIL | 原报告仅给魏丝路线，遗漏路里路线 |

首次分歧：**07_useful_score / 08_search_cap / 11_apply_cap16**

## 额外独立问题

- search.py duplicate make_state definition
- extra_link/extra_rules circular import on direct import
- apply_moves results[:16] truncates 61 search branches
- hardcoded discard choices[:6] cap

## 对照实验 A–J

| 对照 | 结果 |
|---|---|
| A_original | `{'stop': 'depth', 'expanded': 377, 'routes': 60, 'has_lurrie': False, 'one_step': {'n_moves': 1, 'n_states': 16, 'searches': [[2830693], [2830693], [60764609], [60764609], [78355370], [78355370], [29251488], [29251488], [57630503], [57630503], [96576187], [96576187], [35699], [35699], [11248645], [11248645]], 'has_lurrie': False}}` |
| B_no_target_cap | `{'stop': 'depth', 'expanded': 167, 'routes': 60, 'has_lurrie': False}` |
| C_no_sig_dedup | `{'stop': 'depth', 'expanded': 167, 'routes': 60, 'has_lurrie': False, 'note': 'score rank + cap still exclude Lurrie'}` |
| D_zero_useful_score | `{'stop': 'depth', 'expanded': 142, 'routes': 60, 'has_lurrie': False, 'note': 'cid order + search_cap=10 still excludes cid 97651498'}` |
| E_no_beam | `{'stop': 'depth', 'expanded': 125, 'routes': 40, 'has_lurrie': False}` |
| F_no_state_merge | `{'stop': 'depth', 'expanded': 57, 'visited': 125, 'routes': 37, 'has_lurrie': False}` |
| G_dominance | `{'present_in_r2510': False, 'note': 'R25.10 search.py has no dominance pruning'}` |
| H_61_branches | `{'n_branches': 61, 'detail_file': 'target_branch_matrix.json'}` |
| I_engine_direct | `{'status': 'VERIFIED', 'ok': True, 'route_id': 'r25101-c4908f9f4d36', 'note': 'direct engine replay confirms legality; exhaustive engine-side search not implemented'}` |
| J | `{'status': 'see formal discover output (discover_98567237.json)'}` |

## 关键数字

```json
{
 "legal_targets": 61,
 "useful_score": {
  "score": 5,
  "rank": 33,
  "total": 61
 },
 "search_cap": {
  "cap": 10,
  "chosen": 10,
  "truncated": 51,
  "lurrie_chosen": false
 },
 "sig_dedup": {
  "signature": [
   [
    "e1",
    "grave",
    [
     "MZONE"
    ],
    "summon_self",
    null
   ]
  ],
  "same_signature": [
   97651498,
   97651499
  ]
 },
 "apply_cap": 16,
 "first_layer": {
  "n_moves": 1,
  "n_states": 16,
  "searches": [
   [
    2830693
   ],
   [
    2830693
   ],
   [
    60764609
   ],
   [
    60764609
   ],
   [
    78355370
   ],
   [
    78355370
   ],
   [
    29251488
   ],
   [
    29251488
   ],
   [
    57630503
   ],
   [
    57630503
   ],
   [
    96576187
   ],
   [
    96576187
   ],
   [
    35699
   ],
   [
    35699
   ],
   [
    11248645
   ],
   [
    11248645
   ]
  ],
  "has_lurrie": false
 },
 "formal_first_layer": {
  "n_moves": 1,
  "n_states": 122,
  "n_with_97651498": 2,
  "lurrie_pending": [
   {
    "cid": 97651498,
    "eid": "e1",
    "forced": true
   }
  ],
  "has_97651499": true
 },
 "forced_probe": {
  "after_discard_moves": [
   [
    "action",
    98567237,
    "e2"
   ],
   [
    "normal",
    97651498,
    null
   ]
  ],
  "grave": {
   "98567237": 1
  },
  "after_trigger_field": true,
  "after_trigger_moves": 3
 },
 "beam_prune": "Lurrie absent from 16 first-layer states; never reaches beam/core ranking",
 "state_score": "Lurrie state after discard has no field/extra body; not in top 16 by score",
 "state_merge": "not reached (dedup only after truncation)",
 "dominance": "not implemented in R25.10 search module",
 "trigger_pending": "R25.10 has no pending queue; trigger appears as ordinary action when branch state exists"
}
```
