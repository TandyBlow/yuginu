# 路线替换实验（P7 A–K）

输入：`r2510-2ff7ebb1cbe0`；不预设替换怪兽，候选来自检索过滤器全集：
- 候选数：60；路线成功：96；引擎验证：88；耗时：43.35s

| 实验 | 目标 | 已验证 | 引擎拒绝 |
|---|---|---|---|
| A | 保留镇魂棺在场 | 0 | 0 |
| B | 保留红泪已召唤且锻冶师可用 | 0 | 0 |
| C | 保留大圣棺已召唤 | 88 | 8 |
| D | 保留大气吸收者已召唤 | 88 | 8 |
| E | 保留天国之乱在手 | 88 | 8 |
| F | 禁止通常召唤 | 4 | 0 |
| G | 禁止额外起手卡 | 2 | 0 |
| H | 同时禁止通常召唤与额外起手卡 | 2 | 0 |
| I | 减少主卡组组件 | 0 | 0 |
| J | 减少额外卡组组件 | 0 | 0 |
| K | 保留原有全部能力并新增至少一项能力 | 0 | 0 |

## 各实验前几条路线

- C `r25101-6a5b808baffe` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- C `r25101-c4908f9f4d36` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- D `r25101-6a5b808baffe` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- D `r25101-c4908f9f4d36` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- E `r25101-6a5b808baffe` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- E `r25101-c4908f9f4d36` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- F `r25101-6a5b808baffe` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- F `r25101-c4908f9f4d36` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- G `r25101-6a5b808baffe` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- G `r25101-c4908f9f4d36` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- H `r25101-6a5b808baffe` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE
- H `r25101-c4908f9f4d36` open=1 normal=False better=['fixed_opening_cards', 'normal_used', 'opening_slots', 'typed_slots'] worse=['grave_count'] eq=NONE

## 引擎拒绝的抽象成功替换

- `r25101-42b11ea6eff8` candidate=29251488(新式魔厨的料理长) search=[29251488] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']
- `r25101-5b1041abfbf5` candidate=22617205(觉星辉士-神数蝇王) search=[22617205] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']
- `r25101-62dd81f709f5` candidate=22617205(觉星辉士-神数蝇王) search=[22617205] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']
- `r25101-739d277c3159` candidate=57624336(古怪恶魔) search=[57624336] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']
- `r25101-8b071844ac48` candidate=30432463(恶魔之声) search=[30432463] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']
- `r25101-a53dd718228e` candidate=30432463(恶魔之声) search=[30432463] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']
- `r25101-b635eb6ec60d` candidate=57624336(古怪恶魔) search=[57624336] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']
- `r25101-db5430f6a2f0` candidate=29251488(新式魔厨的料理长) search=[29251488] mismatch=plan_step_not_offered step={'op': 'activate', 'card': 19000848, 'effect': 'e2', 'search': [71593652]} available=['to_ep', 'shuffle_hand']

拒绝根因（人工核对）：以上候选均为灵摆怪兽（29251488/22617205/57624336/30432463）。灵摆怪兽从场上作为融合/连接素材送墓时进入额外卡组表侧，而非墓地；形式状态转换未建模该去向，后缀中依赖墓地的步骤在真实引擎不被提供（布幽②不在引擎动作列表）。这属于 `UNSUPPORTED` 语义缺口在真实引擎中的暴露，不是随机失败。

## 路里路线（1卡/无通召）

- `r25101-6a5b808baffe` open=1 normal=False zones={'hand': {'71593652': 1}, 'field': {'49867899': 1, '28143384': 1}, 'grave': {'98567237': 1, '28803166': 1, '19000848': 1}, 'banished': {}, 'szone': {}}
- `r25101-c4908f9f4d36` open=1 normal=False zones={'hand': {'71593652': 1}, 'field': {'49867899': 1, '28143384': 1}, 'grave': {'98567237': 1, '28803166': 1, '19000848': 1}, 'banished': {}, 'szone': {}}

### 取舍

- 路里替换魏丝：起手 2→1，通常召唤 True→False；终场 field/hand 相同。
- 但路里路线失去墓地镇魂棺（被锻冶师③返回额外），原路线保留的 `grave:2463794` 缺失；
  该差异使严格能力支配不成立，并影响红泪③对手回合与天国之乱①。
- 实验 A/B/I/J/K 在当前 61 候选与同一后缀下未产生额外严格支配路线。
