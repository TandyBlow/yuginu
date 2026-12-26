# 废件/重复/卡手状态分类（R25.10.2 P6）

- 状态可重叠，A-L 含义：`{"A": "完全无法使用", "B": "普通手牌代价", "C": "指定类型代价", "D": "自身效果参与展开", "E": "其他卡参与展开", "F": "保留为对方回合干扰", "G": "保留为后续回合资源", "H": "自然上手使原路线失效但存在替代路线", "I": "使全部已知有效路线失效", "J": "重复上手引发同名次数/资源竞争", "K": "上手后释放检索/堆墓/特召名额", "L": "当前预算下未找到用途"}`
- 预算: `{"expansions": 350, "time_limit": 8.0}`；预算内未找到用途标 L，不直接断言无用。

## 分类结果

| case | 状态 | 理由 | 事实 |
|---|---|---|---|
| rich_98567237 | D,J | 自身发动/触发/通召进入路线; 重复上手第二张未被使用或单位数降低 | {"activate": 4, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 0, "materials": 0, "targets": 0, "other_used": 0, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": false} |
| rich_96576187 | E,G,J | 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留; 重复上手第二张未被使用或单位数降低 | {"activate": 0, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 1, "materials": 1, "targets": 0, "other_used": 2, "cost_filtered": false, "final_hand": true, "final_field": false, "final_grave": true} |
| rich_97651498 | D,E,G,H,J,K | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留; 对照从卡组使用该卡，上手后改走替代路线; 上手后检索对象/名额释放给其他卡; 重复上手第二张未被使用或单位数降低 | {"activate": 0, "trigger": 2, "normal": 0, "discard": 2, "cost": 0, "search": 0, "materials": 2, "targets": 0, "other_used": 4, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": true} |
| nat_98567237 | D,G | 自身发动/触发/通召进入路线; 终场仍作为后续回合资源保留 | {"activate": 2, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 0, "materials": 0, "targets": 0, "other_used": 0, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": true} |
| nat_60764609 | D,E | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与 | {"activate": 4, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 0, "materials": 4, "targets": 2, "other_used": 6, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": false} |
| nat_97651498 | D,E | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与 | {"activate": 0, "trigger": 0, "normal": 2, "discard": 0, "cost": 0, "search": 0, "materials": 4, "targets": 0, "other_used": 4, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": false} |
| nat_96576187 | D,E,G | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留 | {"activate": 0, "trigger": 0, "normal": 1, "discard": 0, "cost": 0, "search": 0, "materials": 1, "targets": 0, "other_used": 1, "cost_filtered": false, "final_hand": true, "final_field": false, "final_grave": true} |
| nat_28803166 | D,E,G | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留 | {"activate": 0, "trigger": 2, "normal": 2, "discard": 0, "cost": 0, "search": 0, "materials": 2, "targets": 0, "other_used": 2, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": true} |
| nat_19000848 | D,G | 自身发动/触发/通召进入路线; 终场仍作为后续回合资源保留 | {"activate": 0, "trigger": 0, "normal": 1, "discard": 0, "cost": 0, "search": 0, "materials": 0, "targets": 0, "other_used": 0, "cost_filtered": false, "final_hand": true, "final_field": true, "final_grave": false} |
| nat_71593652 | A | 穷尽所有可达状态从未使用 | {"activate": 0, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 0, "materials": 0, "targets": 0, "other_used": 0, "cost_filtered": false, "final_hand": true, "final_field": false, "final_grave": false} |
| dup2_98567237 | D,G | 自身发动/触发/通召进入路线; 终场仍作为后续回合资源保留 | {"activate": 2, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 0, "materials": 0, "targets": 0, "other_used": 0, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": true} |
| dup2_60764609 | D,E,G | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留 | {"activate": 2, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 0, "materials": 2, "targets": 1, "other_used": 3, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": true} |
| dup2_97651498 | D,E,G | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留 | {"activate": 0, "trigger": 0, "normal": 2, "discard": 0, "cost": 0, "search": 0, "materials": 5, "targets": 0, "other_used": 5, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": true} |
| dup2_96576187 | D,E,G | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留 | {"activate": 0, "trigger": 0, "normal": 2, "discard": 0, "cost": 0, "search": 0, "materials": 3, "targets": 0, "other_used": 3, "cost_filtered": false, "final_hand": true, "final_field": false, "final_grave": true} |
| dup2_28803166 | D,E,G | 自身发动/触发/通召进入路线; 作为其他卡的检索/素材/对象/代价参与; 终场仍作为后续回合资源保留 | {"activate": 0, "trigger": 2, "normal": 2, "discard": 0, "cost": 0, "search": 0, "materials": 6, "targets": 2, "other_used": 8, "cost_filtered": false, "final_hand": false, "final_field": false, "final_grave": true} |
| dup2_19000848 | D,G | 自身发动/触发/通召进入路线; 终场仍作为后续回合资源保留 | {"activate": 0, "trigger": 0, "normal": 1, "discard": 0, "cost": 0, "search": 0, "materials": 0, "targets": 0, "other_used": 0, "cost_filtered": false, "final_hand": true, "final_field": true, "final_grave": false} |
| dup2_71593652 | A,J | 穷尽所有可达状态从未使用; 两张上手至少一张在预算内从未使用 | {"activate": 0, "trigger": 0, "normal": 0, "discard": 0, "cost": 0, "search": 0, "materials": 0, "targets": 0, "other_used": 0, "cost_filtered": false, "final_hand": true, "final_field": false, "final_grave": false} |

## 自然上手 vs 卡组保留 vs 不在卡组

| 组件 | 上手状态 | 上手标签/单位 | 卡组保留标签/单位 | 不在卡组状态 |
|---|---|---|---|---|
| 98567237 刻魔的咏圣 | DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] / {'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1, 'lock:continuous': 1} | [] / {} | EXHAUSTED_COMPLETE |
| 60764609 刻印群魔的刻魔锻冶师 | DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] / {'value:followup': 2, 'value:next_turn': 1, 'value:recycle': 1, 'grave:bounce': 1, 'lock:continuous': 1} | [] / {} | EXHAUSTED_COMPLETE |
| 97651498 魔轰神 路里 | DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] / {'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1, 'lock:continuous': 1} | [] / {} | EXHAUSTED_COMPLETE |
| 96576187 光道恶魔 魏丝 | DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] / {'value:next_turn': 1, 'value:recycle': 1, 'lock:continuous': 1} | [] / {} | EXHAUSTED_COMPLETE |
| 28803166 红泪之魔 落泪 | DEPTH_BOUNDED | ['grave:bounce', 'grave:send', 'value:followup', 'value:next_turn', 'value:recycle'] / {'grave:bounce': 1, 'value:followup': 2, 'value:next_turn': 1, 'value:recycle': 1} | [] / {} | EXHAUSTED_COMPLETE |
| 19000848 夜明之光 布幽 | EXHAUSTED_COMPLETE | ['negate:effect', 'protect:destroy', 'value:followup', 'value:next_turn', 'value:recycle'] / {'protect:destroy': 1} | [] / {} | EXHAUSTED_COMPLETE |
| 71593652 天国之乱 | EXHAUSTED_COMPLETE | ['value:next_turn', 'value:recycle'] / {} | [] / {} | EXHAUSTED_COMPLETE |

## 实体替换（同手牌大小）

| 替换 | 新得标签 | 丢失标签 | 旧单位 | 新单位 |
|---|---|---|---|---|
| 96576187_to_97651498 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 3, "value:next_turn": 3, "value:recycle": 3} |
| 97651498_to_96576187 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 3, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} |
| 96576187_to_60764609 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 3, "value:next_turn": 3, "value:recycle": 3} |
| 96576187_to_28803166 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} |
| 96576187_to_19000848 | ['negate:effect', 'protect:destroy'] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"negate:effect": 1, "protect:destroy": 1, "value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} |
| 97651498_to_28803166 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} |
| 98567237_to_60764609 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} |
| 98567237_to_28803166 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"grave:bounce": 1, "value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "lock:continuous": 1} |
| 60764609_to_96576187 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 3, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} |
| 28803166_to_96576187 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"value:followup": 3, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} |
| 19000848_to_71593652 | [] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"grave:bounce": 1, "value:followup": 3, "value:next_turn": 3, "value:recycle": 3} |
| 71593652_to_19000848 | ['negate:effect', 'protect:destroy'] | [] | {"value:followup": 4, "value:next_turn": 3, "value:recycle": 3, "grave:bounce": 1} | {"negate:effect": 1, "protect:destroy": 1, "value:followup": 3, "value:next_turn": 3, "value:recycle": 3} |

## 注意

- 分类只记录预算内可证事实；重复/自然上手结论来自具体手牌与具体卡组副本数反事实，不外推到任意 40 卡构筑。
- 预算耗尽时只标 L（未找到用途），不标 A（完全无法使用）。
