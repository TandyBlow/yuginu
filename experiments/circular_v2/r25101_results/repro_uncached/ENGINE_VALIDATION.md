# 真实引擎验证记录（P10）

所有验证由真实 ocgcore（R17 回放）从空场空墓、合法 40 张主卡测试牌组与5 张起手开始，连续执行整条路线；填充卡单独绑定为中性通常怪兽，不参与搜索/特召/素材/连招，并至少测试两个填充变体。

## 已证路线（14 条）

- `r2510-26ef4285642a`：ok=True，路线=2card_typed，起手=刻魔的咏圣(98567237) + 恶魔族 光属性 非60764609[discard_effect]，终场=场上:刻魔的镇魂棺；手卡:刻魔的赞圣；墓地:刻魔的咏圣、刻印群魔的刻魔锻冶师；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_2463794': True, 'hand_35552985': True, 'grave_98567237': True, 'grave_60764609': True}]
- `r2510-c6695dddc128`：ok=True，路线=2card_typed，起手=刻魔的咏圣(98567237) + 恶魔族 光属性 非60764609[discard_effect]，终场=场上:刻魔的镇魂棺；手卡:刻魔的咏圣；墓地:刻魔的咏圣、刻印群魔的刻魔锻冶师；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_2463794': True, 'hand_98567237': True, 'grave_98567237': True, 'grave_60764609': True}]
- `r2510-eccae657fa67`：ok=True，路线=2card_typed，起手=刻魔的咏圣(98567237) + 恶魔族 光属性 非60764609[discard_effect]，终场=场上:红泪之魔 落泪；手卡:刻魔的赞圣；墓地:刻魔的咏圣、刻印群魔的刻魔锻冶师、刻魔的镇魂棺；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_28803166': True, 'hand_35552985': True, 'grave_98567237': True, 'grave_60764609': True, 'grave_2463794': True}]
- `r2510-61ff7e091f4b`：ok=True，路线=2card_typed，起手=刻魔的咏圣(98567237) + 恶魔族 光属性 非60764609[discard_effect]，终场=场上:刻印群魔的刻魔锻冶师；手卡:刻魔的赞圣；墓地:刻魔的咏圣、刻印群魔的刻魔锻冶师、刻魔的镇魂棺；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_60764609': True, 'hand_35552985': True, 'grave_98567237': True, 'grave_60764609': True, 'grave_2463794': True}]
- `r2510-87bec8e1d38f`：ok=True，路线=2card_typed，起手=刻魔的咏圣(98567237) + 恶魔族 光属性 非60764609[discard_effect]，终场=场上:刻魔的镇魂棺；手卡:刻魔的乐园；墓地:刻魔的咏圣、刻印群魔的刻魔锻冶师；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_2463794': True, 'hand_99989863': True, 'grave_98567237': True, 'grave_60764609': True}]
- `r2510-74457aeb5409`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:刻魔的镇魂棺；墓地:刻魔的咏圣、苏生栗子球；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_2463794': True, 'grave_98567237': True, 'grave_78355370': True}]
- `r2510-bdc2b3edbbe6`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:刻魔的镇魂棺；墓地:刻魔的咏圣、殿下恶魔；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_2463794': True, 'grave_98567237': True, 'grave_11248645': True}]
- `r2510-c62b1c1e56da`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:刻魔的镇魂棺；墓地:刻魔的咏圣、光道恶魔 魏丝；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_2463794': True, 'grave_98567237': True, 'grave_96576187': True}]
- `r2510-9c47dcbf0cf5`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:安全守卫者；墓地:刻魔的咏圣、苏生栗子球、连接栗子球；额外:连接栗子球、安全守卫者，option_mode=first，填充变体=2，检查=[{'field_2220237': True, 'grave_98567237': True, 'grave_78355370': True, 'grave_41999284': True}]
- `r2510-c858e5cb1271`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:安全守卫者；墓地:刻魔的咏圣、彩虹栗子球、连接栗子球；额外:连接栗子球、安全守卫者，option_mode=first，填充变体=2，检查=[{'field_2220237': True, 'grave_98567237': True, 'grave_2830693': True, 'grave_41999284': True}]
- `r2510-4aa7a19e835f`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:连接栗子球；墓地:刻魔的咏圣、彩虹栗子球；额外:连接栗子球，option_mode=first，填充变体=2，检查=[{'field_41999284': True, 'grave_98567237': True, 'grave_2830693': True}]
- `r2510-c15fbb9fa417`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:连接栗子球；墓地:刻魔的咏圣、苏生栗子球；额外:连接栗子球，option_mode=first，填充变体=2，检查=[{'field_41999284': True, 'grave_98567237': True, 'grave_78355370': True}]
- `r2510-26316a2e4257`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:刻印群魔的刻魔锻冶师；墓地:刻魔的咏圣、苏生栗子球、刻魔的镇魂棺；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_60764609': True, 'grave_98567237': True, 'grave_78355370': True, 'grave_2463794': True}]
- `r2510-5e3e9fba2b9b`：ok=True，路线=pseudo_1card_any，起手=刻魔的咏圣(98567237) + 任意手卡[discard_effect]，终场=场上:刻印群魔的刻魔锻冶师；墓地:刻魔的咏圣、殿下恶魔、刻魔的镇魂棺；额外:刻魔的镇魂棺，option_mode=first，填充变体=2，检查=[{'field_60764609': True, 'grave_98567237': True, 'grave_11248645': True, 'grave_2463794': True}]

## 被引擎拒绝的候选（未计入最终路线）

- discover 阶段失败 0 条；实验 G 允许额外卡组候选中验证通过 22/22。
- 失败类型包括：效果发动条件未建模、连接/融合素材描述未解析、可选分支与最终区域不一致、对手条件（互相连接/对方场上）等。

## 重放一致性

- 路线 `r2510-2ff7ebb1cbe0`：重复重放 ok=True，trace_equal=True，zones_equal=True，trace_len=66

## 其他真实引擎验证

- B 全池检索目标：61/61 检索成功、61/61 可丢弃刚检索卡
- C 单卡：[('r2510-39a25df858f5', True), ('r2510-463398dcf21b', True), ('r2510-24fa5d2afd23', True)]
- D_pseudo_one：[('r2510-3f8fecc3e853', True), ('r2510-71189948244f', True), ('r2510-e62e14ba2e74', True), ('r2510-0d46952cc924', True), ('r2510-40698d2ef9e2', True), ('r2510-089b26c0eb58', True)]
- F_multi_card：[]
- H_isolation：[('r2510-9c47dcbf0cf5', True)]
- J 干扰探测 `r2510-26ef4285642a`：{'n_probes': 10, 'injected': 8, 'survived': 5, 'stopped': 3, 'no_window': 2}
  - 灰流丽(14558127)：注入=True 窗口=chain:0:c14558127:d0:2:0 最终=[] ok=False
  - 效果遮蒙者(97268402)：注入=True 窗口=chain:0:c97268402:d1556294432:2:0 最终=[2463794] ok=True
  - 无限泡影(10045474)：注入=True 窗口=chain:0:c10045474:d0:2:0 最终=[2463794] ok=True
  - 幽鬼兔(59438930)：注入=False 窗口=None 最终=[2463794] ok=True
  - D.D.乌鸦(24508238)：注入=True 窗口=chain:0:c24508238:d392131808:2:0 最终=[2463794] ok=True
  - 屋敷童(73642296)：注入=True 窗口=chain:0:c73642296:d1178276736:2:0 最终=[] ok=False
  - 小丑与锁鸟(94145021)：注入=True 窗口=chain:0:c94145021:d1506320336:2:0 最终=[] ok=False
  - 原始生命态 尼比鲁(27204311)：注入=False 窗口=None 最终=[2463794] ok=True
  - 增殖的G(23434538)：注入=True 窗口=chain:0:c23434538:d374952608:2:0 最终=[2463794] ok=True
  - 欢聚友伴·茸茸长尾山雀(42141493)：注入=True 窗口=chain:0:c42141493:d674263888:2:0 最终=[2463794] ok=True
- J 干扰探测 `r2510-c6695dddc128`：{'n_probes': 10, 'injected': 8, 'survived': 5, 'stopped': 3, 'no_window': 2}
  - 灰流丽(14558127)：注入=True 窗口=chain:0:c14558127:d0:2:0 最终=[] ok=False
  - 效果遮蒙者(97268402)：注入=True 窗口=chain:0:c97268402:d1556294432:2:0 最终=[2463794] ok=True
  - 无限泡影(10045474)：注入=True 窗口=chain:0:c10045474:d0:2:0 最终=[2463794] ok=True
  - 幽鬼兔(59438930)：注入=False 窗口=None 最终=[2463794] ok=True
  - D.D.乌鸦(24508238)：注入=True 窗口=chain:0:c24508238:d392131808:2:0 最终=[2463794] ok=True
  - 屋敷童(73642296)：注入=True 窗口=chain:0:c73642296:d1178276736:2:0 最终=[] ok=False
  - 小丑与锁鸟(94145021)：注入=True 窗口=chain:0:c94145021:d1506320336:2:0 最终=[] ok=False
  - 原始生命态 尼比鲁(27204311)：注入=False 窗口=None 最终=[2463794] ok=True
  - 增殖的G(23434538)：注入=True 窗口=chain:0:c23434538:d374952608:2:0 最终=[2463794] ok=True
  - 欢聚友伴·茸茸长尾山雀(42141493)：注入=True 窗口=chain:0:c42141493:d674263888:2:0 最终=[2463794] ok=True
- J 灰流丽韧性 `r2510-26ef4285642a`：无备用=False，有备用(光道恶魔 魏丝)=False，增益=False
- J 灰流丽韧性 `r2510-c6695dddc128`：无备用=False，有备用(光道恶魔 魏丝)=False，增益=False

## 开发期引擎反馈修正（8 条）
- link_desc: parse 描述首行 包含/每只/或/setcode 条件 (48835607 等)
- summon_blocked: 拦截需灵摆指示物/非连接召唤不能特殊召唤的额外怪
- filter_match: Link/Xyz 不再把连接值/阶级当等级匹配
- fusion_parts: 从描述补全光属性/恶魔族素材条件 (大气吸收者/巴风特)
- fusion_constraints: 种族不同/相同属性/等级不同等描述约束校验
- trigger_match: 丢弃/从卡组/从手卡/融合召唤 事件条件过滤
- effect_text: 按 V2 desc_idx 取对应效果文本修复 其他 排除自身
- cost_repair: 干扰后从真实墓地状态重选合法代价与融合素材