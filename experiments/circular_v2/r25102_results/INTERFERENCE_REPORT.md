# 完整手牌干扰实验（R25.10.2 P9）

- 真实引擎窗口扫描 + 引擎结算后快照重建 + 完整手牌重求解
- 预算: expansions=450 time_limit=10.0
- 未补回任何已消耗资源/通召/次数/锁定；预算内结果不外推。

## 手牌 WL
手牌: `[98567237, 96576187, 97651498, 32864, 487395]`；原路线: `r25102-27b9afde8249`

### ash 灰流丽

- 合法窗口数: `3`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=0 started=True step=activate
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=3 started=True step=activate
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=4 started=True step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | False | False | True |  | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 0 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
  - 重排路线: `r25102-3f43a8f1badc` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 97651498]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [46640168]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609])]`
| 1 | True | True | True | True | False | False | True |  | True |
- 窗口 1 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 1 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
  - 重排路线: `r25102-c0631d9a5284` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166]), ('activate', 49867899, 'e1', 28143384, [97651498, 96576187]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | True | False | True | False | False | True |  | True |
- 窗口 2 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 2 降低的单位数: `{'value:followup': True}` tradeoff=True
  - 重排路线: `r25102-fc24b97505af` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609])]`

### veiler 效果遮蒙者

- 合法窗口数: `5`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=4 started=True step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=5 started=False step=fusion_summon
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=5 started=True step=fusion_summon
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=6 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | False | False | True |  | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
  - 重排路线: `r25102-a1f2a69168f1` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 1 | True | True | False | True | False | False | True |  | True |
- 窗口 1 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 1 降低的单位数: `{'value:followup': True}` tradeoff=True
  - 重排路线: `r25102-fc24b97505af` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609])]`
| 2 | True | True | False | True | False | False | True |  | True |
- 窗口 2 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 2 降低的单位数: `{'value:followup': True}` tradeoff=True
  - 重排路线: `r25102-e8df950b15a9` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 3 | True | False | False | True | False | False | True |  | True |
- 窗口 3 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 3 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
- 窗口 3 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`
| 4 | True | True | False | True | False | False | True |  | True |
- 窗口 4 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 4 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`

### imperm 无限泡影

- 合法窗口数: `5`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=4 started=True step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=5 started=False step=fusion_summon
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=5 started=True step=fusion_summon
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=6 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | False | False | True | False | False | True |  | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 0 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-a1f2a69168f1` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 1 | True | True | False | True | False | False | True |  | True |
- 窗口 1 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 1 降低的单位数: `{'value:followup': True}` tradeoff=True
  - 重排路线: `r25102-fc24b97505af` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609])]`
| 2 | True | False | False | True | False | False | True |  | True |
- 窗口 2 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 2 降低的单位数: `{'value:followup': True}` tradeoff=True
- 窗口 2 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-e8df950b15a9` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 3 | True | False | False | True | False | False | True |  | True |
- 窗口 3 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 3 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
- 窗口 3 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`
| 4 | True | False | False | True | False | False | True |  | True |
- 窗口 4 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 4 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
- 窗口 4 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`

### ghost_ogre 幽鬼兔

- 合法窗口数: `1`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c59438930:d0:2:0` self_idx=4 started=True step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | False | False | True |  | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 0 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
  - 重排路线: `r25102-2b0073597654` 步骤 `[('activate', 60764609, 'e3', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 60764609]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`

### dd_crow D.D.乌鸦

- 合法窗口数: `7`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=1 started=False step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=3 started=True step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=4 started=True step=trigger
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=5 started=False step=fusion_summon
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=5 started=True step=fusion_summon
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=6 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | False | False | True |  | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 0 降低的单位数: `{'value:followup': True}` tradeoff=True
  - 重排路线: `r25102-bbedb99e0230` 步骤 `[('normal_summon', 96576187, None, None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [96576187, 28803166]), ('activate', 49867899, 'e1', 28143384, [97651498, 2463794]), ('trigger', 28143384, 'e1', None, None)]`
| 1 | True | True | True | True | False | False | True |  | True |
- 窗口 1 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 1 降低的单位数: `{'value:followup': True}` tradeoff=True
  - 重排路线: `r25102-bbedb99e0230` 步骤 `[('normal_summon', 96576187, None, None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [96576187, 28803166]), ('activate', 49867899, 'e1', 28143384, [97651498, 2463794]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | True | False | True | False | False | True |  | True |
- 窗口 2 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 2 降低的单位数: `{'value:followup': True, 'grave:bounce': True}` tradeoff=True
- 窗口 2 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-1450fd783a6e` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 3 | True | True | False | True | False | False | True |  | True |
- 窗口 3 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 3 降低的单位数: `{'value:followup': True, 'grave:bounce': True}` tradeoff=True
  - 重排路线: `r25102-d0a0af27452c` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 46640168]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 4 | True | True | False | True | False | False | True |  | True |
- 窗口 4 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 4 降低的单位数: `{'value:followup': True}` tradeoff=True
  - 重排路线: `r25102-fc24b97505af` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609])]`
| 5 | True | True | False | True | False | False | True |  | True |
- 窗口 5 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 5 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
- 窗口 5 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`
| 6 | True | True | False | True | False | False | True |  | True |
- 窗口 6 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 6 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}` tradeoff=True
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`

### ghost_belle 屋敷童

- 合法窗口数: `1`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c73642296:d1178276736:2:0` self_idx=1 started=False step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | False | False | True |  | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 0 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
  - 重排路线: `r25102-fae8bba4f64f` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [46640168]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609])]`

### droll 小丑与锁鸟

- 合法窗口数: `1`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c94145021:d1506320336:2:0` self_idx=1 started=False step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | False | False | True |  | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
  - 重排路线: `r25102-a1f2a69168f1` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`

### nibiru 原始生命态 尼比鲁

- 合法窗口数: `0`；扫描ok=`True`
- 结论: 无合法发动窗口。

### maxx_c 增殖的G

- 合法窗口数: `10`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=False step=activate
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=False step=activate
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=True step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=1 started=False step=trigger
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=1 started=False step=trigger
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=3 started=True step=activate
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=4 started=True step=trigger
  - 窗口 7: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=5 started=False step=fusion_summon
  - 窗口 8: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=5 started=True step=fusion_summon
  - 窗口 9: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=6 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | False | False | True | False | False | True | 96576187,97651498,98567237 | True |
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
- 窗口 0 增殖的G抽牌压力估计: `1`
- 窗口 0 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-a90e82f9e1d3` 步骤 `[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [28803166, 60764609])]`
| 1 | True | False | False | True | False | False | True | 96576187,97651498,98567237 | True |
- 窗口 1 新得标签/单位: `['grave:send']` `{}`
- 窗口 1 增殖的G抽牌压力估计: `1`
- 窗口 1 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-a90e82f9e1d3` 步骤 `[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [28803166, 60764609])]`
| 2 | True | False | False | True | False | False | True |  | True |
- 窗口 2 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 2 增殖的G抽牌压力估计: `2`
- 窗口 2 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-a1f2a69168f1` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 3 | True | False | False | True | False | False | True |  | True |
- 窗口 3 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 3 增殖的G抽牌压力估计: `2`
- 窗口 3 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-a1f2a69168f1` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 4 | True | False | False | True | False | False | True |  | True |
- 窗口 4 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 4 增殖的G抽牌压力估计: `2`
- 窗口 4 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-a1f2a69168f1` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 96576187]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 5 | True | False | False | True | False | False | True |  | True |
- 窗口 5 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 5 降低的单位数: `{'value:followup': True}` tradeoff=True
- 窗口 5 增殖的G抽牌压力估计: `1`
- 窗口 5 语义未知/限制: `['draw_pressure_not_self_resource_change', 'pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-5b411511b462` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 6 | True | False | False | True | False | False | True |  | True |
- 窗口 6 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 6 降低的单位数: `{'value:followup': True}` tradeoff=True
- 窗口 6 增殖的G抽牌压力估计: `1`
- 窗口 6 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-e8df950b15a9` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 7 | True | False | False | True | False | False | True |  | True |
- 窗口 7 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 7 降低的单位数: `{'value:followup': True}` tradeoff=True
- 窗口 7 增殖的G抽牌压力估计: `1`
- 窗口 7 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-e8df950b15a9` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166])]`
| 8 | True | False | False | True | False | False | True |  | True |
- 窗口 8 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 8 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
- 窗口 8 语义未知/限制: `['draw_pressure_not_self_resource_change', 'pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`
| 9 | True | False | False | True | False | False | True |  | True |
- 窗口 9 新得标签/单位: `['grave:send']` `{'lock:continuous': True}`
- 窗口 9 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=True
- 窗口 9 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-26264e74f2cc` 步骤 `[]`

## 手牌 L
手牌: `[98567237, 97651498, 32864, 487395, 549481]`；原路线: `r25102-2414b7df07f5`

### ash 灰流丽

- 合法窗口数: `3`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=0 started=True step=activate
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=3 started=True step=activate
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=4 started=True step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | True | False | False |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
- 窗口 0 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=False
  - 重排路线: `r25102-8ec2a0e8eebe` 步骤 `[('normal_summon', 97651498, None, None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 1 | True | True | True | True | True | False | False |  | True |
- 窗口 1 丢失标签: `['grave:bounce', 'lock:continuous']`
- 窗口 1 降低的单位数: `{'grave:bounce': True, 'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-62d1248355d2` 步骤 `[]`
| 2 | True | True | True | True | True | False | True |  | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:send']` `{'value:followup': True}`
  - 重排路线: `r25102-40eabf527424` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`

### veiler 效果遮蒙者

- 合法窗口数: `6`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=4 started=True step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=5 started=False step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=6 started=False step=link_summon
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=6 started=False step=link_summon
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=7 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | True | False | True |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
  - 重排路线: `r25102-288a9acb8ee7` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 1 | True | True | True | True | True | False | True |  | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:send']` `{'value:followup': True}`
  - 重排路线: `r25102-40eabf527424` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | True | False | True | True | False | True |  | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:send']` `{'value:followup': True}`
  - 重排路线: `r25102-07111c56565e` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 3 | True | True | False | True | True | False | True |  | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
  - 重排路线: `r25102-fd82e5c7a9cb` 步骤 `[('link_summon', 49867899, None, 49867899, [60764609, 28803166])]`
| 4 | True | True | False | True | True | False | True |  | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
  - 重排路线: `r25102-fd82e5c7a9cb` 步骤 `[('link_summon', 49867899, None, 49867899, [60764609, 28803166])]`
| 5 | True | True | False | True | True | False | False |  | True |
- 窗口 5 丢失标签: `['lock:continuous']`
- 窗口 5 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
  - 重排路线: `r25102-62d1248355d2` 步骤 `[]`

### imperm 无限泡影

- 合法窗口数: `6`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=4 started=True step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=5 started=False step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=6 started=False step=link_summon
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=6 started=False step=link_summon
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=7 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | False | False | True | True | False | True |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
- 窗口 0 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-288a9acb8ee7` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 1 | True | True | True | True | True | False | True |  | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:send']` `{'value:followup': True}`
  - 重排路线: `r25102-40eabf527424` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | False | False | True | True | False | True |  | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:send']` `{'value:followup': True}`
- 窗口 2 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-07111c56565e` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 3 | True | True | False | True | True | False | True |  | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
  - 重排路线: `r25102-fd82e5c7a9cb` 步骤 `[('link_summon', 49867899, None, 49867899, [60764609, 28803166])]`
| 4 | True | False | False | True | True | False | True |  | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
- 窗口 4 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-fd82e5c7a9cb` 步骤 `[('link_summon', 49867899, None, 49867899, [60764609, 28803166])]`
| 5 | True | False | False | True | True | False | True |  | True |
- 窗口 5 丢失标签: `['lock:continuous']`
- 窗口 5 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
- 窗口 5 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-62d1248355d2` 步骤 `[]`

### ghost_ogre 幽鬼兔

- 合法窗口数: `1`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c59438930:d0:2:0` self_idx=4 started=True step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | True | False | True |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
- 窗口 0 降低的单位数: `{'value:next_turn': True, 'value:recycle': True, 'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-62d1248355d2` 步骤 `[]`

### dd_crow D.D.乌鸦

- 合法窗口数: `8`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=1 started=False step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=3 started=True step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=4 started=True step=trigger
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=5 started=False step=activate
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=6 started=False step=link_summon
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=6 started=False step=link_summon
  - 窗口 7: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=7 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | True | False | True |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
  - 重排路线: `r25102-5b674c11f465` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 1 | True | True | False | True | True | False | True |  | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:send']` `{}`
  - 重排路线: `r25102-5b674c11f465` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | True | False | True | True | False | True |  | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:send']` `{}`
- 窗口 2 降低的单位数: `{'grave:bounce': True}` tradeoff=False
- 窗口 2 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-da60bc83281b` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 3 | True | True | False | True | True | False | True |  | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `['grave:send']` `{}`
- 窗口 3 降低的单位数: `{'grave:bounce': True}` tradeoff=False
  - 重排路线: `r25102-b8d8531c60ac` 步骤 `[('activate', 60764609, 'e3', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [60764609, 46640168]), ('activate', 49867899, 'e1', 28143384, [60764609, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 4 | True | True | True | True | True | False | True |  | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `['grave:send']` `{'value:followup': True}`
  - 重排路线: `r25102-40eabf527424` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 5 | True | True | True | True | True | False | True |  | True |
- 窗口 5 丢失标签: `['lock:continuous']`
  - 重排路线: `r25102-25189682772b` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [2463794, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 6 | True | True | False | True | True | False | True |  | True |
- 窗口 6 丢失标签: `['lock:continuous']`
- 窗口 6 新得标签/单位: `[]` `{'value:next_turn': True, 'value:recycle': True, 'value:followup': True}`
- 窗口 6 降低的单位数: `{'grave:bounce': True}` tradeoff=False
  - 重排路线: `r25102-fd82e5c7a9cb` 步骤 `[('link_summon', 49867899, None, 49867899, [60764609, 28803166])]`
| 7 | True | True | False | True | True | False | True |  | True |
- 窗口 7 丢失标签: `['lock:continuous']`
  - 重排路线: `r25102-62d1248355d2` 步骤 `[]`

### ghost_belle 屋敷童

- 合法窗口数: `2`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c73642296:d1178276736:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c73642296:d1178276736:2:0` self_idx=6 started=False step=link_summon

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | True | False | False |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
- 窗口 0 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=False
  - 重排路线: `r25102-399e1980bf3c` 步骤 `[('normal_summon', 96576187, None, None, None), ('link_summon', 2463794, None, 2463794, [96576187]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 1 | True | True | True | True | True | False | True |  | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `[]` `{'value:followup': True}`
  - 重排路线: `r25102-1a2f8a9f7787` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166]), ('activate', 49867899, 'e1', 28143384, [28803166, 46640168]), ('trigger', 28143384, 'e1', None, None)]`

### droll 小丑与锁鸟

- 合法窗口数: `1`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c94145021:d1506320336:2:0` self_idx=1 started=False step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | True | False | True |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{}`
  - 重排路线: `r25102-288a9acb8ee7` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`

### nibiru 原始生命态 尼比鲁

- 合法窗口数: `1`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c27204311:d435268976:2:0` self_idx=7 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | True | False | False |  | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `[]` `{'value:followup': True}`
- 窗口 0 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 0 语义未知/限制: `['opponent_nibiru_on_field_unmodeled']`
  - 重排路线: `r25102-62d1248355d2` 步骤 `[]`

### maxx_c 增殖的G

- 合法窗口数: `11`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=False step=activate
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=False step=activate
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=True step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=1 started=False step=trigger
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=1 started=False step=trigger
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=3 started=True step=activate
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=4 started=True step=trigger
  - 窗口 7: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=5 started=False step=activate
  - 窗口 8: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=6 started=False step=link_summon
  - 窗口 9: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=6 started=False step=link_summon
  - 窗口 10: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=7 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | False | False | True | True | False | True | 97651498,98567237 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:send']` `{'value:followup': True}`
- 窗口 0 增殖的G抽牌压力估计: `1`
- 窗口 0 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-1abdc95ea0b6` 步骤 `[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 28803166])]`
| 1 | True | False | False | True | True | False | True | 97651498,98567237 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:send']` `{'value:followup': True}`
- 窗口 1 增殖的G抽牌压力估计: `1`
- 窗口 1 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-1abdc95ea0b6` 步骤 `[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 28803166])]`
| 2 | True | False | False | True | True | False | True |  | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:send']` `{}`
- 窗口 2 增殖的G抽牌压力估计: `2`
- 窗口 2 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-288a9acb8ee7` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 3 | True | False | False | True | True | False | True |  | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `['grave:send']` `{}`
- 窗口 3 增殖的G抽牌压力估计: `2`
- 窗口 3 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-288a9acb8ee7` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 4 | True | False | False | True | True | False | True |  | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `['grave:send']` `{}`
- 窗口 4 增殖的G抽牌压力估计: `2`
- 窗口 4 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-288a9acb8ee7` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 5 | True | False | False | True | True | False | True |  | True |
- 窗口 5 丢失标签: `['lock:continuous']`
- 窗口 5 新得标签/单位: `['grave:send']` `{'value:followup': True}`
- 窗口 5 增殖的G抽牌压力估计: `1`
- 窗口 5 语义未知/限制: `['draw_pressure_not_self_resource_change', 'pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-40eabf527424` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 6 | True | False | False | True | True | False | True |  | True |
- 窗口 6 丢失标签: `['lock:continuous']`
- 窗口 6 新得标签/单位: `['grave:send']` `{'value:followup': True}`
- 窗口 6 增殖的G抽牌压力估计: `1`
- 窗口 6 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-07111c56565e` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 7 | True | False | False | True | True | False | True |  | True |
- 窗口 7 丢失标签: `['lock:continuous']`
- 窗口 7 新得标签/单位: `['grave:send']` `{'value:followup': True}`
- 窗口 7 增殖的G抽牌压力估计: `1`
- 窗口 7 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-07111c56565e` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 8 | True | False | False | True | True | False | True |  | True |
- 窗口 8 丢失标签: `['lock:continuous']`
- 窗口 8 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
- 窗口 8 增殖的G抽牌压力估计: `1`
- 窗口 8 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-fd82e5c7a9cb` 步骤 `[('link_summon', 49867899, None, 49867899, [60764609, 28803166])]`
| 9 | True | False | False | True | True | False | True |  | True |
- 窗口 9 丢失标签: `['lock:continuous']`
- 窗口 9 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
- 窗口 9 增殖的G抽牌压力估计: `1`
- 窗口 9 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-fd82e5c7a9cb` 步骤 `[('link_summon', 49867899, None, 49867899, [60764609, 28803166])]`
| 10 | True | False | False | True | True | False | True |  | True |
- 窗口 10 丢失标签: `['lock:continuous']`
- 窗口 10 新得标签/单位: `[]` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
- 窗口 10 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-62d1248355d2` 步骤 `[]`

## 手牌 W
手牌: `[98567237, 96576187, 32864, 487395, 549481]`；原路线: `r25102-f6c35dc33d7d`

### ash 灰流丽

- 合法窗口数: `3`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=0 started=True step=activate
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=3 started=True step=activate
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c14558127:d0:2:0` self_idx=4 started=True step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | True | False | False | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{}`
- 窗口 0 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=False
  - 重排路线: `r25102-ecca7f7d5199` 步骤 `[('normal_summon', 96576187, None, None, None), ('link_summon', 2463794, None, 2463794, [96576187]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609])]`
| 1 | True | True | True | True | True | False | False | 96576187 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-27e07ce3bccc` 步骤 `[]`
| 2 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
  - 重排路线: `r25102-237a68fda5c7` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`

### veiler 效果遮蒙者

- 合法窗口数: `8`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=4 started=True step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=5 started=False step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=6 started=False step=link_summon
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=6 started=False step=link_summon
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=7 started=False step=fusion_summon
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=7 started=True step=fusion_summon
  - 窗口 7: prompt=SELECT_CHAIN label=`chain:0:c97268402:d1556294432:2:0` self_idx=8 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
  - 重排路线: `r25102-123e550c5506` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 1 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
  - 重排路线: `r25102-237a68fda5c7` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
  - 重排路线: `r25102-57341fc890f2` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 3 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
  - 重排路线: `r25102-0f0d1c576293` 步骤 `[('link_summon', 2463794, None, 2463794, [60764609]), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 28803166]), ('activate', 49867899, 'e1', 46640168, [97651498, 28803166])]`
| 4 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
  - 重排路线: `r25102-0f0d1c576293` 步骤 `[('link_summon', 2463794, None, 2463794, [60764609]), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 28803166]), ('activate', 49867899, 'e1', 46640168, [97651498, 28803166])]`
| 5 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 5 丢失标签: `['lock:continuous']`
- 窗口 5 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'grave:bounce': True, 'value:next_turn': True, 'value:recycle': True}`
  - 重排路线: `r25102-1e7c1c10bf23` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899])]`
| 6 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 6 丢失标签: `['lock:continuous']`
- 窗口 6 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'grave:bounce': True}`
- 窗口 6 降低的单位数: `{'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-1e7c1c10bf23` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899])]`
| 7 | True | True | False | True | True | False | False | 96576187 | True |
- 窗口 7 丢失标签: `['lock:continuous']`
- 窗口 7 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 7 降低的单位数: `{'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-059dec80c061` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [46640168, 60764609])]`

### imperm 无限泡影

- 合法窗口数: `8`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=4 started=True step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=5 started=False step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=6 started=False step=link_summon
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=6 started=False step=link_summon
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=7 started=False step=fusion_summon
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=7 started=True step=fusion_summon
  - 窗口 7: prompt=SELECT_CHAIN label=`chain:0:c10045474:d0:2:0` self_idx=8 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
- 窗口 0 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-123e550c5506` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 1 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
  - 重排路线: `r25102-237a68fda5c7` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
- 窗口 2 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-57341fc890f2` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 3 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
  - 重排路线: `r25102-0f0d1c576293` 步骤 `[('link_summon', 2463794, None, 2463794, [60764609]), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 28803166]), ('activate', 49867899, 'e1', 46640168, [97651498, 28803166])]`
| 4 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 4 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-0f0d1c576293` 步骤 `[('link_summon', 2463794, None, 2463794, [60764609]), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 28803166]), ('activate', 49867899, 'e1', 46640168, [97651498, 28803166])]`
| 5 | True | False | True | True | True | False | True | 96576187 | True |
- 窗口 5 丢失标签: `['lock:continuous']`
- 窗口 5 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
- 窗口 5 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 5 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-edfdf77cb5e8` 步骤 `[('activate', 49867899, 'e1', 28143384, [97651498, 28803166]), ('trigger', 28143384, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [49867899])]`
| 6 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 6 丢失标签: `['lock:continuous']`
- 窗口 6 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'grave:bounce': True}`
- 窗口 6 降低的单位数: `{'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-1e7c1c10bf23` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899])]`
| 7 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 7 丢失标签: `['lock:continuous']`
- 窗口 7 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 7 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 7 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-059dec80c061` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [46640168, 60764609])]`

### ghost_ogre 幽鬼兔

- 合法窗口数: `2`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c59438930:d0:2:0` self_idx=4 started=True step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c59438930:d0:2:0` self_idx=7 started=True step=fusion_summon

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
- 窗口 0 降低的单位数: `{'value:next_turn': True, 'value:recycle': True, 'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-27e07ce3bccc` 步骤 `[]`
| 1 | True | True | False | True | True | False | False | 96576187 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:bounce']` `{'grave:bounce': True, 'value:followup': True}`
- 窗口 1 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 1 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-9d0d3ac8cd9c` 步骤 `[('link_summon', 2463794, None, 2463794, [46640168]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 60764609]), ('trigger', 46640168, 'e1', None, None)]`

### dd_crow D.D.乌鸦

- 合法窗口数: `10`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=1 started=False step=trigger
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=3 started=True step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=4 started=True step=trigger
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=5 started=False step=activate
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=6 started=False step=link_summon
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=6 started=False step=link_summon
  - 窗口 7: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=7 started=False step=fusion_summon
  - 窗口 8: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=7 started=True step=fusion_summon
  - 窗口 9: prompt=SELECT_CHAIN label=`chain:0:c24508238:d392131808:2:0` self_idx=8 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
  - 重排路线: `r25102-304fb23db0f4` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 1 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
  - 重排路线: `r25102-304fb23db0f4` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 2 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:bounce', 'grave:send']` `{}`
- 窗口 2 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-5d3076fc681f` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 28803166]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 3 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `['grave:bounce', 'grave:send']` `{}`
  - 重排路线: `r25102-3f3b1cf3ccce` 步骤 `[('activate', 60764609, 'e3', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [60764609, 46640168]), ('activate', 49867899, 'e1', 28143384, [60764609, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 4 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
  - 重排路线: `r25102-237a68fda5c7` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 5 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 5 丢失标签: `['lock:continuous']`
- 窗口 5 新得标签/单位: `['grave:bounce']` `{'grave:bounce': True, 'value:followup': True}`
  - 重排路线: `r25102-c1080f12c115` 步骤 `[('link_summon', 2463794, None, 2463794, [28803166]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 60764609]), ('trigger', 46640168, 'e1', None, None)]`
| 6 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 6 丢失标签: `['lock:continuous']`
- 窗口 6 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
  - 重排路线: `r25102-8dfbe44ce896` 步骤 `[('link_summon', 2463794, None, 2463794, [60764609]), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 28803166]), ('activate', 49867899, 'e1', 46640168, [2463794, 28803166])]`
| 7 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 7 丢失标签: `['lock:continuous']`
- 窗口 7 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 7 降低的单位数: `{'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-e5beb7e576ff` 步骤 `[('activate', 49867899, 'e1', 46640168, [97651498, 28803166]), ('link_summon', 2463794, None, 2463794, [49867899]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [46640168, 60764609])]`
| 8 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 8 丢失标签: `['lock:continuous']`
- 窗口 8 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 8 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 8 语义未知/限制: `['pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-059dec80c061` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [46640168, 60764609])]`
| 9 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 9 丢失标签: `['lock:continuous']`
- 窗口 9 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 9 降低的单位数: `{'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-059dec80c061` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [46640168, 60764609])]`

### ghost_belle 屋敷童

- 合法窗口数: `3`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c73642296:d1178276736:2:0` self_idx=1 started=False step=trigger
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c73642296:d1178276736:2:0` self_idx=6 started=False step=link_summon
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c73642296:d1178276736:2:0` self_idx=7 started=True step=fusion_summon

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | True | False | False | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
- 窗口 0 降低的单位数: `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}` tradeoff=False
  - 重排路线: `r25102-8888b5f4f4bc` 步骤 `[('normal_summon', 96576187, None, None, None), ('link_summon', 2463794, None, 2463794, [96576187]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 1 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'grave:bounce': True}`
  - 重排路线: `r25102-769df6059a50` 步骤 `[('link_summon', 2463794, None, 2463794, [28803166])]`
| 2 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'grave:bounce': True}`
- 窗口 2 降低的单位数: `{'lock:continuous': True}` tradeoff=False
  - 重排路线: `r25102-1e7c1c10bf23` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899])]`

### droll 小丑与锁鸟

- 合法窗口数: `1`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c94145021:d1506320336:2:0` self_idx=1 started=False step=trigger

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
  - 重排路线: `r25102-123e550c5506` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`

### nibiru 原始生命态 尼比鲁

- 合法窗口数: `3`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c27204311:d435268976:2:0` self_idx=7 started=False step=fusion_summon
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c27204311:d435268976:2:0` self_idx=7 started=True step=fusion_summon
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c27204311:d435268976:2:0` self_idx=8 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | True | True | True | True | False | True | 96576187 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce']` `{'grave:bounce': True, 'value:followup': True}`
- 窗口 0 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 0 语义未知/限制: `['opponent_nibiru_on_field_unmodeled']`
  - 重排路线: `r25102-27e07ce3bccc` 步骤 `[]`
| 1 | True | True | False | True | True | False | True | 96576187 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:bounce']` `{'grave:bounce': True, 'value:followup': True}`
- 窗口 1 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 1 语义未知/限制: `['opponent_nibiru_on_field_unmodeled', 'pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-9d0d3ac8cd9c` 步骤 `[('link_summon', 2463794, None, 2463794, [46640168]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [96576187, 60764609]), ('trigger', 46640168, 'e1', None, None)]`
| 2 | True | True | False | True | True | False | False | 96576187 | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:bounce']` `{'grave:bounce': True}`
- 窗口 2 降低的单位数: `{'value:next_turn': True, 'value:recycle': True, 'lock:continuous': True}` tradeoff=False
- 窗口 2 语义未知/限制: `['opponent_nibiru_on_field_unmodeled', 'pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-27e07ce3bccc` 步骤 `[]`

### maxx_c 增殖的G

- 合法窗口数: `13`；扫描ok=`True`
  - 窗口 0: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=False step=activate
  - 窗口 1: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=False step=activate
  - 窗口 2: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=0 started=True step=activate
  - 窗口 3: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=1 started=False step=trigger
  - 窗口 4: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=1 started=False step=trigger
  - 窗口 5: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=3 started=True step=activate
  - 窗口 6: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=4 started=True step=trigger
  - 窗口 7: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=5 started=False step=activate
  - 窗口 8: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=6 started=False step=link_summon
  - 窗口 9: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=6 started=False step=link_summon
  - 窗口 10: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=7 started=False step=fusion_summon
  - 窗口 11: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=7 started=True step=fusion_summon
  - 窗口 12: prompt=SELECT_CHAIN label=`chain:0:c23434538:d374952608:2:0` self_idx=8 started=False step=None

| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | True | False | False | True | True | False | True | 96576187,98567237 | True |
- 窗口 0 丢失标签: `['lock:continuous']`
- 窗口 0 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True, 'value:followup': True}`
- 窗口 0 增殖的G抽牌压力估计: `2`
- 窗口 0 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-94c02bbfa28d` 步骤 `[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609])]`
| 1 | True | False | False | True | True | False | True | 96576187,98567237 | True |
- 窗口 1 丢失标签: `['lock:continuous']`
- 窗口 1 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True, 'value:followup': True}`
- 窗口 1 增殖的G抽牌压力估计: `2`
- 窗口 1 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-94c02bbfa28d` 步骤 `[('activate', 98567237, 'e1', None, None), ('trigger', 97651498, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609])]`
| 2 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 2 丢失标签: `['lock:continuous']`
- 窗口 2 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
- 窗口 2 增殖的G抽牌压力估计: `2`
- 窗口 2 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-123e550c5506` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 3 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 3 丢失标签: `['lock:continuous']`
- 窗口 3 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
- 窗口 3 增殖的G抽牌压力估计: `2`
- 窗口 3 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-123e550c5506` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 4 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 4 丢失标签: `['lock:continuous']`
- 窗口 4 新得标签/单位: `['grave:bounce', 'grave:send']` `{'grave:bounce': True}`
- 窗口 4 增殖的G抽牌压力估计: `2`
- 窗口 4 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-123e550c5506` 步骤 `[('link_summon', 2463794, None, 2463794, [97651498]), ('activate', 2463794, 'e1', None, None), ('trigger', 28803166, 'e1', None, None), ('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 46640168, [97651498, 60764609])]`
| 5 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 5 丢失标签: `['lock:continuous']`
- 窗口 5 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
- 窗口 5 增殖的G抽牌压力估计: `1`
- 窗口 5 语义未知/限制: `['draw_pressure_not_self_resource_change', 'pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-237a68fda5c7` 步骤 `[('activate', 98567237, 'e2', 46640168, [96576187, 28803166]), ('trigger', 46640168, 'e1', None, None), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [46640168, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 46640168]), ('trigger', 28143384, 'e1', None, None)]`
| 6 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 6 丢失标签: `['lock:continuous']`
- 窗口 6 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
- 窗口 6 增殖的G抽牌压力估计: `1`
- 窗口 6 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-57341fc890f2` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 7 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 7 丢失标签: `['lock:continuous']`
- 窗口 7 新得标签/单位: `['grave:bounce', 'grave:send']` `{'value:followup': True, 'grave:bounce': True}`
- 窗口 7 增殖的G抽牌压力估计: `1`
- 窗口 7 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-57341fc890f2` 步骤 `[('activate', 60764609, 'e3', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 60764609]), ('activate', 49867899, 'e1', 28143384, [97651498, 60764609]), ('trigger', 28143384, 'e1', None, None)]`
| 8 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 8 丢失标签: `['lock:continuous']`
- 窗口 8 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 8 增殖的G抽牌压力估计: `2`
- 窗口 8 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-0f0d1c576293` 步骤 `[('link_summon', 2463794, None, 2463794, [60764609]), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 28803166]), ('activate', 49867899, 'e1', 46640168, [97651498, 28803166])]`
| 9 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 9 丢失标签: `['lock:continuous']`
- 窗口 9 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 9 增殖的G抽牌压力估计: `2`
- 窗口 9 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-0f0d1c576293` 步骤 `[('link_summon', 2463794, None, 2463794, [60764609]), ('activate', 2463794, 'e1', None, None), ('link_summon', 49867899, None, 49867899, [28803166, 28803166]), ('activate', 49867899, 'e1', 46640168, [97651498, 28803166])]`
| 10 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 10 丢失标签: `['lock:continuous']`
- 窗口 10 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True}`
- 窗口 10 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 10 增殖的G抽牌压力估计: `1`
- 窗口 10 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-edfdf77cb5e8` 步骤 `[('activate', 49867899, 'e1', 28143384, [97651498, 28803166]), ('trigger', 28143384, 'e1', None, None), ('link_summon', 2463794, None, 2463794, [49867899])]`
| 11 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 11 丢失标签: `['lock:continuous']`
- 窗口 11 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 11 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 11 增殖的G抽牌压力估计: `1`
- 窗口 11 语义未知/限制: `['draw_pressure_not_self_resource_change', 'pending_trigger_prompt_after_chain_not_in_snapshot']`
  - 重排路线: `r25102-059dec80c061` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [46640168, 60764609])]`
| 12 | True | False | False | True | True | False | True | 96576187 | True |
- 窗口 12 丢失标签: `['lock:continuous']`
- 窗口 12 新得标签/单位: `['grave:bounce']` `{'value:followup': True, 'value:next_turn': True, 'value:recycle': True, 'grave:bounce': True}`
- 窗口 12 降低的单位数: `{'lock:continuous': True}` tradeoff=False
- 窗口 12 增殖的G抽牌压力估计: `1`
- 窗口 12 语义未知/限制: `['draw_pressure_not_self_resource_change']`
  - 重排路线: `r25102-059dec80c061` 步骤 `[('link_summon', 2463794, None, 2463794, [49867899]), ('activate', 2463794, 'e1', None, None), ('activate', 98567237, 'e2', 46640168, [46640168, 60764609])]`

## 关键结论

- 增殖的G：合法窗口存在，处理后自身资源/墓地/通召不一定改变；其代价是后续每次特殊召唤让对手抽1张，属于抽牌压力，不能当作普通一次干扰。
- 其余手坑：逐窗口记录真实引擎快照，再以该快照为起点从零重求解，所有已消耗资源不补回。
