# 剩余资源实际价值（R25.10.2 P2）

手牌: `[98567237, 96576187, 97651498, 32864, 487395]`；终场路线: `r25102-5d607d695078`

## 终场
```json
{"hand": {"32864": 1, "487395": 1, "96576187": 1}, "field": {"46640168": 1}, "grave": {"2463794": 1, "28803166": 2, "60764609": 1, "97651498": 1}, "banished": {"98567237": 1}, "szone": {}}
```

## 资源反事实

| rid | kind | 资源 | 首步使用 | 继续使用 | 未发现用途 | 能力损失标签 | 新增方向 |
|---|---|---|---|---|---|---|---|
| normal | normal_summon | 一次通常召唤权 | False | False | True | 无 | value:next_turn,value:recycle |
| hand_card:32864:hand:None | hand_card | 一张手牌:第13人的埋葬者 | False | False | True | 无 | 无 |
| hand_card:487395:hand:None | hand_card | 一张手牌:水精灵 | False | False | True | 无 | 无 |
| self_special_hand:96576187:hand:None | self_special_hand | 光道恶魔 魏丝 | False | False | True | 无 | value:followup,value:next_turn,value:recycle |
| attr_hand:96576187 | attr_hand | 光属性手牌:光道恶魔 魏丝 | False | False | True | 无 | value:followup,value:next_turn,value:recycle |
| race_hand:96576187 | race_hand | 恶魔族手牌:光道恶魔 魏丝 | False | False | True | 无 | value:followup,value:next_turn,value:recycle |
| hand_card:96576187:hand:None | hand_card | 一张手牌:光道恶魔 魏丝 | False | False | True | 无 | value:followup,value:next_turn,value:recycle |
| grave_monster:2463794:grave:None | grave_monster | 墓地怪兽:刻魔的镇魂棺 | False | False | False | value:followup | value:next_turn,value:recycle |
| grave_monster:28803166:grave:None | grave_monster | 墓地怪兽:红泪之魔 落泪 | True | True | False | 无 | value:next_turn,value:recycle |
| grave_monster:60764609:grave:None | grave_monster | 墓地怪兽:刻印群魔的刻魔锻冶师 | True | True | False | value:followup | value:followup,value:next_turn,value:recycle |
| grave_monster:97651498:grave:None | grave_monster | 墓地怪兽:魔轰神 路里 | False | False | False | value:followup | value:next_turn,value:recycle |
| grave_effect:2463794:e2 | grave_effect | 墓地效果:刻魔的镇魂棺:e2 | False | False | True | 无 | 无 |
| grave_effect:28803166:e3 | grave_effect | 墓地效果:红泪之魔 落泪:e3 | False | False | True | 无 | 无 |
| grave_effect:60764609:e3 | grave_effect | 墓地效果:刻印群魔的刻魔锻冶师:e3 | True | True | False | 无 | value:next_turn,value:recycle |
| monster_zone | monster_zone | 一个可用怪兽区域 | False | False | True | 无 | 无 |
| emz | emz | 一个额外怪兽区 | False | False | False | value:followup,value:next_turn,value:recycle | 无 |
| extra_card:28143384 | extra_card | 额外卡组怪兽:大气吸收者 | False | False | False | value:followup,value:next_turn,value:recycle | 无 |
| extra_card:46640168 | extra_card | 额外卡组怪兽:刻魔 落泪之日 | False | False | False | value:followup | 无 |
| extra_card:49867899 | extra_card | 额外卡组怪兽:刻魔的大圣棺 | False | False | False | value:followup,value:next_turn,value:recycle | 无 |
| unused_hopt:2463794:e2 | unused_hopt | 未使用同名效果:刻魔的镇魂棺:e2 | False | False | True | 无 | 无 |
| unused_hopt:28803166:e3 | unused_hopt | 未使用同名效果:红泪之魔 落泪:e3 | False | False | True | 无 | 无 |
| unused_hopt:60764609:e3 | unused_hopt | 未使用同名效果:刻印群魔的刻魔锻冶师:e3 | True | True | False | 无 | value:next_turn,value:recycle |
| unused_hopt:96576187:e1 | unused_hopt | 未使用同名效果:光道恶魔 魏丝:e1 | False | False | True | 无 | 无 |

未发现用途不等于毫无价值；记录为未发现用途。

## 互补性反事实

- pair:normal+hand_card:32864:hand:None: 联合损失=[] complementarity=False
- pair:normal+hand_card:487395:hand:None: 联合损失=[] complementarity=False
- pair:normal+self_special_hand:96576187:hand:None: 联合损失=[] complementarity=False
- pair:normal+attr_hand:96576187: 联合损失=[] complementarity=False
- pair:normal+race_hand:96576187: 联合损失=[] complementarity=False
- pair:hand_card:32864:hand:None+hand_card:487395:hand:None: 联合损失=[] complementarity=False
- pair:hand_card:32864:hand:None+self_special_hand:96576187:hand:None: 联合损失=[] complementarity=False
- pair:hand_card:32864:hand:None+attr_hand:96576187: 联合损失=[] complementarity=False
- pair:hand_card:32864:hand:None+race_hand:96576187: 联合损失=[] complementarity=False
- pair:hand_card:487395:hand:None+self_special_hand:96576187:hand:None: 联合损失=[] complementarity=False
- pair:hand_card:487395:hand:None+attr_hand:96576187: 联合损失=[] complementarity=False
- pair:hand_card:487395:hand:None+race_hand:96576187: 联合损失=[] complementarity=False
- pair:self_special_hand:96576187:hand:None+attr_hand:96576187: 联合损失=[] complementarity=False
- pair:self_special_hand:96576187:hand:None+race_hand:96576187: 联合损失=[] complementarity=False
- pair:attr_hand:96576187+race_hand:96576187: 联合损失=[] complementarity=False
