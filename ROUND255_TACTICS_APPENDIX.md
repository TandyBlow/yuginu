# ROUND255 自动发现验证战术逐条附录

由 `tactics_db.json` 与 `incremental_experiments.json` 自动生成；数值均来自真实 ocgcore 回放/精确计算。模式 A 单独标注为已知答案回放，不计入 B/C/D。

## 1. A1_foolish_0（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：破械神 萨巴拉(41165831)、破械唱导(53417695)、愚蠢的埋葬(81439173)（cards=[41165831, 53417695, 81439173]）
- 张数要求 required_main：{'81439173': 1, '41165831': 1, '53417695': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 破械神 萨巴拉(41165831); 2. 触发效果：破械神 萨巴拉(41165831)，卡组选择 破械唱导(53417695)
- 收益/输出：['送去墓地', '盖放魔陷']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[41165831, 53417695]；可替换组件=[{'alt': 54807656, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[0]；完整回放证据 tactics_db.json entries[0].tactic.engine

## 2. A1_foolish_1（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：超级量子机舰 炎磁大母舰(10424147)、愚蠢的埋葬(81439173)、超级量子战士 黑光层(92034192)（cards=[10424147, 81439173, 92034192]）
- 张数要求 required_main：{'81439173': 1, '92034192': 1, '10424147': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 超级量子战士 黑光层(92034192); 2. 触发效果：超级量子战士 黑光层(92034192)，卡组选择 超级量子机舰 炎磁大母舰(10424147)
- 收益/输出：['送去墓地', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[92034192, 10424147]；可替换组件=[{'alt': 15721392, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[1]；完整回放证据 tactics_db.json entries[1].tactic.engine

## 3. A1_foolish_2（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：耀圣诗之狱神精(12375297)、魔犀族战士(81035362)、愚蠢的埋葬(81439173)、光道恶魔 魏丝(96576187)（cards=[12375297, 81035362, 81439173, 96576187]）
- 张数要求 required_main：{'81439173': 1, '81035362': 1, '12375297': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 魔犀族战士(81035362); 2. 触发效果：魔犀族战士(81035362)，卡组选择 耀圣诗之狱神精(12375297)
- 收益/输出：['送去墓地', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[81035362, 12375297]；可替换组件=[{'alt': 41165831, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[2]；完整回放证据 tactics_db.json entries[2].tactic.engine

## 4. A1_foolish_3（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：命运英雄 魔性人(9411399)、幻影英雄 独善人(18094166)、元素英雄 影雾女郎(50720316)、愚蠢的埋葬(81439173)（cards=[9411399, 18094166, 50720316, 81439173]）
- 张数要求 required_main：{'81439173': 1, '50720316': 1, '9411399': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 元素英雄 影雾女郎(50720316); 2. 触发效果：元素英雄 影雾女郎(50720316)，卡组选择 命运英雄 魔性人(9411399)
- 收益/输出：['送去墓地', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[50720316, 9411399]；可替换组件=[{'alt': 22865492, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[3]；完整回放证据 tactics_db.json entries[3].tactic.engine

## 5. A1_foolish_4（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：光道兽 沃尔夫(58996430)、愚蠢的埋葬(81439173)（cards=[58996430, 81439173]）
- 张数要求 required_main：{'81439173': 1, '58996430': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 光道兽 沃尔夫(58996430); 2. 触发效果：光道兽 沃尔夫(58996430)
- 收益/输出：['送去墓地', '自身特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[58996430]；可替换组件=[]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[4]；完整回放证据 tactics_db.json entries[4].tactic.engine

## 6. A1_foolish_5（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：影依兽(3717252)、影依蜥蜴(30328508)、愚蠢的埋葬(81439173)、影依的炎核 虚梦狱(92079625)（cards=[3717252, 30328508, 81439173, 92079625]）
- 张数要求 required_main：{'81439173': 1, '30328508': 1, '3717252': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 影依蜥蜴(30328508); 2. 触发效果：影依蜥蜴(30328508)，卡组选择 影依兽(3717252)
- 收益/输出：['送去墓地', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[30328508, 3717252]；可替换组件=[{'alt': 4904633, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[5]；完整回放证据 tactics_db.json entries[5].tactic.engine

## 7. A1_foolish_6（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、珠泪哀歌族·雷诺哈特(73956664)、愚蠢的埋葬(81439173)（cards=[572850, 73956664, 81439173]）
- 张数要求 required_main：{'81439173': 1, '572850': 1, '73956664': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)、珠泪哀歌族·塞壬人鱼(572850)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 珠泪哀歌族·雷诺哈特(73956664); 2. 触发效果：珠泪哀歌族·雷诺哈特(73956664)，对象 珠泪哀歌族·塞壬人鱼(572850)
- 收益/输出：['送去墓地', '自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[73956664, 572850]；可替换组件=[{'alt': 4928565, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[6]；完整回放证据 tactics_db.json entries[6].tactic.engine

## 8. A1_foolish_7（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：悲剧之死狱乡演员(36577931)、引导的圣女 奎姆(45883110)、愚蠢的埋葬(81439173)（cards=[36577931, 45883110, 81439173]）
- 张数要求 required_main：{'81439173': 1, '36577931': 1, '45883110': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 悲剧之死狱乡演员(36577931); 2. 触发效果：悲剧之死狱乡演员(36577931)，卡组选择 引导的圣女 奎姆(45883110)
- 收益/输出：['送去墓地', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[36577931, 45883110]；可替换组件=[{'alt': 62962630, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[7]；完整回放证据 tactics_db.json entries[7].tactic.engine

## 9. A1_foolish_8（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：噬腐复仇死者(1855886)、复仇死者的续魂再结(2266498)、愚蠢的埋葬(81439173)（cards=[1855886, 2266498, 81439173]）
- 张数要求 required_main：{'81439173': 1, '1855886': 1, '2266498': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 噬腐复仇死者(1855886); 2. 触发效果：噬腐复仇死者(1855886)，卡组选择 复仇死者的续魂再结(2266498)
- 收益/输出：['送去墓地', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[1855886, 2266498]；可替换组件=[{'alt': 2287848, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[8]；完整回放证据 tactics_db.json entries[8].tactic.engine

## 10. A1_foolish_9（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：机皇兵厂 助奏(3715284)、愚蠢的埋葬(81439173)（cards=[3715284, 81439173]）
- 张数要求 required_main：{'81439173': 1, '3715284': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 机皇兵厂 助奏(3715284); 2. 触发效果：机皇兵厂 助奏(3715284)
- 收益/输出：['送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[3715284]；可替换组件=[]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[9]；完整回放证据 tactics_db.json entries[9].tactic.engine

## 11. A1_foolish_10（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：电子暗黑龙骨(3019642)、电子暗黑嵌合体(5370235)、愚蠢的埋葬(81439173)（cards=[3019642, 5370235, 81439173]）
- 张数要求 required_main：{'81439173': 1, '5370235': 1, '3019642': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 电子暗黑嵌合体(5370235); 2. 触发效果：电子暗黑嵌合体(5370235)，卡组选择 电子暗黑龙骨(3019642)
- 收益/输出：['送去墓地', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[5370235, 3019642]；可替换组件=[{'alt': 41230939, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[10]；完整回放证据 tactics_db.json entries[10].tactic.engine

## 12. A1_foolish_11（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：彼岸的恶鬼 卡尼亚佐(9342162)、旅人之到彼岸(20036055)、愚蠢的埋葬(81439173)（cards=[9342162, 20036055, 81439173]）
- 张数要求 required_main：{'81439173': 1, '9342162': 1, '20036055': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 彼岸的恶鬼 卡尼亚佐(9342162); 2. 触发效果：彼岸的恶鬼 卡尼亚佐(9342162)，卡组选择 旅人之到彼岸(20036055)
- 收益/输出：['送去墓地', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[9342162, 20036055]；可替换组件=[{'alt': 36006208, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[11]；完整回放证据 tactics_db.json entries[11].tactic.engine

## 13. A1_foolish_12（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：冰结界的虎将 神兵(9056100)、冰结界的镜魔师(9396662)、冰结界的霜精(70703416)、愚蠢的埋葬(81439173)（cards=[9056100, 9396662, 70703416, 81439173]）
- 张数要求 required_main：{'81439173': 1, '9396662': 1, '9056100': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 冰结界的镜魔师(9396662); 2. 触发效果：冰结界的镜魔师(9396662)，卡组选择 冰结界的虎将 神兵(9056100)
- 收益/输出：['送去墓地', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[9396662, 9056100]；可替换组件=[{'alt': 18319762, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[12]；完整回放证据 tactics_db.json entries[12].tactic.engine

## 14. A2_unguided_foolish_0（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：破械神 萨巴拉(41165831)、破械唱导(53417695)、愚蠢的埋葬(81439173)（cards=[41165831, 53417695, 81439173]）
- 张数要求 required_main：{'81439173': 1, '41165831': 1, '53417695': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 破械神 萨巴拉(41165831); 2. 触发效果：破械神 萨巴拉(41165831)，卡组选择 破械唱导(53417695)
- 收益/输出：['送去墓地', '盖放魔陷']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[13]；完整回放证据 tactics_db.json entries[13].tactic.engine

## 15. A2_unguided_foolish_1（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：破械神 萨巴拉(41165831)、破械唱导(53417695)、破械神的恸哭(54807656)、愚蠢的埋葬(81439173)（cards=[41165831, 53417695, 54807656, 81439173]）
- 张数要求 required_main：{'81439173': 1, '41165831': 1, '54807656': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 破械神 萨巴拉(41165831); 2. 触发效果：破械神 萨巴拉(41165831)，卡组选择 破械神的恸哭(54807656); 3. 发动效果：破械神的恸哭(54807656)
- 收益/输出：['送去墓地', '盖放魔陷']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[14]；完整回放证据 tactics_db.json entries[14].tactic.engine

## 16. B_firefighter_0（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：A警报！(26372118)、救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[26372118, 37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1, '26372118': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={'38339996': 1, '64612053': 1}；需移除=2；替换后起手概率=0.02989173383910226
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053); 3. 发动效果：救援ACE队 涡轮湍流消防战车(37495766)，卡组选择 A警报！(26372118)
- 收益/输出：['卡组特殊召唤', '自身特殊召唤', '盖放魔陷']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=True; removal=True failing=[37495766, 64612053, 26372118]；可替换组件=[{'alt': 61292243, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[15]；完整回放证据 tactics_db.json entries[15].tactic.engine

## 17. B_firefighter_1（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1, '64612053': 1}；需移除=1；替换后起手概率=0.032605986553354976
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053); 3. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡
- 收益/输出：['卡组特殊召唤', '自身特殊召唤', '抽卡']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}, {'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=True; removal=True failing=[37495766, 64612053]；可替换组件=[{'alt': 37617348, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[16]；完整回放证据 tactics_db.json entries[16].tactic.engine

## 18. B_firefighter_2（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：A警报！(26372118)、救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[26372118, 37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1, '26372118': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={'38339996': 1, '64612053': 1}；需移除=2；替换后起手概率=0.02989173383910226
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053); 3. 发动效果：救援ACE队 涡轮湍流消防战车(37495766)，卡组选择 A警报！(26372118)
- 收益/输出：['卡组特殊召唤', '自身特殊召唤', '盖放魔陷']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=True; removal=True failing=[37495766, 64612053, 26372118]；可替换组件=[{'alt': 61292243, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[17]；完整回放证据 tactics_db.json entries[17].tactic.engine

## 19. B_firefighter_3（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1, '64612053': 1}；需移除=1；替换后起手概率=0.032605986553354976
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053); 3. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡
- 收益/输出：['卡组特殊召唤', '自身特殊召唤', '抽卡']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}, {'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=True; removal=True failing=[37495766, 64612053]；可替换组件=[{'alt': 37617348, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[18]；完整回放证据 tactics_db.json entries[18].tactic.engine

## 20. B_firefighter_4（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：A警报！(26372118)、救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[26372118, 37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1, '26372118': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={'38339996': 1, '64612053': 1}；需移除=2；替换后起手概率=0.02989173383910226
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053); 3. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡; 4. 发动效果：救援ACE队 涡轮湍流消防战车(37495766)，卡组选择 A警报！(26372118)
- 收益/输出：['卡组特殊召唤', '自身特殊召唤', '抽卡', '盖放魔陷']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}, {'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True, 'c9': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[19]；完整回放证据 tactics_db.json entries[19].tactic.engine

## 21. B_firefighter_5（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：A警报！(26372118)、救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[26372118, 37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1, '26372118': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={'38339996': 1, '64612053': 1}；需移除=2；替换后起手概率=0.02989173383910226
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053); 3. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡; 4. 发动效果：救援ACE队 涡轮湍流消防战车(37495766)，卡组选择 A警报！(26372118)
- 收益/输出：['卡组特殊召唤', '自身特殊召唤', '抽卡', '盖放魔陷']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}, {'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True, 'c9': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[20]；完整回放证据 tactics_db.json entries[20].tactic.engine

## 22. B_firefighter_6（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)
- 增量槽位(vs.ydk)：C_main=0 C_extra=0 C_total=0；共享已有={'38339996': 1, '64612053': 1}；需移除=0；替换后起手概率=0.3020707954918481
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 空中灭火机(64612053); 2. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡
- 收益/输出：['卡组特殊召唤', '抽卡']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}, {'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[21]；完整回放证据 tactics_db.json entries[21].tactic.engine

## 23. B_firefighter_7（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：A警报！(26372118)、救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)（cards=[26372118, 37495766, 38339996]）
- 张数要求 required_main：{'38339996': 1, '37495766': 1, '26372118': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={'38339996': 1}；需移除=2；替换后起手概率=0.26946480893849317
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 发动效果：救援ACE队 涡轮湍流消防战车(37495766)，卡组选择 A警报！(26372118)
- 收益/输出：['卡组特殊召唤', '盖放魔陷']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[22]；完整回放证据 tactics_db.json entries[22].tactic.engine

## 24. B_firefighter_8（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1, '64612053': 1}；需移除=1；替换后起手概率=0.032605986553354976
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053)
- 收益/输出：['卡组特殊召唤', '自身特殊召唤']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[23]；完整回放证据 tactics_db.json entries[23].tactic.engine

## 25. B_firefighter_9（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[37495766, 38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1, '37495766': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1, '64612053': 1}；需移除=1；替换后起手概率=0.032605986553354976
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766); 2. 触发效果：救援ACE队 空中灭火机(64612053)
- 收益/输出：['卡组特殊召唤', '自身特殊召唤']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[24]；完整回放证据 tactics_db.json entries[24].tactic.engine

## 26. B_firefighter_10（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=0 C_extra=0 C_total=0；共享已有={'38339996': 1, '64612053': 1}；需移除=0；替换后起手概率=0.03547981179560127
- 合法步骤：1. 通常召唤：救援ACE队 脉冲灭火员(38339996); 2. 触发效果：救援ACE队 空中灭火机(64612053); 3. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡
- 收益/输出：['自身特殊召唤', '抽卡']；对方/外部依赖：[{'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[25]；完整回放证据 tactics_db.json entries[25].tactic.engine

## 27. B_firefighter_11（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=0 C_extra=0 C_total=0；共享已有={'38339996': 1, '64612053': 1}；需移除=0；替换后起手概率=0.03547981179560127
- 合法步骤：1. 通常召唤：救援ACE队 脉冲灭火员(38339996); 2. 触发效果：救援ACE队 空中灭火机(64612053)
- 收益/输出：['自身特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[26]；完整回放证据 tactics_db.json entries[26].tactic.engine

## 28. B_firefighter_12（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 2}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1, '64612053': 1}；需移除=1；替换后起手概率=0.06521197310670995
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 空中灭火机(64612053); 2. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡; 3. 通常召唤：救援ACE队 空中灭火机(64612053)
- 收益/输出：['卡组特殊召唤', '抽卡']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}, {'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[27]；完整回放证据 tactics_db.json entries[27].tactic.engine

## 29. B_firefighter_13（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 2}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1, '64612053': 1}；需移除=1；替换后起手概率=0.06521197310670995
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 空中灭火机(64612053); 2. 通常召唤：救援ACE队 空中灭火机(64612053); 3. 触发效果：救援ACE队 空中灭火机(64612053)，丢弃1张手卡
- 收益/输出：['卡组特殊召唤', '抽卡']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}, {'kind': 'opp_add_to_hand', 'card': 64612053, 'eid': 'e3'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[28]；完整回放证据 tactics_db.json entries[28].tactic.engine

## 30. B_firefighter_14（T5 / engine_verified / mode=B_start_card）
- 卡牌/中文名：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)（cards=[38339996, 64612053]）
- 张数要求 required_main：{'38339996': 1, '64612053': 2}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)、救援ACE队 空中灭火机(64612053)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1, '64612053': 1}；需移除=1；替换后起手概率=0.06521197310670995
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 空中灭火机(64612053); 2. 通常召唤：救援ACE队 空中灭火机(64612053)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[29]；完整回放证据 tactics_db.json entries[29].tactic.engine

## 31. modeA_foolish_shaddoll_0（T5 / engine_verified / mode=A_known_replay）
- 卡牌/中文名：影依刺猬(4939890)、影依蜥蜴(30328508)、愚蠢的埋葬(81439173)（cards=[4939890, 30328508, 81439173]）
- 张数要求 required_main：{'81439173': 1, '4939890': 1, '30328508': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 影依刺猬(4939890); 2. 触发效果：影依刺猬(4939890)，卡组选择 影依蜥蜴(30328508)
- 收益/输出：['送去墓地', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[4939890, 30328508]；可替换组件=[{'alt': 92079625, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[30]；完整回放证据 tactics_db.json entries[30].tactic.engine

## 32. modeA_foolish_shaddoll_1（T5 / engine_verified / mode=A_known_replay）
- 卡牌/中文名：影依刺猬(4939890)、影依蜥蜴(30328508)、愚蠢的埋葬(81439173)（cards=[4939890, 30328508, 81439173]）
- 张数要求 required_main：{'81439173': 1, '30328508': 2, '4939890': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=4 C_extra=0 C_total=4；共享已有={}；需移除=4；替换后起手概率=0.08952018820439873
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 影依蜥蜴(30328508); 2. 触发效果：影依蜥蜴(30328508)，卡组选择 影依刺猬(4939890); 3. 触发效果：影依刺猬(4939890)，卡组选择 影依蜥蜴(30328508)
- 收益/输出：['送去墓地', '送去墓地', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[30328508, 4939890]；可替换组件=[]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True, 'c9': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[31]；完整回放证据 tactics_db.json entries[31].tactic.engine

## 33. modeA_foolish_shaddoll_2（T5 / engine_verified / mode=A_known_replay）
- 卡牌/中文名：影依兽(3717252)、影依蜥蜴(30328508)、愚蠢的埋葬(81439173)（cards=[3717252, 30328508, 81439173]）
- 张数要求 required_main：{'81439173': 1, '30328508': 1, '3717252': 1}；required_extra：{}
- 起手需求：愚蠢的埋葬(81439173)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.10037112010796222
- 合法步骤：1. 发动效果：愚蠢的埋葬(81439173)，卡组选择 影依蜥蜴(30328508); 2. 触发效果：影依蜥蜴(30328508)，卡组选择 影依兽(3717252); 3. 触发效果：影依兽(3717252)
- 收益/输出：['送去墓地', '送去墓地', '抽卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[30328508, 3717252]；可替换组件=[]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[32]；完整回放证据 tactics_db.json entries[32].tactic.engine

## 34. modeA_one_for_one_shadow_mist_0（T5 / engine_verified / mode=A_known_replay）
- 卡牌/中文名：一对一(2295440)、冰结界的镜魔师(9396662)、命运英雄 魔性人(9411399)、幻影英雄 独善人(18094166)、元素英雄 影雾女郎(50720316)、冰结界的霜精(70703416)（cards=[2295440, 9396662, 9411399, 18094166, 50720316, 70703416]）
- 张数要求 required_main：{'2295440': 1, '50720316': 1, '70703416': 1, '9411399': 1, '9396662': 1}；required_extra：{}
- 起手需求：一对一(2295440)、元素英雄 影雾女郎(50720316)
- 增量槽位(vs.ydk)：C_main=5 C_extra=0 C_total=5；共享已有={}；需移除=5；替换后起手概率=0.009946687578266526
- 合法步骤：1. 发动效果：一对一(2295440)，支付 元素英雄 影雾女郎(50720316)，卡组选择 冰结界的霜精(70703416); 2. 触发效果：元素英雄 影雾女郎(50720316)，卡组选择 命运英雄 魔性人(9411399); 3. 发动效果：冰结界的霜精(70703416)，卡组选择 冰结界的镜魔师(9396662)
- 收益/输出：['卡组特殊召唤', '卡组检索加入手卡', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[50720316, 70703416, 9411399, 9396662]；可替换组件=[{'alt': 22865492, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True, 'c9': True}}, {'alt': 23950192, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True, 'c9': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True, 'c7': True, 'c8': True, 'c9': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[33]；完整回放证据 tactics_db.json entries[33].tactic.engine

## 35. modeA_one_for_one_shadow_mist_1（T5 / engine_verified / mode=A_known_replay）
- 卡牌/中文名：一对一(2295440)、命运英雄 魔性人(9411399)、幻影英雄 独善人(18094166)、元素英雄 影雾女郎(50720316)、冰结界的霜精(70703416)（cards=[2295440, 9411399, 18094166, 50720316, 70703416]）
- 张数要求 required_main：{'2295440': 1, '50720316': 1, '70703416': 1, '9411399': 1}；required_extra：{}
- 起手需求：一对一(2295440)、元素英雄 影雾女郎(50720316)
- 增量槽位(vs.ydk)：C_main=4 C_extra=0 C_total=4；共享已有={}；需移除=4；替换后起手概率=0.010850931903563482
- 合法步骤：1. 发动效果：一对一(2295440)，支付 元素英雄 影雾女郎(50720316)，卡组选择 冰结界的霜精(70703416); 2. 触发效果：元素英雄 影雾女郎(50720316)，卡组选择 命运英雄 魔性人(9411399)
- 收益/输出：['卡组特殊召唤', '卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[50720316, 70703416, 9411399]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}, {'alt': 22865492, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True, 'c5': True, 'c6': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[34]；完整回放证据 tactics_db.json entries[34].tactic.engine

## 36. C_pool50_0（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：卡祖拉之虫惑魔(28201945)、兰卡之虫惑魔(82738277)（cards=[28201945, 82738277]）
- 张数要求 required_main：{'82738277': 1, '28201945': 1}；required_extra：{}
- 起手需求：兰卡之虫惑魔(82738277)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 通常召唤：兰卡之虫惑魔(82738277); 2. 触发效果：兰卡之虫惑魔(82738277)，卡组选择 卡祖拉之虫惑魔(28201945)
- 收益/输出：['卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[28201945]；可替换组件=[{'alt': 28868394, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[35]；完整回放证据 tactics_db.json entries[35].tactic.engine

## 37. C_pool50_1（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、朱光之宣告者(17266660)、冰结界的霜精(70703416)（cards=[2295440, 17266660, 70703416]）
- 张数要求 required_main：{'2295440': 1, '17266660': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、朱光之宣告者(17266660)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 朱光之宣告者(17266660)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[17266660, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[36]；完整回放证据 tactics_db.json entries[36].tactic.engine

## 38. C_pool50_2（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、宝玉的先导者(87475570)（cards=[2295440, 70703416, 87475570]）
- 张数要求 required_main：{'2295440': 1, '87475570': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、宝玉的先导者(87475570)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 宝玉的先导者(87475570)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[87475570, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[37]；完整回放证据 tactics_db.json entries[37].tactic.engine

## 39. C_pool50_4（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、K9-66a号 霜妖(28642461)、冰结界的霜精(70703416)（cards=[2295440, 28642461, 70703416]）
- 张数要求 required_main：{'2295440': 1, '28642461': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、K9-66a号 霜妖(28642461)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={'28642461': 1}；需移除=2；替换后起手概率=0.02265929897508845
- 合法步骤：1. 发动效果：一对一(2295440)，支付 K9-66a号 霜妖(28642461)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[28642461, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[38]；完整回放证据 tactics_db.json entries[38].tactic.engine

## 40. C_pool50_7（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、捕食植物 海鳝猪笼草(22011689)、冰结界的霜精(70703416)（cards=[2295440, 22011689, 70703416]）
- 张数要求 required_main：{'2295440': 1, '22011689': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、捕食植物 海鳝猪笼草(22011689)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 捕食植物 海鳝猪笼草(22011689)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[22011689, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[39]；完整回放证据 tactics_db.json entries[39].tactic.engine

## 41. C_pool50_8（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、DD 计数测量员(5997110)、冰结界的霜精(70703416)（cards=[2295440, 5997110, 70703416]）
- 张数要求 required_main：{'2295440': 1, '5997110': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、DD 计数测量员(5997110)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 DD 计数测量员(5997110)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[5997110, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[40]；完整回放证据 tactics_db.json entries[40].tactic.engine

## 42. C_pool50_9（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、绝对王 J革命(60990740)（cards=[2295440, 60990740]）
- 张数要求 required_main：{'2295440': 1, '60990740': 2}；required_extra：{}
- 起手需求：一对一(2295440)、绝对王 J革命(60990740)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.023616734143049933
- 合法步骤：1. 发动效果：一对一(2295440)，支付 绝对王 J革命(60990740)，卡组选择 绝对王 J革命(60990740)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[60990740]；可替换组件=[]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[41]；完整回放证据 tactics_db.json entries[41].tactic.engine

## 43. C_pool50_10（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、兰卡之虫惑魔(82738277)（cards=[2295440, 70703416, 82738277]）
- 张数要求 required_main：{'2295440': 1, '82738277': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、兰卡之虫惑魔(82738277)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 兰卡之虫惑魔(82738277)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[82738277, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[42]；完整回放证据 tactics_db.json entries[42].tactic.engine

## 44. C_pool50_11（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 消防栓(37617348)、救援ACE队 脉冲灭火员(38339996)（cards=[37495766, 37617348, 38339996]）
- 张数要求 required_main：{'37617348': 1, '37495766': 1}；required_extra：{}
- 起手需求：救援ACE队 消防栓(37617348)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 通常召唤：救援ACE队 消防栓(37617348); 2. 发动效果：救援ACE队 消防栓(37617348)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766)
- 收益/输出：['卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[37495766]；可替换组件=[{'alt': 64612053, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[43]；完整回放证据 tactics_db.json entries[43].tactic.engine

## 45. C_pool50_14（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、海胆军贯(42377643)、冰结界的霜精(70703416)（cards=[2295440, 42377643, 70703416]）
- 张数要求 required_main：{'2295440': 1, '42377643': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、海胆军贯(42377643)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 海胆军贯(42377643)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[42377643, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[44]；完整回放证据 tactics_db.json entries[44].tactic.engine

## 46. C_pool50_16（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、魔装战士 水龟(82176812)（cards=[2295440, 70703416, 82176812]）
- 张数要求 required_main：{'2295440': 1, '82176812': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、魔装战士 水龟(82176812)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 魔装战士 水龟(82176812)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[82176812, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[45]；完整回放证据 tactics_db.json entries[45].tactic.engine

## 47. C_pool50_18（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：冰结界的镜魔师(9396662)、冰结界的霜精(70703416)（cards=[9396662, 70703416]）
- 张数要求 required_main：{'70703416': 1, '9396662': 1}；required_extra：{}
- 起手需求：冰结界的霜精(70703416)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 通常召唤：冰结界的霜精(70703416); 2. 发动效果：冰结界的霜精(70703416)，卡组选择 冰结界的镜魔师(9396662)
- 收益/输出：['送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[9396662]；可替换组件=[{'alt': 23950192, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[46]；完整回放证据 tactics_db.json entries[46].tactic.engine

## 48. C_pool50_19（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、鬼计南瓜灯(54512827)（cards=[2295440, 54512827]）
- 张数要求 required_main：{'2295440': 1, '54512827': 2}；required_extra：{}
- 起手需求：一对一(2295440)、鬼计南瓜灯(54512827)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.023616734143049933
- 合法步骤：1. 发动效果：一对一(2295440)，支付 鬼计南瓜灯(54512827)，卡组选择 鬼计南瓜灯(54512827)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[54512827]；可替换组件=[]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[47]；完整回放证据 tactics_db.json entries[47].tactic.engine

## 49. C_pool50_20（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、黑羽-漆黑之艾尔芬(11613567)、冰结界的霜精(70703416)（cards=[2295440, 11613567, 70703416]）
- 张数要求 required_main：{'2295440': 1, '11613567': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、黑羽-漆黑之艾尔芬(11613567)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 黑羽-漆黑之艾尔芬(11613567)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[11613567, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[48]；完整回放证据 tactics_db.json entries[48].tactic.engine

## 50. C_pool50_24（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、核成龙(12435193)、冰结界的霜精(70703416)（cards=[2295440, 12435193, 70703416]）
- 张数要求 required_main：{'2295440': 1, '12435193': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、核成龙(12435193)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 核成龙(12435193)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[12435193, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[49]；完整回放证据 tactics_db.json entries[49].tactic.engine

## 51. C_pool50_25（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、电子光虫-焊料织网蛛(94344242)（cards=[2295440, 70703416, 94344242]）
- 张数要求 required_main：{'2295440': 1, '94344242': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、电子光虫-焊料织网蛛(94344242)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 电子光虫-焊料织网蛛(94344242)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[50]；完整回放证据 tactics_db.json entries[50].tactic.engine

## 52. C_pool50_26（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、幻奏的音女 丝可尔(41767843)、冰结界的霜精(70703416)（cards=[2295440, 41767843, 70703416]）
- 张数要求 required_main：{'2295440': 1, '41767843': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、幻奏的音女 丝可尔(41767843)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 幻奏的音女 丝可尔(41767843)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[51]；完整回放证据 tactics_db.json entries[51].tactic.engine

## 53. C_pool50_27（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：脱壳蝉(1799464)、电子光虫-焊料织网蛛(94344242)（cards=[1799464, 94344242]）
- 张数要求 required_main：{'94344242': 1, '1799464': 1}；required_extra：{}
- 起手需求：电子光虫-焊料织网蛛(94344242)、脱壳蝉(1799464)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 通常召唤：电子光虫-焊料织网蛛(94344242); 2. 发动效果：电子光虫-焊料织网蛛(94344242)，对象 脱壳蝉(1799464)
- 收益/输出：['手卡特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[52]；完整回放证据 tactics_db.json entries[52].tactic.engine

## 54. C_pool50_28（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、救援ACE队 消防栓(37617348)（cards=[2295440, 37617348]）
- 张数要求 required_main：{'2295440': 1, '37617348': 2}；required_extra：{}
- 起手需求：一对一(2295440)、救援ACE队 消防栓(37617348)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.023616734143049933
- 合法步骤：1. 发动效果：一对一(2295440)，支付 救援ACE队 消防栓(37617348)，卡组选择 救援ACE队 消防栓(37617348)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[53]；完整回放证据 tactics_db.json entries[53].tactic.engine

## 55. C_pool50_29（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、电子幼体(35050257)（cards=[2295440, 35050257]）
- 张数要求 required_main：{'2295440': 1, '35050257': 2}；required_extra：{}
- 起手需求：一对一(2295440)、电子幼体(35050257)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.023616734143049933
- 合法步骤：1. 发动效果：一对一(2295440)，支付 电子幼体(35050257)，卡组选择 电子幼体(35050257)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[54]；完整回放证据 tactics_db.json entries[54].tactic.engine

## 56. C_pool50_37（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、光道恶魔 魏丝(96576187)（cards=[2295440, 70703416, 96576187]）
- 张数要求 required_main：{'2295440': 1, '96576187': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、光道恶魔 魏丝(96576187)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 光道恶魔 魏丝(96576187)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[55]；完整回放证据 tactics_db.json entries[55].tactic.engine

## 57. C_pool50_39（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、欢聚友伴·抖抖海月水母(84192580)（cards=[2295440, 70703416, 84192580]）
- 张数要求 required_main：{'2295440': 1, '84192580': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、欢聚友伴·抖抖海月水母(84192580)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 欢聚友伴·抖抖海月水母(84192580)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[56]；完整回放证据 tactics_db.json entries[56].tactic.engine

## 58. C_pool50_40（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)（cards=[2295440, 70703416]）
- 张数要求 required_main：{'2295440': 1, '70703416': 2}；required_extra：{}
- 起手需求：一对一(2295440)、冰结界的霜精(70703416)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.023616734143049933
- 合法步骤：1. 发动效果：一对一(2295440)，支付 冰结界的霜精(70703416)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[57]；完整回放证据 tactics_db.json entries[57].tactic.engine

## 59. C_pool50_41（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、森罗的渡守 莲花(73136204)（cards=[2295440, 70703416, 73136204]）
- 张数要求 required_main：{'2295440': 1, '73136204': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、森罗的渡守 莲花(73136204)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 森罗的渡守 莲花(73136204)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[58]；完整回放证据 tactics_db.json entries[58].tactic.engine

## 60. C_pool50_42（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的虎将 神兵(9056100)、冰结界的霜精(70703416)（cards=[2295440, 9056100, 70703416]）
- 张数要求 required_main：{'2295440': 1, '9056100': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、冰结界的虎将 神兵(9056100)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 冰结界的虎将 神兵(9056100)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[59]；完整回放证据 tactics_db.json entries[59].tactic.engine

## 61. C_pool50_43（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、影灵兽使-神数文蒂(23166823)、冰结界的霜精(70703416)（cards=[2295440, 23166823, 70703416]）
- 张数要求 required_main：{'2295440': 1, '23166823': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、影灵兽使-神数文蒂(23166823)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 影灵兽使-神数文蒂(23166823)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[60]；完整回放证据 tactics_db.json entries[60].tactic.engine

## 62. C_pool50_48（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、深渊之兽 巴尔德鸟龙兽(72656408)（cards=[2295440, 70703416, 72656408]）
- 张数要求 required_main：{'2295440': 1, '72656408': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、深渊之兽 巴尔德鸟龙兽(72656408)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 深渊之兽 巴尔德鸟龙兽(72656408)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[61]；完整回放证据 tactics_db.json entries[61].tactic.engine

## 63. C_pool50_49（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、盗贼栗子(16404809)、冰结界的霜精(70703416)（cards=[2295440, 16404809, 70703416]）
- 张数要求 required_main：{'2295440': 1, '16404809': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、盗贼栗子(16404809)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 盗贼栗子(16404809)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[62]；完整回放证据 tactics_db.json entries[62].tactic.engine

## 64. C_pool50_50（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、DD 死灵史莱姆(72291412)（cards=[2295440, 72291412]）
- 张数要求 required_main：{'2295440': 1, '72291412': 2}；required_extra：{}
- 起手需求：一对一(2295440)、DD 死灵史莱姆(72291412)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.023616734143049933
- 合法步骤：1. 发动效果：一对一(2295440)，支付 DD 死灵史莱姆(72291412)，卡组选择 DD 死灵史莱姆(72291412)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[63]；完整回放证据 tactics_db.json entries[63].tactic.engine

## 65. C_pool50_54（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、破械神 萨巴拉(41165831)、冰结界的霜精(70703416)（cards=[2295440, 41165831, 70703416]）
- 张数要求 required_main：{'2295440': 1, '41165831': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、破械神 萨巴拉(41165831)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 破械神 萨巴拉(41165831)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[64]；完整回放证据 tactics_db.json entries[64].tactic.engine

## 66. C_pool100_58（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 消防栓(37617348)（cards=[2295440, 37495766, 37617348]）
- 张数要求 required_main：{'2295440': 1, '37495766': 1, '37617348': 1}；required_extra：{}
- 起手需求：一对一(2295440)、救援ACE队 涡轮湍流消防战车(37495766)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 救援ACE队 涡轮湍流消防战车(37495766)，卡组选择 救援ACE队 消防栓(37617348)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[37495766, 37617348]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[65]；完整回放证据 tactics_db.json entries[65].tactic.engine

## 67. C_pool100_62（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：时间潜行者启动(10877309)、时间潜行者·表冠操作员(56308388)（cards=[10877309, 56308388]）
- 张数要求 required_main：{'56308388': 1, '10877309': 1}；required_extra：{}
- 起手需求：时间潜行者·表冠操作员(56308388)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 通常召唤：时间潜行者·表冠操作员(56308388); 2. 触发效果：时间潜行者·表冠操作员(56308388)，卡组选择 时间潜行者启动(10877309)
- 收益/输出：['卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[10877309]；可替换组件=[{'alt': 18678554, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True, 'c4': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True, 'c4': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[66]；完整回放证据 tactics_db.json entries[66].tactic.engine

## 68. C_pool100_64（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：太阳交换(691925)、光道恶魔 魏丝(96576187)（cards=[691925, 96576187]）
- 张数要求 required_main：{'691925': 1, '96576187': 1}；required_extra：{}
- 起手需求：太阳交换(691925)、光道恶魔 魏丝(96576187)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：太阳交换(691925)，支付 光道恶魔 魏丝(96576187)
- 收益/输出：['抽卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[96576187]；可替换组件=[]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[67]；完整回放证据 tactics_db.json entries[67].tactic.engine

## 69. C_pool100_72（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、斩机 减武(16360142)、冰结界的霜精(70703416)（cards=[2295440, 16360142, 70703416]）
- 张数要求 required_main：{'2295440': 1, '16360142': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、斩机 减武(16360142)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 斩机 减武(16360142)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[68]；完整回放证据 tactics_db.json entries[68].tactic.engine

## 70. C_pool200_76（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、圣骑士 崔斯坦(53550467)、冰结界的霜精(70703416)（cards=[2295440, 53550467, 70703416]）
- 张数要求 required_main：{'2295440': 1, '53550467': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、圣骑士 崔斯坦(53550467)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 圣骑士 崔斯坦(53550467)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[53550467, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[69]；完整回放证据 tactics_db.json entries[69].tactic.engine

## 71. C_pool200_77（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、白色灵龙(45467446)、冰结界的霜精(70703416)（cards=[2295440, 45467446, 70703416]）
- 张数要求 required_main：{'2295440': 1, '45467446': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、白色灵龙(45467446)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 白色灵龙(45467446)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[45467446, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[70]；完整回放证据 tactics_db.json entries[70].tactic.engine

## 72. C_pool200_79（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：增殖的G(23434538)、龙咬虫(84462118)（cards=[23434538, 84462118]）
- 张数要求 required_main：{'84462118': 1, '23434538': 1}；required_extra：{}
- 起手需求：龙咬虫(84462118)、增殖的G(23434538)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'23434538': 1}；需移除=1；替换后起手概率=0.01282051282051282
- 合法步骤：1. 通常召唤：龙咬虫(84462118); 2. 触发效果：龙咬虫(84462118)，对象 增殖的G(23434538)
- 收益/输出：['手卡特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[23434538]；可替换组件=[{'alt': 82738277, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[71]；完整回放证据 tactics_db.json entries[71].tactic.engine

## 73. C_pool200_81（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、悲剧之死狱乡演员(36577931)（cards=[572850, 36577931]）
- 张数要求 required_main：{'572850': 1, '36577931': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、悲剧之死狱乡演员(36577931)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 悲剧之死狱乡演员(36577931)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[36577931]；可替换组件=[{'alt': 14558127, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[72]；完整回放证据 tactics_db.json entries[72].tactic.engine

## 74. C_pool200_82（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、DD 计数测量员(5997110)（cards=[572850, 5997110]）
- 张数要求 required_main：{'572850': 1, '5997110': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、DD 计数测量员(5997110)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 DD 计数测量员(5997110)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[5997110]；可替换组件=[{'alt': 14558127, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[73]；完整回放证据 tactics_db.json entries[73].tactic.engine

## 75. C_pool200_83（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、征服斗魂 重型电子人(92895501)（cards=[572850, 92895501]）
- 张数要求 required_main：{'572850': 1, '92895501': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、征服斗魂 重型电子人(92895501)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'92895501': 1}；需移除=1；替换后起手概率=0.03547981179560127
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 征服斗魂 重型电子人(92895501)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[92895501]；可替换组件=[{'alt': 14558127, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[74]；完整回放证据 tactics_db.json entries[74].tactic.engine

## 76. C_pool200_84（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、K9-66a号 霜妖(28642461)（cards=[572850, 28642461]）
- 张数要求 required_main：{'572850': 1, '28642461': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、K9-66a号 霜妖(28642461)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'28642461': 1}；需移除=1；替换后起手概率=0.024628879892037787
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 K9-66a号 霜妖(28642461)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[28642461]；可替换组件=[{'alt': 14558127, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[75]；完整回放证据 tactics_db.json entries[75].tactic.engine

## 77. C_pool200_85（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：光道兽 沃尔夫(58996430)、光之援军(94886282)（cards=[58996430, 94886282]）
- 张数要求 required_main：{'94886282': 1, '58996430': 1}；required_extra：{}
- 起手需求：光之援军(94886282)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 发动效果：光之援军(94886282)，卡组选择 光道兽 沃尔夫(58996430)
- 收益/输出：['卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[58996430]；可替换组件=[{'alt': 96576187, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[76]；完整回放证据 tactics_db.json entries[76].tactic.engine

## 78. C_pool200_87（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、烈风之霸者 斯摩夫(95192919)（cards=[2295440, 70703416, 95192919]）
- 张数要求 required_main：{'2295440': 1, '95192919': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、烈风之霸者 斯摩夫(95192919)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 烈风之霸者 斯摩夫(95192919)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[95192919, 70703416]；可替换组件=[{'alt': 94145021, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[77]；完整回放证据 tactics_db.json entries[77].tactic.engine

## 79. C_pool200_88（T6 / counterfactual_confirmed / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、幻变骚灵·像素妖精(57769391)（cards=[572850, 57769391]）
- 张数要求 required_main：{'572850': 1, '57769391': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、幻变骚灵·像素妖精(57769391)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 幻变骚灵·像素妖精(57769391)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=True; removal=True failing=[57769391]；可替换组件=[{'alt': 14558127, 'works': True, 'executed': True, 'mismatch': None, 'checks': {'c1': True, 'c2': True, 'c3': True}}]
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[78]；完整回放证据 tactics_db.json entries[78].tactic.engine

## 80. C_pool200_89（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：光道战士 加洛斯(59019082)、光之援军(94886282)（cards=[59019082, 94886282]）
- 张数要求 required_main：{'94886282': 1, '59019082': 1}；required_extra：{}
- 起手需求：光之援军(94886282)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.11217948717948718
- 合法步骤：1. 发动效果：光之援军(94886282)，卡组选择 光道战士 加洛斯(59019082)
- 收益/输出：['卡组检索加入手卡']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[79]；完整回放证据 tactics_db.json entries[79].tactic.engine

## 81. C_pool200_90（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：一对一(2295440)、冰结界的霜精(70703416)、超级量子战士 黑光层(92034192)（cards=[2295440, 70703416, 92034192]）
- 张数要求 required_main：{'2295440': 1, '92034192': 1, '70703416': 1}；required_extra：{}
- 起手需求：一对一(2295440)、超级量子战士 黑光层(92034192)
- 增量槽位(vs.ydk)：C_main=3 C_extra=0 C_total=3；共享已有={}；需移除=3；替换后起手概率=0.011808367071524967
- 合法步骤：1. 发动效果：一对一(2295440)，支付 超级量子战士 黑光层(92034192)，卡组选择 冰结界的霜精(70703416)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[80]；完整回放证据 tactics_db.json entries[80].tactic.engine

## 82. C_pool200_91（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：文具电子人009(25494711)、救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)（cards=[25494711, 37495766, 38339996]）
- 张数要求 required_main：{'25494711': 1, '38339996': 1, '37495766': 1}；required_extra：{}
- 起手需求：文具电子人009(25494711)、救援ACE队 脉冲灭火员(38339996)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={'38339996': 1}；需移除=2；替换后起手概率=0.032605986553354976
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[81]；完整回放证据 tactics_db.json entries[81].tactic.engine

## 83. C_pool200_92（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、救援ACE队 消防栓(37617348)（cards=[572850, 37617348]）
- 张数要求 required_main：{'572850': 1, '37617348': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、救援ACE队 消防栓(37617348)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 救援ACE队 消防栓(37617348)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[82]；完整回放证据 tactics_db.json entries[82].tactic.engine

## 84. C_pool200_94（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：救援ACE队 涡轮湍流消防战车(37495766)、救援ACE队 脉冲灭火员(38339996)（cards=[37495766, 38339996]）
- 张数要求 required_main：{'38339996': 1, '37495766': 1}；required_extra：{}
- 起手需求：救援ACE队 脉冲灭火员(38339996)
- 增量槽位(vs.ydk)：C_main=1 C_extra=0 C_total=1；共享已有={'38339996': 1}；需移除=1；替换后起手概率=0.3020707954918481
- 合法步骤：1. 触发效果：救援ACE队 脉冲灭火员(38339996)，卡组选择 救援ACE队 涡轮湍流消防战车(37495766)
- 收益/输出：['卡组特殊召唤']；对方/外部依赖：[{'kind': 'opp_monster_effect_on_field', 'card': 38339996, 'eid': 'e2'}]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[83]；完整回放证据 tactics_db.json entries[83].tactic.engine

## 85. C_pool200_98（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、深渊之兽 赫界龙(32731036)（cards=[572850, 32731036]）
- 张数要求 required_main：{'572850': 1, '32731036': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、深渊之兽 赫界龙(32731036)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 深渊之兽 赫界龙(32731036)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[84]；完整回放证据 tactics_db.json entries[84].tactic.engine

## 86. C_pool200_100（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、机皇帝 神陆∞(4545683)（cards=[572850, 4545683]）
- 张数要求 required_main：{'572850': 1, '4545683': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、机皇帝 神陆∞(4545683)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 机皇帝 神陆∞(4545683)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[85]；完整回放证据 tactics_db.json entries[85].tactic.engine

## 87. C_pool200_102（T5 / engine_verified / mode=D_unguided_pool）
- 卡牌/中文名：珠泪哀歌族·塞壬人鱼(572850)、剑斗兽 盾斗(2619149)（cards=[572850, 2619149]）
- 张数要求 required_main：{'572850': 1, '2619149': 1}；required_extra：{}
- 起手需求：珠泪哀歌族·塞壬人鱼(572850)、剑斗兽 盾斗(2619149)
- 增量槽位(vs.ydk)：C_main=2 C_extra=0 C_total=2；共享已有={}；需移除=2；替换后起手概率=0.01282051282051282
- 合法步骤：1. 发动效果：珠泪哀歌族·塞壬人鱼(572850)，对象 剑斗兽 盾斗(2619149)
- 收益/输出：['自身特殊召唤', '送去墓地']；对方/外部依赖：[]
- 反事实：counterfactual_confirmed=False；可替换组件=None
- 引擎证据：engine_ok=True executed=True unclosed_steps=0 checks={'c1': True, 'c2': True, 'c3': True} mismatch=None error=None
- 详情 JSON 路径：tactics_db.json entries[86]；完整回放证据 tactics_db.json entries[86].tactic.engine
