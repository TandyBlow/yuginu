# 资源需求递归推导

前向：从起手状态按动作前提/代价/事件推导可用资源与动作；后向：从目标效果所需资源（条件、代价、检索/送墓/特召目标、融合素材）反查全池提供者并递归展开；两侧交替后由前向搜索验证合法路线。

## 后向需求图（目标 刻魔的咏圣）

- 节点 90，边 2481，展开源卡 15；角色统计：{'requirement': {'n_nodes': 27, 'n_providers_sum': 42896}, 'search_target': {'n_nodes': 4, 'n_providers_sum': 65}, 'discard_fodder': {'n_nodes': 1, 'n_providers_sum': 14552}, 'fusion_target': {'n_nodes': 2, 'n_providers_sum': 609}, 'fusion_material': {'n_nodes': 24, 'n_providers_sum': 174151}, 'move:banish': {'n_nodes': 2, 'n_providers_sum': 9591}, 'move:destroy': {'n_nodes': 4, 'n_providers_sum': 15422}, 'summon_target': {'n_nodes': 2, 'n_providers_sum': 1}, 'move:send_to_grave': {'n_nodes': 2, 'n_providers_sum': 94}, 'cost:return_to_deck': {'n_nodes': 4, 'n_providers_sum': 12563}, 'revive_target': {'n_nodes': 5, 'n_providers_sum': 1795}, 'dump_target': {'n_nodes': 3, 'n_providers_sum': 71}, 'cost:pay_lp': {'n_nodes': 2, 'n_providers_sum': 24556}, 'cost:send_to_grave': {'n_nodes': 1, 'n_providers_sum': 39}, 'cost:discard': {'n_nodes': 1, 'n_providers_sum': 14552}, 'move:to_hand': {'n_nodes': 2, 'n_providers_sum': 106}, 'move:summon_from_hand': {'n_nodes': 1, 'n_providers_sum': 150}, 'move:draw': {'n_nodes': 1, 'n_providers_sum': 14552}, 'move:to_deck': {'n_nodes': 1, 'n_providers_sum': 790}, 'move:set_szone': {'n_nodes': 1, 'n_providers_sum': 0}}
- 全池：主卡 12278，额外 2274；有墓地效果卡 2161；丢弃触发 43；可检索目标卡 47；提及光属恶魔额外的卡 1322。

需求节点前 20 条：
- 刻魔的咏圣/requirement -> 恶魔族 光属性 区域=['DECK'] 过滤={'race_groups': [{'names': ['RACE_FIEND'], 'bits': 8}], 'attr_groups': [{'names': ['ATTRIBUTE_LIGHT'], 'bits': 16}], 'abilities': ['IsAbleToHand']} 提供者=62
- 刻魔的咏圣/search_target -> type:0x1 恶魔族 光属性 区域=['DECK'] 过滤={'type_groups': [{'mask': 1, 'names': [], 'all': False}], 'race_groups': [{'names': ['RACE_FIEND'], 'bits': 8}], 'attr_groups': [{'names': ['ATTRIBUTE_LIGHT'], 'bits': 16}], 'abilities': ['IsAbleToHand']} 提供者=61
- 刻魔的咏圣/discard_fodder -> 任意卡 区域=['HAND'] 过滤={} 提供者=14552
- 刻魔的咏圣/requirement -> 融合 系列0x1b0 区域=['EXTRA'] 过滤={'type_groups': [{'mask': 64, 'names': ['TYPE_FUSION'], 'all': False}], 'setcards': [432], 'abilities': ['IsCanBeSpecialSummoned'], 'unmodeled': ['CheckFusionMaterial']} 提供者=3
- 刻魔的咏圣/fusion_target -> 融合 系列0x1b0 区域=['EXTRA'] 过滤={'type_groups': [{'mask': 64, 'names': ['TYPE_FUSION'], 'all': False}], 'setcards': [432], 'abilities': ['IsCanBeSpecialSummoned'], 'unmodeled': ['CheckFusionMaterial']} 提供者=3
- 刻魔的咏圣/fusion_material -> 融合 系列0x1b0 区域=['HAND', 'FIELD'] 过滤={'type_groups': [{'mask': 64, 'names': ['TYPE_FUSION'], 'all': False}], 'race_groups': [], 'attr_groups': [], 'setcards': [432], 'codes': [], 'not_codes': [], 'abilities': [], 'level_min': None, 'level_max': None, 'level_eq': None, 'rank_min': None, 'rank_max': None, 'rank_eq': None, 'link_min': None, 'link_max': None, 'link_eq': None, 'attack_min': None, 'attack_max': None, 'defense_min': None, 'defense_max': None, 'tuner': None, 'faceup': None, 'locations': [], 'seq_eq': None, 'wrapped': None, 'negated': [], 'or_groups': [], 'raw': [], 'unmodeled': []} 提供者=3
- 刻魔的咏圣/fusion_material -> 融合+连接 区域=['HAND', 'FIELD'] 过滤={'type_groups': [{'mask': 67108928, 'names': ['TYPE_FUSION', 'TYPE_LINK'], 'all': False}], 'race_groups': [], 'attr_groups': [], 'setcards': [], 'codes': [], 'not_codes': [], 'abilities': [], 'level_min': None, 'level_max': None, 'level_eq': None, 'rank_min': None, 'rank_max': None, 'rank_eq': None, 'link_min': None, 'link_max': None, 'link_eq': None, 'attack_min': None, 'attack_max': None, 'defense_min': None, 'defense_max': None, 'tuner': None, 'faceup': None, 'locations': [], 'seq_eq': None, 'wrapped': None, 'negated': [], 'or_groups': [], 'raw': [], 'unmodeled': []} 提供者=1105
- 刻魔的咏圣/fusion_material -> 恶魔族 attr:16 区域=['HAND', 'FIELD'] 过滤={'type_groups': [], 'race_groups': [{'names': ['RACE_FIEND'], 'bits': 8}], 'attr_groups': [{'names': [], 'bits': 16}], 'setcards': [], 'codes': [], 'not_codes': [], 'abilities': [], 'level_min': None, 'level_max': None, 'level_eq': None, 'rank_min': None, 'rank_max': None, 'rank_eq': None, 'link_min': None, 'link_max': None, 'link_eq': None, 'attack_min': None, 'attack_max': None, 'defense_min': None, 'defense_max': None, 'tuner': None, 'faceup': None, 'locations': [], 'seq_eq': None, 'wrapped': None, 'negated': [], 'or_groups': [], 'raw': [], 'unmodeled': ['IsFusionAttribute']} 提供者=96
- 刻魔的咏圣/fusion_material -> race:8 attr:16 区域=['HAND', 'FIELD'] 过滤={'attr_groups': [{'names': [], 'bits': 16}], 'race_groups': [{'names': [], 'bits': 8}]} 提供者=96
- 刻魔的咏圣/fusion_material -> 恶魔族 attr:16 区域=['HAND', 'FIELD'] 过滤={'type_groups': [], 'race_groups': [{'names': ['RACE_FIEND'], 'bits': 8}], 'attr_groups': [{'names': [], 'bits': 16}], 'setcards': [], 'codes': [], 'not_codes': [], 'abilities': [], 'level_min': None, 'level_max': None, 'level_eq': None, 'rank_min': None, 'rank_max': None, 'rank_eq': None, 'link_min': None, 'link_max': None, 'link_eq': None, 'attack_min': None, 'attack_max': None, 'defense_min': None, 'defense_max': None, 'tuner': None, 'faceup': None, 'locations': [], 'seq_eq': None, 'wrapped': None, 'negated': [], 'or_groups': [], 'raw': [], 'unmodeled': ['IsFusionAttribute']} 提供者=96
- 秘旋谍-龙卷风/requirement -> 系列0xee 区域=['GRAVE'] 过滤={'setcards': [238], 'abilities': ['IsAbleToRemoveAsCost']} 提供者=16
- 秘旋谍-龙卷风/requirement -> 系列0xee 区域=['GRAVE'] 过滤={'setcards': [238], 'abilities': ['IsAbleToRemoveAsCost']} 提供者=16
- 秘旋谍-龙卷风/move:banish -> 系列0xee 区域=['GRAVE'] 过滤={'setcards': [238], 'abilities': ['IsAbleToRemoveAsCost']} 提供者=16
- 秘旋谍-龙卷风/requirement -> 系列0xee 区域=['ONFIELD'] 过滤={'setcards': [238], 'faceup': True} 提供者=16
- 秘旋谍-龙卷风/move:destroy -> 系列0xee 区域=['MZONE'] 过滤={'setcards': [238], 'faceup': True} 提供者=16
- 秘旋谍-龙卷风/move:destroy -> 系列0xee 区域=['MZONE'] 过滤={'setcards': [238], 'faceup': True} 提供者=16
- 秘旋谍-龙卷风/summon_target -> 系列0xee 卡名41091257 区域=['DECK', 'GRAVE', 'HAND'] 过滤={'setcards': [238], 'codes': [41091257], 'abilities': ['IsCanBeSpecialSummoned']} 提供者=1
- 刻印群魔的刻魔锻冶师/requirement -> 魔法+陷阱 系列0x1b0 区域=['DECK'] 过滤={'type_groups': [{'mask': 6, 'names': ['TYPE_SPELL', 'TYPE_TRAP'], 'all': False}], 'setcards': [432], 'abilities': ['IsAbleToHand']} 提供者=4
- 刻印群魔的刻魔锻冶师/search_target -> 魔法+陷阱 系列0x1b0 区域=['DECK'] 过滤={'type_groups': [{'mask': 6, 'names': ['TYPE_SPELL', 'TYPE_TRAP'], 'all': False}], 'setcards': [432], 'abilities': ['IsAbleToHand']} 提供者=4
- 刻印群魔的刻魔锻冶师/requirement -> type:0x40000 系列0x1b0 区域=['SZONE'] 过滤={'type_groups': [{'mask': 262144, 'names': [], 'all': False}], 'setcards': [432], 'faceup': True, 'abilities': ['IsAbleToGrave']} 提供者=0

## 上游入口与替代路线

- 全池语义检索目标卡的卡共 44 张（含同名/不同 id）；
- 引擎实际验证检索目标成功 1 张。
- 刻印群魔的刻魔锻冶师(60764609)：语义检索=True，引擎=True，效果=e1
- 拼图之圈(2295831)：语义检索=True，引擎=False，效果=e2
- 广告标语(2971446)：语义检索=True，引擎=False，效果=e1
- 创圣魔导王 恩底弥翁(3611830)：语义检索=True，引擎=False，效果=e6
- 日光独角兽(10321588)：语义检索=True，引擎=False，效果=e1
- 仪式的事前准备(13048472)：语义检索=True，引擎=False，效果=e1
- 仪式的事前准备(13048473)：语义检索=True，引擎=False，效果=e1
- 恶魔的宣告(22796548)：语义检索=True，引擎=False，效果=e2
- 急雷泥沼(23611122)：语义检索=True，引擎=False，效果=e2
- 魔导变换(24429467)：语义检索=True，引擎=False，效果=e4
- 替代入口/跨主题接入：光道恶魔 魏丝、苏生栗子球、彩虹栗子球、大气吸收者、夜明之光 布幽、天国之乱、破械神王 阎摩、破械童子 阿罗汉、连接栗子球、安全守卫者等；详细来源见 DISCOVERED_COMBOS.md。

说明：后向图只是候选提供者集合，不等于可用；所有最终路线必须经前向搜索与真实 ocgcore 验证。