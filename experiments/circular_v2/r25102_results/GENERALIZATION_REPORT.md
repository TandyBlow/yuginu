# 跨主题真实卡组迁移（R25.10.2 P14）

- 算法冻结参数: `{"max_depth": 7, "max_expansions": 260, "time_limit": 7.0, "route_cap": 2, "sample_seed": 25102, "inert_mode": "none-opt-in-only"}`
- 冻结文件数: `38`
- 未使用卡号特判；YDK 只读输入；手牌为固定种子确定性抽样。

## zhanji
- main=40 extra=14 unique_main=25 deck_id=`c47fecc517d2`
- 静态首个未支持动作: `{"cid": 3723262, "name": "男巫@火灵天星", "eid": "e1", "kind": "ignition", "unmodeled": ["req:player_affected"]}`

- 手牌0 `[36521307, 42141493, 65681983, 86605184, 89558743]`: status=`BUDGET_EXHAUSTED` states=`637` tags=`['hand:rip', 'negate:effect', 'removal:banish', 'value:followup', 'value:next_turn', 'value:recycle']` 多动作路线=True 保存通召路线=1 检索目标=[14025912] 素材变化=[] 手牌使用=[36521307, 42141493, 86605184] 未用=[65681983, 89558743]
  - 干扰测试: verified=`False` offers=`None` post=`None` replan=`null`
  - 首个引擎区域差异（未支持规则）: `{"hand": {"model": {"14025912": 1, "42141493": 1, "65681983": 1, "86605184": 1, "89558743": 1}, "engine": {"42141493": 1, "65681983": 1, "86605184": 1, "89558743": 1}}}`
- 手牌1 `[14025912, 36521307, 42141493, 59438930, 89558743]`: status=`BUDGET_EXHAUSTED` states=`652` tags=`['grave:send', 'hand:rip', 'negate:effect', 'removal:banish', 'removal:destroy', 'removal:send_grave', 'value:followup', 'value:next_turn', 'value:recycle']` 多动作路线=True 保存通召路线=1 检索目标=[87804365] 素材变化=[{'target': '85692042', 'material_sets': [[27182739, 36521307], [27182739, 42141493]]}] 手牌使用=[14025912, 36521307, 42141493, 59438930] 未用=[89558743]
- 手牌2 `[14558127, 20455229, 25311006, 30118811, 42141493]`: status=`BUDGET_EXHAUSTED` states=`680` tags=`['negate:effect', 'protect:replace', 'removal:banish', 'value:followup', 'value:next_turn', 'value:recycle']` 多动作路线=True 保存通召路线=0 检索目标=[3723262] 素材变化=[] 手牌使用=[14558127, 20455229, 25311006, 30118811, 42141493] 未用=[]

## yaosheng
- main=40 extra=14 unique_main=19 deck_id=`d0c8c3e72936`
- 静态首个未支持动作: `{"cid": 9742784, "name": "喷气同调士", "eid": "e1", "kind": "trigger_optional", "unmodeled": ["req:event_reason"]}`

- 手牌0 `[14558127, 24092792, 59438930, 59581480, 94145021]`: status=`EXHAUSTED_COMPLETE` states=`4` tags=`['grave:send', 'removal:destroy', 'removal:send_grave']` 多动作路线=False 保存通召路线=1 检索目标=[] 素材变化=[] 手牌使用=[14558127, 59438930, 94145021] 未用=[24092792, 59581480]
  - 干扰测试: verified=`True` offers=`0` post=`no_legal_window` replan=`null`
- 手牌1 `[23434538, 25661743, 56651978, 59581480, 94145021]`: status=`EXHAUSTED_COMPLETE` states=`33` tags=`['grave:banish', 'grave:send', 'lock:restriction', 'value:followup', 'value:next_turn', 'value:recycle']` 多动作路线=True 保存通召路线=1 检索目标=[97556336] 素材变化=[] 手牌使用=[23434538, 25661743, 94145021] 未用=[56651978, 59581480]
- 手牌2 `[9742784, 10266279, 70088809, 94145021, 97556336]`: status=`EXHAUSTED_COMPLETE` states=`7` tags=`['value:followup', 'value:next_turn', 'value:recycle']` 多动作路线=False 保存通召路线=0 检索目标=[] 素材变化=[] 手牌使用=[9742784, 94145021, 97556336] 未用=[10266279, 70088809]

## icebarrier_40
- main=40 extra=15 unique_main=18 deck_id=`dabb7888d6a9`
- 静态首个未支持动作: `{"cid": 17197110, "name": "抵达冰结界的晴岚", "eid": "e1", "kind": "activate", "unmodeled": ["procedural:need:GetMZoneCount"]}`

- 手牌0 `[9396662, 17197110, 18482591, 56704140, 84206435]`: status=`BUDGET_EXHAUSTED` states=`1224` tags=`['removal:bounce', 'removal:destroy', 'value:draw', 'value:followup', 'value:next_turn', 'value:recycle']` 多动作路线=True 保存通召路线=0 检索目标=[18319762, 44308317] 素材变化=[] 手牌使用=[9396662, 17197110, 18482591, 56704140, 84206435] 未用=[]
  - 干扰测试: verified=`False` offers=`None` post=`None` replan=`null`
  - 首个引擎区域差异（未支持规则）: `{"hand": {"model": {"9396662": 1, "17197110": 1, "18482591": 1, "56704140": 1}, "engine": {"17197110": 1, "18482591": 1, "56704140": 1}}, "mzone": {"model": {"32991027": 1}, "engine": {"18319762": 1, "9396662": 1}}, "grave": {"model": {"9396662": 1}, "engine": {"9396662": 1, "84206435": 1}}, "removed": {"model": {"18319762": 1, "84206435": 1}, "engine": {}}}`
- 手牌1 `[9396662, 18482591, 23950192, 44877690, 82498947]`: status=`EXHAUSTED_COMPLETE` states=`7` tags=`['removal:bounce', 'value:followup']` 多动作路线=False 保存通召路线=1 检索目标=[] 素材变化=[] 手牌使用=[9396662, 18482591, 23950192, 44877690, 82498947] 未用=[]
- 手牌2 `[18482591, 44877690, 50032342, 56704140, 90311614]`: status=`EXHAUSTED_COMPLETE` states=`212` tags=`['removal:bounce', 'removal:destroy', 'value:draw', 'value:followup', 'value:next_turn', 'value:recycle']` 多动作路线=False 保存通召路线=1 检索目标=[] 素材变化=[] 手牌使用=[18482591, 44877690, 50032342, 56704140, 90311614] 未用=[]

## vs
- main=40 extra=15 unique_main=24 deck_id=`982a576df35e`
- 静态首个未支持动作: `{"cid": 2061963, "name": "No.104 假面魔蹈士 闪光", "eid": "e1", "kind": "quick", "unmodeled": ["req:chain_check", "req:event_reason"]}`

- 手牌0 `[23434538, 28642461, 54562327, 55688914, 73642296]`: status=`EXHAUSTED_COMPLETE` states=`3` tags=`['removal:bounce', 'value:followup']` 多动作路线=False 保存通召路线=1 检索目标=[] 素材变化=[] 手牌使用=[23434538, 73642296] 未用=[28642461, 54562327, 55688914]
  - 干扰测试: verified=`True` offers=`0` post=`no_legal_window` replan=`null`
- 手牌1 `[14558128, 29302858, 47960073, 64612053, 73642296]`: status=`DEPTH_BOUNDED` states=`97` tags=`['grave:banish', 'hand:rip', 'protect:destroy', 'removal:banish', 'value:draw', 'value:followup']` 多动作路线=True 保存通召路线=0 检索目标=[] 素材变化=[] 手牌使用=[14558128, 29302858, 64612053, 73642296] 未用=[47960073]
- 手牌2 `[14558128, 29280200, 73642296, 92248362, 93156774]`: status=`EXHAUSTED_COMPLETE` states=`36` tags=`['grave:send', 'removal:bounce', 'value:followup']` 多动作路线=True 保存通召路线=0 检索目标=[35550352, 91073013] 素材变化=[] 手牌使用=[14558128, 29280200, 73642296, 93156774] 未用=[92248362]

## 目标上手反事实

- ti_zhanji|h0: status=`BUDGET_EXHAUSTED` tags=`['negate:effect', 'removal:banish', 'value:followup', 'value:next_turn', 'value:recycle']` routes=`2`
- ti_yaosheng|h1: status=`EXHAUSTED_COMPLETE` tags=`['grave:banish', 'grave:send', 'lock:restriction', 'value:followup', 'value:next_turn', 'value:recycle']` routes=`2`
- ti_icebarrier_40|h0: status=`BUDGET_EXHAUSTED` tags=`['removal:bounce', 'removal:destroy', 'value:draw', 'value:followup', 'value:next_turn', 'value:recycle']` routes=`2`
- ti_vs|h2: status=`EXHAUSTED_COMPLETE` tags=`['grave:send', 'removal:bounce', 'value:followup']` routes=`2`

## 限制

- 真实 YDK 采样每副仅 3 手；未发现路线不等于卡组不可玩。
- 真实引擎直接搜索未实现；验证/干扰使用真实引擎 replay + 快照重建。
- 未找到 Rescue-ACE YDK，使用 vs.ydk 作为第四类机制卡组。
