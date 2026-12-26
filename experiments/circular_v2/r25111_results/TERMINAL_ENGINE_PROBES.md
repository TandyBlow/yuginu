# 引擎终场探针（R25.11.1 P2/P12）

## 凯撒 79559912 素材消耗与无效次数

- 初始素材: `[28143384, 46640168]`；ok=`True`。
- 第1次 Monster Reborn: reborn_offered=True, caesar_offered=True, negated=True, 剩余素材=[46640168], events=[('chain_activate', 83764718), ('chain_activate', 79559912), ('chain_negated', None), ('chain_solved', None)]
- 第2次 Monster Reborn: reborn_offered=True, caesar_offered=True, negated=True, 剩余素材=[], events=[('chain_activate', 83764718), ('chain_activate', 79559912), ('chain_negated', None), ('chain_solved', None)]
- 第3次 Monster Reborn: reborn_offered=True, caesar_offered=False, negated=False, 剩余素材=[], events=[('chain_activate', 83764718), ('chain_solved', None)]

## 大圣棺装备保护与失效

- 路线: `r25102-5d5a32d8a406`；初始区域={'field': [11464648], 'szone': [49867899], 'grave': [60764609, 60764609, 28803166], 'hand': [83764718, 5318639, 83764718, 89631139]}。
- reborn_with_equip: veiler_offered=True, veiler_targets=['select:c60764609@p0:4:1'], targets_desirae=False, events=[('chain_activate', 83764718), ('chain_solved', None), ('chain_activate', 97268402), ('chain_solved', None)]
- mst_remove_equip: veiler_offered=True, veiler_targets=[], targets_desirae=None, events=[('chain_activate', 5318639), ('chain_solved', None)]
- reborn_without_equip: veiler_offered=True, veiler_targets=['select:c11464648@p0:4:0'], targets_desirae=True, events=[('chain_activate', 83764718), ('chain_activate', 97268402), ('chain_solved', None), ('chain_solved', None)]

- 结论: 装备在场时对方 Veiler 只能选择场上的其他怪兽；MST 破坏装备后 Veiler 可选择赫赫君王，证明 protect:target 的对象限制与装备去除后的能力恢复均与引擎一致。

