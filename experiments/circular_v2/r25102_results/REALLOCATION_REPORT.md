# 目标角色重分配推广（R25.10.2 P4）

- 基础手牌: `[98567237, 32864, 487395, 549481, 732302]`；目标候选由动作 move filter + 具体卡组查询得到，不使用卡号硬编码。
- 基础求解: status=`DEPTH_BOUNDED` tags=`['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle']`

| 角色 | 来源卡/效果 | 目标 | 候选数 | 上手后状态 | 上手后标签 |
|---|---|---|---|---|---|
| special_from_deck | 2463794 刻魔的镇魂棺/e1 | 28803166 红泪之魔 落泪 | 3 | BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |
| search_to_hand | 19000848 夜明之光 布幽/e2 | 71593652 天国之乱 | 1 | DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |
| revive_from_grave | 46640168 刻魔 落泪之日/e1 | 97651498 魔轰神 路里 | 4 | BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |
| recycle_to_hand | 46640168 刻魔 落泪之日/e1 | 28803166 红泪之魔 落泪 | 4 | BUDGET_EXHAUSTED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] |

## 仪式素材/未覆盖角色

- 扫描结果: `{"ritual_move_ops_in_scanned_deck_actions": [], "note": "ritual material reallocation not applicable if empty"}`
- 额外使用副本限制见 TARGET_IN_HAND_REPORT.md 的 extra_copy_check；多候选目标由 candidate_count 与上手后标签共同给出。
