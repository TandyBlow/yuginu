# 跨主题发现（R25.11.1 P5/P6）

- 大气吸收者 e1 送墓过滤枚举（全池 DECK）: 732 个恶魔族; 66 有墓地触发动作; 50 与送墓效果兼容; 38 带可分类标签。
- 目标明细见 `cross_archetype_targets.json`；示例（取带标签前8）:
  - 魔龙将 迪亚波利卡 (78077209): e1:value:followup; e2:value:next_turn,value:recycle
  - 守护者·戴思塞斯 (18175965): e4:value:followup; e8:value:followup
  - 白银之城的狂时钟 (2511): e2:value:followup,value:next_turn,value:recycle
  - 暗黑栗子球 (1035143): e3:value:followup,value:next_turn,value:recycle
  - 夜明之光 布幽 (19000848): e2:value:followup,value:next_turn,value:recycle
  - 三眼怪 (26202165): e1:value:followup,value:next_turn,value:recycle
  - 魔犬 八鬼犬 (58616392): e1:value:followup,value:next_turn,value:recycle
  - 绝对王 J革命 (60990740): e1:grave:banish,grave:bounce,grave:send

## 破械移植目标发现

- H7_tract_unchained: goal=True states=655 verify=[(True, True, True)]
- 路线: activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(97651498,60764609) -> trigger:28143384:e1(19000848) -> link_summon:24269961(49867899,28143384) -> trigger:24269961:e1
- 终场: field={'24269961': 1} legal={'value:followup': 2, 'grave:send': 1, 'removal:destroy': 1} cond={'value:followup': 2, 'value:next_turn': 1, 'value:recycle': 1, 'grave:bounce': 1}
- 同牌组也可达装备赫赫君王: goal=True states=2

## P5 额外卡组 X0–X3 状态

- 未完成 X0–X3 系统对照。已观察: 新发现终场使用了旧固定额外（2463794,49867899,28143384,46640168×2）之外的两张卡 11464648 与 79559912；哪个槽位解锁哪个终场及主额外槽位竞争待重跑。

