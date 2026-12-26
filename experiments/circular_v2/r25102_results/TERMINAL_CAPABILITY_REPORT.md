# 终场能力与需求反推（R25.10.2 P7/P8）

## P7 需求反推摘要

- 池内满足天国之乱①条件的融合怪兽数: `101`
- 当前墓地可用恶魔/天使素材: `[{"cid": 19000848, "name": "夜明之光 布幽", "count": 1, "race": 8, "attr": 32, "light_fiend": false}]`
- 当前可直接兑现目标数: `0`，缺条件目标数: `101`
- 光属性恶魔族素材探针: `{"light_fiends_0": {"combos": 0, "materials": []}, "light_fiends_1": {"combos": 0, "materials": []}, "light_fiends_2": {"combos": 1, "materials": [[2463794, 96576187]]}}`

- case_A_no_new_components: status=`BUDGET_EXHAUSTED` goal_met=`True` n_goal=`77`
- case_B_add_extra: status=`BUDGET_EXHAUSTED` goal_met=`True` n_goal=`305`
- case_C_add_main_and_extra: status=`BUDGET_EXHAUSTED` goal_met=`True` n_goal=`272`
  - 新增候选: `{"cid": 35699, "name": "秘旋谍-龙卷风", "provenance": "pool query: Fiend/Light monster with grave action or hand self-special", "placed_in": "main deck (1 copy, replaces a neutral filler; not placed in hand)"}`
- case_A_applied_routes 实际兑现路线 `r25102-c1fc7d152871`：`[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('normal_summon', 96576187, None, None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [96576187, 28803166]), ('activate', 49867899, 'e1', 28143384, [97651498, 2463794]), ('trigger', 28143384, 'e1', None, None), ('trigger', 19000848, 'e2', None, None), ('activate', 71593652, 'e1', 46640168, [28803166, 60764609])]`；终场 `{"hand": {"32864": 1, "487395": 1, "549481": 1}, "field": {"28143384": 1, "46640168": 1, "49867899": 1}, "grave": {"19000848": 1, "71593652": 1, "96576187": 1, "98567237": 1}, "banished": {}, "szone": {}}`
- case_B_applied_routes 实际兑现路线 `r25102-c86aef8e13a7`：`[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 97651498]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [46640168]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [96576187, 28803166]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None), ('trigger', 19000848, 'e2', None, None), ('activate', 71593652, 'e1', 46640168, [2463794, 28803166])]`；终场 `{"hand": {"32864": 1, "487395": 1, "549481": 1}, "field": {"28143384": 1, "46640168": 1, "49867899": 1}, "grave": {"19000848": 1, "60764609": 1, "71593652": 1, "96576187": 1}, "banished": {"98567237": 1}, "szone": {}}`

### 真实引擎验证
```json
{"A": {"route_id": "r25102-c1fc7d152871", "verify_ok": true, "chosen": {"executed": true, "checks_all": true, "zones_match_model": true, "zone_diffs": {}, "mismatch": null}, "zones_engine": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [98567237, 96576187, 19000848, 71593652], "removed": [], "extra": [2463794]}, "advance": {"ok": true, "mismatch": null, "milestones": {"T0": {"turn": 1, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384], "szone": [71593652], "grave": [98567237, 96576187, 19000848], "extra": [2463794, 46640168], "removed": []}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "turn": 1, "phase": 4}}, "T1": {"turn": 1, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [98567237, 96576187, 19000848, 71593652], "extra": [2463794], "removed": []}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "turn": 1, "phase": 4}}, "T2": {"turn": 2, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [98567237, 96576187, 19000848, 71593652], "extra": [2463794], "removed": []}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "turn": 2, "phase": 4}}, "T3": {"turn": 3, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481, 98567237], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [98567237, 96576187, 19000848, 71593652], "extra": [2463794], "removed": []}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "turn": 3, "phase": 4}}}}}, "B": {"route_id": "r25102-c86aef8e13a7", "verify_ok": true, "chosen": {"executed": true, "checks_all": true, "zones_match_model": true, "zone_diffs": {}, "mismatch": null}, "zones_engine": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [96576187, 60764609, 19000848, 71593652], "removed": [98567237], "extra": [2463794, 46640168]}, "advance": {"ok": true, "mismatch": null, "milestones": {"T0": {"turn": 1, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384], "szone": [71593652], "grave": [96576187, 60764609, 19000848], "extra": [2463794, 46640168, 46640168], "removed": [98567237]}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "turn": 1, "phase": 4}}, "T1": {"turn": 1, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [96576187, 60764609, 19000848, 71593652], "extra": [2463794, 46640168], "removed": [98567237]}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "turn": 1, "phase": 4}}, "T2": {"turn": 2, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [96576187, 60764609, 19000848, 71593652], "extra": [2463794, 46640168], "removed": [98567237]}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "turn": 2, "phase": 4}}, "T3": {"turn": 3, "phase": 4, "zones": {"0": {"hand": [32864, 487395, 549481, 28803166], "mzone": [49867899, 28143384, 46640168], "szone": [], "grave": [96576187, 60764609, 19000848, 71593652], "extra": [2463794, 46640168], "removed": [98567237]}, "1": {"hand": [89631139, 89631139, 89631139, 89631139, 89631139, 89631139], "mzone": [], "szone": [], "grave": [], "extra": [], "removed": []}, "
```

## P8 终场能力（多维度，不做人工兑换率）

- 单位计数 = 不同 `(标签, HOPT/实体)` 行为数；`legal_units` 当前可执行，`conditional_units` 条件/窗口待定，`static_units` 来自场卡文本（需人工核对覆盖对象）。
- 擦 = `negate:effect`；康 = `negate:activation`，破坏/除外分别为 `negate:activation_destroy` / `negate:activation_banish`。

### 终场 WL
- 手牌: `[98567237, 96576187, 97651498, 32864, 487395]`；路线: `r25102-27b9afde8249`；场攻: `2400`；8000+一击线: `False`
- 区域: `{"hand": {"32864": 1, "487395": 1, "96576187": 1}, "field": {"46640168": 1}, "grave": {"2463794": 1, "28803166": 1, "60764609": 1, "96576187": 1, "97651498": 1}, "banished": {"98567237": 1}, "szone": {}}`
- 资源账本: `{"hand": {"32864": 1, "487395": 1, "96576187": 1}, "field": {"46640168": 1}, "grave": {"2463794": 1, "28803166": 1, "60764609": 1, "96576187": 1, "97651498": 1}, "banished": {"98567237": 1}, "szone": {}, "normal_used": false, "normal_unused": true, "deck_used": {"28803166": 1, "60764609": 1, "96576187": 1}, "extra_used": {"2463794": 1, "46640168": 1}, "hopt_used": {"28803166": 1, "98567237": 1, "98567237+98567237": 1}, "locks": [], "depth": 0}`

| 类别 | 当前可执行 units | 条件 units | 静态文本 tags |
|---|---|---|---|
| removal | {} | {} | [] |
| grave_disruption | {} | {"grave:bounce": 1} | [] |
| negate | {} | {} | [] |
| other_interference | {} | {} | [] |
| protection | {} | {} | [] |
| abilities | {"value:followup": 2, "value:next_turn": 2, "value:recycle": 2} | {"value:followup": 1} | [] |

- 独立行为计数(按 HOPT/实体 key 合并): legal_now=`2` conditional=`1` static=`0` total=`3`
- 共享次数/多标签行为组: `[{"key": "hopt:28803166+28803166", "kind": "conditional", "tags": ["grave:bounce", "value:followup"], "cids": [28803166], "zones": ["GRAVE"], "timing": "opponent_turn", "requires_opponent_window": true}, {"key": "hopt:60764609+60764609*2", "kind": "legal_now", "tags": ["value:followup", "value:next_turn", "value:recycle"], "cids": [60764609], "zones": ["GRAVE"], "timing": "own_turn", "requires_opponent_window": false}, {"key": "hopt:96576187", "kind": "legal_now", "tags": ["value:followup", "value:next_turn", "value:recycle"], "cids": [96576187], "zones": ["HAND"], "timing": "own_turn", "requires_opponent_window": false}]`
- 资源竞争/共享使用: `[]`

- `grave:bounce`: `[{"cid": 28803166, "name": "红泪之魔 落泪", "eid": "e3", "zone": "GRAVE", "timing": "opponent_turn", "status": "window_conditional", "requires_opponent_window": true, "target_count": 1, "conditional": false}]`
- `value:followup`: `[{"cid": 28803166, "name": "红泪之魔 落泪", "eid": "e3", "zone": "GRAVE", "timing": "opponent_turn", "status": "window_conditional", "requires_opponent_window": true, "target_count": 1, "conditional": false}, {"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "eid": "e3", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}, {"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:next_turn`: `[{"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "eid": "e3", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}, {"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:recycle`: `[{"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "eid": "e3", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}, {"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`

### 终场 L
- 手牌: `[98567237, 97651498, 32864, 487395, 549481]`；路线: `r25102-2414b7df07f5`；场攻: `1200`；8000+一击线: `False`
- 区域: `{"hand": {"32864": 1, "487395": 1, "549481": 1, "96576187": 1}, "field": {"49867899": 1}, "grave": {"2463794": 1, "28803166": 1, "60764609": 1, "98567237": 1}, "banished": {}, "szone": {}}`
- 资源账本: `{"hand": {"32864": 1, "487395": 1, "549481": 1, "96576187": 1}, "field": {"49867899": 1}, "grave": {"2463794": 1, "28803166": 1, "60764609": 1, "98567237": 1}, "banished": {}, "szone": {}, "normal_used": false, "normal_unused": true, "deck_used": {"28803166": 1, "60764609": 1, "96576187": 1}, "extra_used": {"2463794": 1, "49867899": 1}, "hopt_used": {"28803166": 1, "60764609+60764609*2": 1, "98567237": 1}, "locks": [], "depth": 0}`

| 类别 | 当前可执行 units | 条件 units | 静态文本 tags |
|---|---|---|---|
| removal | {} | {} | [] |
| grave_disruption | {} | {"grave:bounce": 1} | [] |
| negate | {} | {} | [] |
| other_interference | {} | {"lock:continuous": 1} | ["lock:continuous"] |
| protection | {} | {} | [] |
| abilities | {"value:followup": 1, "value:next_turn": 2, "value:recycle": 2} | {"value:followup": 1} | [] |

- 独立行为计数(按 HOPT/实体 key 合并): legal_now=`2` conditional=`1` static=`1` total=`4`
- 共享次数/多标签行为组: `[{"key": "hopt:28803166+28803166", "kind": "conditional", "tags": ["grave:bounce", "value:followup"], "cids": [28803166], "zones": ["GRAVE"], "timing": "opponent_turn", "requires_opponent_window": true}, {"key": "hopt:49867899", "kind": "legal_now", "tags": ["value:next_turn", "value:recycle"], "cids": [49867899], "zones": ["MZONE"], "timing": "own_turn", "requires_opponent_window": false}, {"key": "hopt:96576187", "kind": "legal_now", "tags": ["value:followup", "value:next_turn", "value:recycle"], "cids": [96576187], "zones": ["HAND"], "timing": "own_turn", "requires_opponent_window": false}]`
- 资源竞争/共享使用: `[{"cid": 49867899, "name": "刻魔的大圣棺", "uses": ["e1:MZONE", "static:MZONE"]}]`

- `grave:bounce`: `[{"cid": 28803166, "name": "红泪之魔 落泪", "eid": "e3", "zone": "GRAVE", "timing": "opponent_turn", "status": "window_conditional", "requires_opponent_window": true, "target_count": 1, "conditional": false}]`
- `value:followup`: `[{"cid": 28803166, "name": "红泪之魔 落泪", "eid": "e3", "zone": "GRAVE", "timing": "opponent_turn", "status": "window_conditional", "requires_opponent_window": true, "target_count": 1, "conditional": false}, {"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:next_turn`: `[{"cid": 49867899, "name": "刻魔的大圣棺", "eid": "e1", "zone": "MZONE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}, {"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:recycle`: `[{"cid": 49867899, "name": "刻魔的大圣棺", "eid": "e1", "zone": "MZONE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}, {"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `lock:continuous`: `[{"cid": 49867899, "name": "刻魔的大圣棺", "eid": "static", "zone": "MZONE", "timing": "static", "status": "static", "requires_opponent_window": false, "target_count": 1, "conditional": true}]`

### 终场 W
- 手牌: `[98567237, 96576187, 32864, 487395, 549481]`；路线: `r25102-f6c35dc33d7d`；场攻: `3600`；8000+一击线: `False`
- 区域: `{"hand": {"32864": 1, "487395": 1, "549481": 1, "96576187": 1}, "field": {"46640168": 1, "49867899": 1}, "grave": {"28803166": 1, "98567237": 1}, "banished": {}, "szone": {}}`
- 资源账本: `{"hand": {"32864": 1, "487395": 1, "549481": 1, "96576187": 1}, "field": {"46640168": 1, "49867899": 1}, "grave": {"28803166": 1, "98567237": 1}, "banished": {}, "szone": {}, "normal_used": false, "normal_unused": true, "deck_used": {"28803166": 1, "60764609": 1, "97651498": 1}, "extra_used": {"2463794": 1, "46640168": 1, "49867899": 1}, "hopt_used": {"28803166": 1, "49867899": 1, "60764609+60764609*2": 1, "98567237": 1}, "locks": [], "depth": 0}`

| 类别 | 当前可执行 units | 条件 units | 静态文本 tags |
|---|---|---|---|
| removal | {} | {} | [] |
| grave_disruption | {} | {} | [] |
| negate | {} | {} | [] |
| other_interference | {} | {"lock:continuous": 1} | ["lock:continuous"] |
| protection | {} | {} | [] |
| abilities | {"value:followup": 1, "value:next_turn": 1, "value:recycle": 1} | {} | [] |

- 独立行为计数(按 HOPT/实体 key 合并): legal_now=`1` conditional=`0` static=`1` total=`2`
- 共享次数/多标签行为组: `[{"key": "hopt:96576187", "kind": "legal_now", "tags": ["value:followup", "value:next_turn", "value:recycle"], "cids": [96576187], "zones": ["HAND"], "timing": "own_turn", "requires_opponent_window": false}]`
- 资源竞争/共享使用: `[{"cid": 49867899, "name": "刻魔的大圣棺", "uses": ["e2:MZONE", "static:MZONE"]}]`

- `value:followup`: `[{"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:next_turn`: `[{"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:recycle`: `[{"cid": 96576187, "name": "光道恶魔 魏丝", "eid": "e1", "zone": "HAND", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `lock:continuous`: `[{"cid": 49867899, "name": "刻魔的大圣棺", "eid": "static", "zone": "MZONE", "timing": "static", "status": "static", "requires_opponent_window": false, "target_count": 1, "conditional": true}]`

### 终场 P7_caseA
- 手牌: `[98567237, 96576187, 32864, 487395, 549481]`；路线: `r25102-c1fc7d152871`；场攻: `5700`；8000+一击线: `False`
- 区域: `{"hand": {"32864": 1, "487395": 1, "549481": 1}, "field": {"28143384": 1, "46640168": 1, "49867899": 1}, "grave": {"19000848": 1, "71593652": 1, "96576187": 1, "98567237": 1}, "banished": {}, "szone": {}}`
- 资源账本: `{"hand": {"32864": 1, "487395": 1, "549481": 1}, "field": {"28143384": 1, "46640168": 1, "49867899": 1}, "grave": {"19000848": 1, "71593652": 1, "96576187": 1, "98567237": 1}, "banished": {}, "szone": {}, "normal_used": true, "normal_unused": false, "deck_used": {"19000848": 1, "28803166": 1, "60764609": 1, "71593652": 1, "97651498": 1}, "extra_used": {"2463794": 1, "28143384": 1, "46640168": 1, "49867899": 1}, "hopt_used": {"19000848+19000848": 1, "28143384": 1, "28803166": 1, "49867899": 1, "71593652": 1, "98567237": 1}, "locks": [], "depth": 0}`

| 类别 | 当前可执行 units | 条件 units | 静态文本 tags |
|---|---|---|---|
| removal | {} | {} | [] |
| grave_disruption | {} | {} | [] |
| negate | {} | {} | [] |
| other_interference | {} | {"lock:continuous": 1} | ["lock:continuous"] |
| protection | {} | {} | [] |
| abilities | {"value:next_turn": 1, "value:recycle": 1} | {} | [] |

- 独立行为计数(按 HOPT/实体 key 合并): legal_now=`1` conditional=`0` static=`1` total=`2`
- 共享次数/多标签行为组: `[{"key": "hopt:71593652+71593652", "kind": "legal_now", "tags": ["value:next_turn", "value:recycle"], "cids": [71593652], "zones": ["GRAVE"], "timing": "own_turn", "requires_opponent_window": false}]`
- 资源竞争/共享使用: `[{"cid": 49867899, "name": "刻魔的大圣棺", "uses": ["e2:MZONE", "static:MZONE"]}]`

- `value:next_turn`: `[{"cid": 71593652, "name": "天国之乱", "eid": "e2", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:recycle`: `[{"cid": 71593652, "name": "天国之乱", "eid": "e2", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `lock:continuous`: `[{"cid": 49867899, "name": "刻魔的大圣棺", "eid": "static", "zone": "MZONE", "timing": "static", "status": "static", "requires_opponent_window": false, "target_count": 1, "conditional": true}]`

### 终场 P7_caseB
- 手牌: `[98567237, 96576187, 32864, 487395, 549481]`；路线: `r25102-c86aef8e13a7`；场攻: `5700`；8000+一击线: `False`
- 区域: `{"hand": {"32864": 1, "487395": 1, "549481": 1}, "field": {"28143384": 1, "46640168": 1, "49867899": 1}, "grave": {"19000848": 1, "60764609": 1, "71593652": 1, "96576187": 1}, "banished": {"98567237": 1}, "szone": {}}`
- 资源账本: `{"hand": {"32864": 1, "487395": 1, "549481": 1}, "field": {"28143384": 1, "46640168": 1, "49867899": 1}, "grave": {"19000848": 1, "60764609": 1, "71593652": 1, "96576187": 1}, "banished": {"98567237": 1}, "szone": {}, "normal_used": false, "normal_unused": true, "deck_used": {"19000848": 1, "28803166": 1, "60764609": 1, "71593652": 1, "97651498": 1}, "extra_used": {"2463794": 1, "28143384": 1, "46640168": 2, "49867899": 1}, "hopt_used": {"19000848+19000848": 1, "28143384": 1, "28803166": 1, "46640168": 1, "49867899": 1, "71593652": 1, "98567237": 1, "98567237+98567237": 1}, "locks": [], "depth": 0}`

| 类别 | 当前可执行 units | 条件 units | 静态文本 tags |
|---|---|---|---|
| removal | {} | {} | [] |
| grave_disruption | {} | {} | [] |
| negate | {} | {} | [] |
| other_interference | {} | {"lock:continuous": 1} | ["lock:continuous"] |
| protection | {} | {} | [] |
| abilities | {"value:followup": 1, "value:next_turn": 2, "value:recycle": 2} | {} | [] |

- 独立行为计数(按 HOPT/实体 key 合并): legal_now=`2` conditional=`0` static=`1` total=`3`
- 共享次数/多标签行为组: `[{"key": "hopt:60764609+60764609*2", "kind": "legal_now", "tags": ["value:followup", "value:next_turn", "value:recycle"], "cids": [60764609], "zones": ["GRAVE"], "timing": "own_turn", "requires_opponent_window": false}, {"key": "hopt:71593652+71593652", "kind": "legal_now", "tags": ["value:next_turn", "value:recycle"], "cids": [71593652], "zones": ["GRAVE"], "timing": "own_turn", "requires_opponent_window": false}]`
- 资源竞争/共享使用: `[{"cid": 49867899, "name": "刻魔的大圣棺", "uses": ["e2:MZONE", "static:MZONE"]}]`

- `value:followup`: `[{"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "eid": "e3", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:next_turn`: `[{"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "eid": "e3", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}, {"cid": 71593652, "name": "天国之乱", "eid": "e2", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `value:recycle`: `[{"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "eid": "e3", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}, {"cid": 71593652, "name": "天国之乱", "eid": "e2", "zone": "GRAVE", "timing": "own_turn", "status": "legal_now", "requires_opponent_window": false, "target_count": 1, "conditional": false}]`
- `lock:continuous`: `[{"cid": 49867899, "name": "刻魔的大圣棺", "eid": "static", "zone": "MZONE", "timing": "static", "status": "static", "requires_opponent_window": false, "target_count": 1, "conditional": true}]`

## 说明与限制

- 能力不压成单一分数，不定义跨类别交换率；不同终场按上述多维向量和具体卡名/时机并列比较。
- `conditional_units` 包含需要对方动作/窗口或未满足条件的潜在效果，不等同于当前可执行。
- 真实引擎验证的是路线落点区域一致；引擎不直接输出文本能力分类，能力标签来自动作与文本规则。
