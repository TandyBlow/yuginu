# 斩机圆武 V2 语义自动展开实验报告
生成命令：`python experiments/circular_v2/run_experiment.py`；固定回放差异：`python experiments/circular_v2/run_experiment.py --diff`；自动测试：`python -m unittest discover -s experiments/circular_v2/tests -t .`。
## 1. 场景与边界
- 固定先攻、空场、无干扰；seed=7，起手5张（圆武+4填充），主卡组40张（4张斩机/超阶乘+36填充），额外5张（达朗贝尔/飞溅/炽魂/连环/拉普拉斯），turn_limit=2。填充卡ID=[2971090, 4035199, 4179849, 4392470, 7562372, 10538007, 11714098, 12146024, 14977074, 15023985, 16972957, 17192817]；目标不加权。
- 输入哈希: `{'dll_sha256': '8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29', 'cards_cdb_sha256': '38084ff65a34891bd7f791c3b2ca9edc8f406d68b036bbb7f4ecf8a4af6364a3', 'script_zip_sha256': 'daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef'}`；判定状态集合: ['found', 'exhausted_no_solution', 'budget_exhausted', 'blocked']。
## 2. 自动搜索路线
每条路线完整逐步差值/事件见 `results.json` 的 `routes[].steps`。
资源口径（不加权）：已兑现资源取快照差与事件——手牌净变化、场上/魔陷区、墓地、除外、超量素材、LP、通召活动计数及已结算干扰；潜在能力取当前引擎仍给出的合法动作与未消耗状态——`remaining.engine_choices`、连锁栈、场上卡及素材、未用通召。二者分别记录，不把尚未使用的效果折算成已赚卡差。

### primary (primary) — `found`
- 规则/策略: opp=`passive`，seed=7，起手=[36521307, 2971090, 4035199, 4179849, 4392470]，主卡组=35，额外=[85692042, 59859086, 61245672, 24842059, 88021907]，prefix_len=73，prefix_sha256=40ec791d4d971ebf
- 搜索统计: nodes=18 decisions=17 fresh_session_replays=1 branches=47 max_depth=17 duplicate_observations=0 dead_ends=0 blocked=0 duel_ends=0 budget=[]
- 剪枝: cycles=0 duplicates=0 symmetry=5 filler=40 shuffle=6 battle=0
- 耗时/内存: elapsed_sec=0.9169 tracemalloc_peak_kb=18736.0 (Python heap only)
- 目标命中: {'goal': 'primary', 'turn': 2, 'overlays': [17946349, 27182739, 36521307]}
- 最终资源(未加权): turn_player=1 turn=2 phase=1 LP=[8000, 8000] ΔLP=[0, 0] 手牌净变化=-1 手牌=[2971090, 4035199, 4179849, 4392470] 非填充手牌=[] 通召计数=0
- 场上: 连环栗仔球#5@1, 块斩机 拉普拉斯#0@1[斩机 圆武,斩机 西格马,斩机 径武]；魔陷区: 空；墓地: ['斩机 超阶乘', '块斩机 达朗贝尔']；除外: []；素材: {'88021907:0': ['斩机 圆武', '斩机 西格马', '斩机 径武']}
- 已结算干扰: 对手手牌 []->[]；怪兽区 []->[]；魔陷区 []->[]；墓地 []->[]；对手连锁=无；无效事件=无
- 剩余能力: prompt=SELECT_CHAIN player=1 chain_active=[] 通召计数=0 场上=连环栗仔球#5@1, 块斩机 拉普拉斯#0@1[斩机 圆武,斩机 西格马,斩机 径武] 非填充手牌=[] engine_choices=['no_chain']
- 已发动效果: 圆武① 送墓斩机手牌特召(code=36521307,desc=36521307,idx=0,loc=2,seq=0), 西格马① 手牌/墓地自身特召(code=27182739,desc=0,idx=0,loc=16,seq=0), 圆武② 检索斩机魔陷(code=36521307,desc=36521307,idx=1,loc=4,seq=0), 达朗贝尔① 取除2素材检索斩机卡(code=85692042,desc=85692042,idx=0,loc=4,seq=0), 达朗贝尔② 解放自身特召4星斩机(code=85692042,desc=85692042,idx=3,loc=4,seq=0), 超阶乘① 陷阱发动（超量模式）(code=87804365,desc=0,idx=0,loc=8,seq=0)
- 双脚本差异: equal=True steps=74 first_diff=None digest_lua=d6dff1a2b9b43358 digest_v2=d6dff1a2b9b43358 lua_fallbacks=[] v2_fallbacks=[]
### keep_normal_summon (keep_normal_summon) — `found`
- 规则/策略: opp=`passive`，seed=7，起手=[36521307, 2971090, 4035199, 4179849, 4392470]，主卡组=35，额外=[85692042, 59859086, 61245672, 24842059, 88021907]，prefix_len=73，prefix_sha256=40ec791d4d971ebf
- 搜索统计: nodes=18 decisions=17 fresh_session_replays=1 branches=47 max_depth=17 duplicate_observations=0 dead_ends=0 blocked=0 duel_ends=0 budget=[]
- 剪枝: cycles=0 duplicates=0 symmetry=5 filler=40 shuffle=6 battle=0
- 耗时/内存: elapsed_sec=0.8864 tracemalloc_peak_kb=18736.7 (Python heap only)
- 目标命中: {'goal': 'keep_normal_summon', 'turn': 2, 'overlays': [17946349, 27182739, 36521307]}
- 最终资源(未加权): turn_player=1 turn=2 phase=1 LP=[8000, 8000] ΔLP=[0, 0] 手牌净变化=-1 手牌=[2971090, 4035199, 4179849, 4392470] 非填充手牌=[] 通召计数=0
- 场上: 连环栗仔球#5@1, 块斩机 拉普拉斯#0@1[斩机 圆武,斩机 西格马,斩机 径武]；魔陷区: 空；墓地: ['斩机 超阶乘', '块斩机 达朗贝尔']；除外: []；素材: {'88021907:0': ['斩机 圆武', '斩机 西格马', '斩机 径武']}
- 已结算干扰: 对手手牌 []->[]；怪兽区 []->[]；魔陷区 []->[]；墓地 []->[]；对手连锁=无；无效事件=无
- 剩余能力: prompt=SELECT_CHAIN player=1 chain_active=[] 通召计数=0 场上=连环栗仔球#5@1, 块斩机 拉普拉斯#0@1[斩机 圆武,斩机 西格马,斩机 径武] 非填充手牌=[] engine_choices=['no_chain']
- 已发动效果: 圆武① 送墓斩机手牌特召(code=36521307,desc=36521307,idx=0,loc=2,seq=0), 西格马① 手牌/墓地自身特召(code=27182739,desc=0,idx=0,loc=16,seq=0), 圆武② 检索斩机魔陷(code=36521307,desc=36521307,idx=1,loc=4,seq=0), 达朗贝尔① 取除2素材检索斩机卡(code=85692042,desc=85692042,idx=0,loc=4,seq=0), 达朗贝尔② 解放自身特召4星斩机(code=85692042,desc=85692042,idx=3,loc=4,seq=0), 超阶乘① 陷阱发动（超量模式）(code=87804365,desc=0,idx=0,loc=8,seq=0)
- 双脚本差异: equal=True steps=74 first_diff=None digest_lua=d6dff1a2b9b43358 digest_v2=d6dff1a2b9b43358 lua_fallbacks=[] v2_fallbacks=[]
### heatsoul_draw (heatsoul_draw) — `found`
- 规则/策略: opp=`passive`，seed=7，起手=[36521307, 2971090, 4035199, 4179849, 4392470]，主卡组=35，额外=[85692042, 59859086, 61245672, 24842059, 88021907]，prefix_len=114，prefix_sha256=cdac65ec98727f30
- 搜索统计: nodes=107 decisions=68 fresh_session_replays=45 branches=159 max_depth=30 duplicate_observations=6 dead_ends=38 blocked=0 duel_ends=0 budget=[]
- 剪枝: cycles=4 duplicates=2 symmetry=17 filler=96 shuffle=18 battle=0
- 耗时/内存: elapsed_sec=2.6481 tracemalloc_peak_kb=24440.4 (Python heap only)
- 目标命中: {'goal': 'heatsoul_draw', 'turn': 2, 'lp': 6000, 'hand_size': 6, 'hand_net': 1}
- 最终资源(未加权): turn_player=1 turn=2 phase=1 LP=[6000, 8000] ΔLP=[-2000, 0] 手牌净变化=1 手牌=[2971090, 4035199, 4179849, 4392470, 15023985, 4179849] 非填充手牌=[] 通召计数=0
- 场上: 解码语者·炽魂#0@1, 连环栗仔球#5@1, 块斩机 拉普拉斯#1@1[斩机 圆武,斩机 西格马,斩机 径武]；魔陷区: 空；墓地: ['斩机 超阶乘', '块斩机 达朗贝尔', '飞溅闪屏法师']；除外: []；素材: {'88021907:1': ['斩机 圆武', '斩机 西格马', '斩机 径武']}
- 已结算干扰: 对手手牌 []->[]；怪兽区 []->[]；魔陷区 []->[]；墓地 []->[]；对手连锁=无；无效事件=无
- 剩余能力: prompt=SELECT_CHAIN player=1 chain_active=[] 通召计数=0 场上=解码语者·炽魂#0@1, 连环栗仔球#5@1, 块斩机 拉普拉斯#1@1[斩机 圆武,斩机 西格马,斩机 径武] 非填充手牌=[] engine_choices=['no_chain']
- 已发动效果: 圆武① 送墓斩机手牌特召(code=36521307,desc=36521307,idx=0,loc=2,seq=0), 西格马① 手牌/墓地自身特召(code=27182739,desc=0,idx=0,loc=16,seq=0), 圆武② 检索斩机魔陷(code=36521307,desc=36521307,idx=1,loc=4,seq=0), 达朗贝尔① 取除2素材检索斩机卡(code=85692042,desc=85692042,idx=0,loc=4,seq=0), 达朗贝尔② 解放自身特召4星斩机(code=85692042,desc=85692042,idx=3,loc=4,seq=0), 径武① 召唤时特召墓地电子界4星(code=17946349,desc=17946349,idx=0,loc=4,seq=0), 飞溅① 墓地电子界特召(code=59859086,desc=59859086,idx=0,loc=4,seq=0), 炽魂② 支付1000抽1(code=61245672,desc=61245672,idx=0,loc=4,seq=0), 超阶乘① 陷阱发动（超量模式）(code=87804365,desc=0,idx=0,loc=8,seq=0), 炽魂② 支付1000抽1(code=61245672,desc=61245672,idx=0,loc=4,seq=0)
- 双脚本差异: equal=True steps=115 first_diff=None digest_lua=5465099948ba34a8 digest_v2=5465099948ba34a8 lua_fallbacks=[] v2_fallbacks=[]
### ringribo (ringribo) — `found`
- 规则/策略: opp=`passive`，seed=7，起手=[36521307, 2971090, 4035199, 4179849, 4392470]，主卡组=35，额外=[85692042, 59859086, 61245672, 24842059, 88021907]，prefix_len=73，prefix_sha256=40ec791d4d971ebf
- 搜索统计: nodes=18 decisions=17 fresh_session_replays=1 branches=47 max_depth=17 duplicate_observations=0 dead_ends=0 blocked=0 duel_ends=0 budget=[]
- 剪枝: cycles=0 duplicates=0 symmetry=5 filler=40 shuffle=6 battle=0
- 耗时/内存: elapsed_sec=0.8805 tracemalloc_peak_kb=18684.8 (Python heap only)
- 目标命中: {'goal': 'ringribo', 'turn': 2, 'overlays': [17946349, 27182739, 36521307]}
- 最终资源(未加权): turn_player=1 turn=2 phase=1 LP=[8000, 8000] ΔLP=[0, 0] 手牌净变化=-1 手牌=[2971090, 4035199, 4179849, 4392470] 非填充手牌=[] 通召计数=0
- 场上: 连环栗仔球#5@1, 块斩机 拉普拉斯#0@1[斩机 圆武,斩机 西格马,斩机 径武]；魔陷区: 空；墓地: ['斩机 超阶乘', '块斩机 达朗贝尔']；除外: []；素材: {'88021907:0': ['斩机 圆武', '斩机 西格马', '斩机 径武']}
- 已结算干扰: 对手手牌 []->[]；怪兽区 []->[]；魔陷区 []->[]；墓地 []->[]；对手连锁=无；无效事件=无
- 剩余能力: prompt=SELECT_CHAIN player=1 chain_active=[] 通召计数=0 场上=连环栗仔球#5@1, 块斩机 拉普拉斯#0@1[斩机 圆武,斩机 西格马,斩机 径武] 非填充手牌=[] engine_choices=['no_chain']
- 已发动效果: 圆武① 送墓斩机手牌特召(code=36521307,desc=36521307,idx=0,loc=2,seq=0), 西格马① 手牌/墓地自身特召(code=27182739,desc=0,idx=0,loc=16,seq=0), 圆武② 检索斩机魔陷(code=36521307,desc=36521307,idx=1,loc=4,seq=0), 达朗贝尔① 取除2素材检索斩机卡(code=85692042,desc=85692042,idx=0,loc=4,seq=0), 达朗贝尔② 解放自身特召4星斩机(code=85692042,desc=85692042,idx=3,loc=4,seq=0), 超阶乘① 陷阱发动（超量模式）(code=87804365,desc=0,idx=0,loc=8,seq=0)
- 双脚本差异: equal=True steps=74 first_diff=None digest_lua=d6dff1a2b9b43358 digest_v2=d6dff1a2b9b43358 lua_fallbacks=[] v2_fallbacks=[]
### opp_send (opp_send) — `found`
- 规则/策略: opp=`send`，seed=7，起手=[36521307, 2971090, 4035199, 4179849, 4392470]，主卡组=35，额外=[85692042, 59859086, 61245672, 24842059, 88021907]，prefix_len=84，prefix_sha256=c50762db0a6dd33a
- 搜索统计: nodes=22 decisions=21 fresh_session_replays=1 branches=61 max_depth=21 duplicate_observations=0 dead_ends=0 blocked=0 duel_ends=0 budget=[]
- 剪枝: cycles=0 duplicates=0 symmetry=5 filler=40 shuffle=6 battle=0
- 耗时/内存: elapsed_sec=0.919 tracemalloc_peak_kb=19067.2 (Python heap only)
- 目标命中: {'goal': 'opp_send', 'opp_hand': [4035199], 'opp_grave': [4179849, 4035199, 5318639]}
- 最终资源(未加权): turn_player=1 turn=2 phase=1 LP=[8000, 8000] ΔLP=[0, 0] 手牌净变化=-1 手牌=[2971090, 4035199, 4179849, 4392470] 非填充手牌=[] 通召计数=0
- 场上: 连环栗仔球#5@1, 块斩机 拉普拉斯#0@1；魔陷区: 空；墓地: ['斩机 圆武', '斩机 西格马', '斩机 径武', '斩机 超阶乘', '块斩机 达朗贝尔']；除外: []；素材: {}
- 已结算干扰: 对手手牌 [4035199, 4179849]->[4035199]；怪兽区 [4035199]->[]；魔陷区 [5318639]->[]；墓地 []->[4179849, 4035199, 5318639]；对手连锁=无；无效事件=无
- 剩余能力: prompt=SELECT_CHAIN player=1 chain_active=[] 通召计数=0 场上=连环栗仔球#5@1, 块斩机 拉普拉斯#0@1 非填充手牌=[] engine_choices=['no_chain']
- 已发动效果: 圆武① 送墓斩机手牌特召(code=36521307,desc=36521307,idx=0,loc=2,seq=0), 西格马① 手牌/墓地自身特召(code=27182739,desc=0,idx=0,loc=16,seq=0), 圆武② 检索斩机魔陷(code=36521307,desc=36521307,idx=1,loc=4,seq=0), 达朗贝尔① 取除2素材检索斩机卡(code=85692042,desc=85692042,idx=0,loc=4,seq=0), 达朗贝尔② 解放自身特召4星斩机(code=85692042,desc=85692042,idx=3,loc=4,seq=0), 超阶乘① 陷阱发动（超量模式）(code=87804365,desc=0,idx=0,loc=8,seq=0), 拉普拉斯① 超量召唤成功取除素材送墓(code=88021907,desc=88021907,idx=4,loc=4,seq=0)
- 双脚本差异: equal=True steps=85 first_diff=None digest_lua=83668d8f091b906d digest_v2=83668d8f091b906d lua_fallbacks=[] v2_fallbacks=[]
### opp_negate (opp_negate) — `found`
- 规则/策略: opp=`negate`，seed=7，起手=[36521307, 2971090, 4035199, 4179849, 4392470]，主卡组=35，额外=[85692042, 59859086, 61245672, 24842059, 88021907]，prefix_len=87，prefix_sha256=3ee7c9c5c4e2e980
- 搜索统计: nodes=23 decisions=22 fresh_session_replays=1 branches=63 max_depth=22 duplicate_observations=0 dead_ends=0 blocked=0 duel_ends=0 budget=[]
- 剪枝: cycles=0 duplicates=0 symmetry=5 filler=40 shuffle=6 battle=0
- 耗时/内存: elapsed_sec=0.9011 tracemalloc_peak_kb=19160.5 (Python heap only)
- 目标命中: {'goal': 'opp_negate', 'default_negate_used': True, 'opp_hand': [], 'opp_grave': [24508238, 4179849, 4035199, 5318639], 'opp_field': []}
- 最终资源(未加权): turn_player=1 turn=2 phase=1 LP=[8000, 8000] ΔLP=[0, 0] 手牌净变化=-1 手牌=[2971090, 4035199, 4179849, 4392470] 非填充手牌=[] 通召计数=0
- 场上: 连环栗仔球#5@1, 块斩机 拉普拉斯#0@1；魔陷区: 空；墓地: ['斩机 圆武', '斩机 西格马', '斩机 径武', '斩机 超阶乘', '块斩机 达朗贝尔']；除外: []；素材: {}
- 已结算干扰: 对手手牌 [24508238, 4179849]->[]；怪兽区 [4035199]->[]；魔陷区 [5318639]->[]；墓地 []->[24508238, 4179849, 4035199, 5318639]；对手连锁=['D.D. 乌鸦效果@L2:0']；无效事件=['chain_disabled(02)']
- 剩余能力: prompt=SELECT_CHAIN player=1 chain_active=[] 通召计数=0 场上=连环栗仔球#5@1, 块斩机 拉普拉斯#0@1 非填充手牌=[] engine_choices=['no_chain']
- 已发动效果: 圆武① 送墓斩机手牌特召(code=36521307,desc=36521307,idx=0,loc=2,seq=0), 西格马① 手牌/墓地自身特召(code=27182739,desc=0,idx=0,loc=16,seq=0), 圆武② 检索斩机魔陷(code=36521307,desc=36521307,idx=1,loc=4,seq=0), 达朗贝尔① 取除2素材检索斩机卡(code=85692042,desc=85692042,idx=0,loc=4,seq=0), 达朗贝尔② 解放自身特召4星斩机(code=85692042,desc=85692042,idx=3,loc=4,seq=0), 超阶乘① 陷阱发动（超量模式）(code=87804365,desc=0,idx=0,loc=8,seq=0), 拉普拉斯① 超量召唤成功取除素材送墓(code=88021907,desc=88021907,idx=4,loc=4,seq=0), D.D. 乌鸦效果(code=24508238,desc=24508238,idx=0,loc=2,seq=0), 径武②赋予拉普拉斯的效果无效(code=88021907,desc=17946349,idx=1,loc=4,seq=0)
- 双脚本差异: equal=True steps=88 first_diff=None digest_lua=d8d4d9bce08688b4 digest_v2=d8d4d9bce08688b4 lua_fallbacks=[] v2_fallbacks=[]
## 3. 搜索状态数量、耗时、内存与剪枝
| 路线 | 状态 | nodes | decisions | fresh | cycles | dup | sym | filler | shuffle | elapsed_s | peak_KB | budget |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | found | 18 | 17 | 1 | 0 | 0 | 5 | 40 | 6 | 0.9169 | 18736.0 | [] |
| keep_normal_summon | found | 18 | 17 | 1 | 0 | 0 | 5 | 40 | 6 | 0.8864 | 18736.7 | [] |
| heatsoul_draw | found | 107 | 68 | 45 | 4 | 2 | 17 | 96 | 18 | 2.6481 | 24440.4 | [] |
| ringribo | found | 18 | 17 | 1 | 0 | 0 | 5 | 40 | 6 | 0.8805 | 18684.8 | [] |
| opp_send | found | 22 | 21 | 1 | 0 | 0 | 5 | 40 | 6 | 0.919 | 19067.2 | [] |
| opp_negate | found | 23 | 22 | 1 | 0 | 0 | 5 | 40 | 6 | 0.9011 | 19160.5 | [] |
## 4. 移除卡牌实验
主卡被移除时用填充卡补齐；额外卡被移除时从额外删除。
| 移除卡 | 状态 | nodes/decisions | elapsed_s | peak_KB | budget | 观察 |
|---|---|---|---|---|---|---|
| 斩机 圆武 (36521307) | exhausted_no_solution | 1/0 | 0.7526 | 17518.9 | [] | 主目标要求圆武作为拉普拉斯素材；卡被移除后无路线 root_status=dead |
| 斩机 西格马 (27182739) | exhausted_no_solution | 17/9 | 0.9924 | 19471.3 | [] | 主目标要求西格马作为拉普拉斯素材；卡被移除后无路线 root_status=decision |
| 斩机 径武 (17946349) | budget_exhausted | 1400/913 | 27.5752 | 39958.0 | ['nodes'] | 主目标三素材需径武，且径武②赋予拉普拉斯的无效依赖其作素材；移除后目标不可达 root_status=decision |
| 斩机 超阶乘 (87804365) | budget_exhausted | 1400/852 | 31.8859 | 48292.4 | ['nodes'] | 主目标要求实际发动超阶乘；卡被移除后目标不可达 root_status=decision |
| 块斩机 达朗贝尔 (85692042) | budget_exhausted | 1400/919 | 27.542 | 45325.6 | ['nodes'] | 移除后无路线在预算内达成主目标 root_status=decision |
| 飞溅闪屏法师 (59859086) | found | 18/17 | 0.9181 | 18604.0 | [] | 存在替代路线，不依赖飞溅 goal={'goal': 'primary', 'turn': 2, 'overlays': [17946349, 27182739, 36521307]} prefix_len=73 activated=['斩机 西格马', '斩机 圆武', '块斩机 达朗贝尔', '斩机 超阶乘'] |
| 解码语者·炽魂 (61245672) | found | 18/17 | 0.894 | 18589.6 | [] | 存在替代路线，不依赖炽魂 goal={'goal': 'primary', 'turn': 2, 'overlays': [17946349, 27182739, 36521307]} prefix_len=73 activated=['斩机 西格马', '斩机 圆武', '块斩机 达朗贝尔', '斩机 超阶乘'] |
| 连环栗仔球 (24842059) | found | 289/184 | 6.8555 | 37487.5 | [] | 存在替代路线：改用飞溅把径武送墓 goal={'goal': 'primary', 'turn': 2, 'overlays': [17946349, 27182739, 36521307]} prefix_len=107 activated=['斩机 径武', '斩机 西格马', '斩机 圆武', '飞溅闪屏法师', '解码语者·炽魂', '块斩机 达朗贝尔', '斩机 超阶乘'] |
| 块斩机 拉普拉斯 (88021907) | budget_exhausted | 1400/853 | 34.5952 | 48229.0 | ['nodes'] | 主目标要求拉普拉斯出场并持有三素材；卡被移除后目标不可达 root_status=decision |
- 额外依赖检查: 
  - remove_DIA_granted_negate（斩机 径武，目标 `opp_negate`）: status=`budget_exhausted` solution_found=False nodes=331 elapsed_s=8.6546 peak_KB=35537.1；目标要求发动径武②赋予的无效效果（desc_code=17946349）

注：`budget_exhausted` 仅表示节点/时间预算内未找到，不等于穷尽无解；主目标直接要求某张被移除卡参与的条目仍受目标定义约束。

## 5. 原 Lua 与 V2 固定响应差异测试

| 路线 | equal | steps_compared | digest_lua[:16] | digest_v2[:16] | first_diff | fallbacks(v2) |
|---|---|---|---|---|---|---|
| primary | True | 74 | d6dff1a2b9b43358 | d6dff1a2b9b43358 | None | [] |
| keep_normal_summon | True | 74 | d6dff1a2b9b43358 | d6dff1a2b9b43358 | None | [] |
| heatsoul_draw | True | 115 | 5465099948ba34a8 | 5465099948ba34a8 | None | [] |
| ringribo | True | 74 | d6dff1a2b9b43358 | d6dff1a2b9b43358 | None | [] |
| opp_send | True | 85 | 83668d8f091b906d | 83668d8f091b906d | None | [] |
| opp_negate | True | 88 | d8d4d9bce08688b4 | d8d4d9bce08688b4 | None | [] |
- 差异复现命令: `python experiments/circular_v2/run_experiment.py --diff`；lua回退=[]；v2回退=[]。
- 九卡源文本哈希与生成哈希见第6节/JSON `semantic_support`；固定响应逐步比对选择提示名、提示原始包、快照、消息原始包；首处差异为空表示两种脚本整条响应序列结果一致。

## 6. 九卡逐张 V2 语义支持情况

- **斩机 圆武** (36521307): V2 `2.0` status=`complete` unexplained=[] functions=13 source_sha256=`11a5b271b3d3d1b547083cb1197430239ecbf8f89d16aef0bd6e30d8cdebe2af` generated_sha256=`60d22b8846f3e32d7b5a5fed23e77fe28ab0287f03842dca0da5d350083cbf92` (3766B)。已执行效果: 圆武① 送墓斩机手牌特召 (code=36521307,desc=36521307,idx=0,routes=primary,keep_normal_summon,heatsoul_draw,ringribo,opp_send,opp_negate); 圆武② 检索斩机魔陷 (code=36521307,desc=36521307,idx=1,routes=primary,keep_normal_summon,heatsoul_draw,ringribo,opp_send,opp_negate)。未覆盖: ①的「本回合自己只能用1只怪兽攻击」誓约未进入战斗阶段验证；②检索范围仅触发超阶乘，未覆盖其他斩机魔陷
- **斩机 西格马** (27182739): V2 `2.0` status=`complete` unexplained=[] functions=7 source_sha256=`3bdea3c9746bb58091e1043b2bf501c72634f1886fba332207d8e86154d86afa` generated_sha256=`377838c9ff8985ee51cdcba6d9f5bf0de6a16f2a761eff9802126be480597d55` (2004B)。已执行效果: 西格马① 手牌/墓地自身特召 (code=27182739,desc=0,idx=0,routes=primary,keep_normal_summon,heatsoul_draw,ringribo,opp_send,opp_negate)。未覆盖: ②作为同调素材当作调整以外怪兽未覆盖（额外无同调怪兽）；①离场除外的自身效果仅观察到变素材取除去墓地；未覆盖正常离场除外路径；①电子界族额外召唤限制未用非电子界额外怪兽反证
- **斩机 径武** (17946349): V2 `2.0` status=`complete` unexplained=[] functions=9 source_sha256=`be414314267a9e1f5ed1209d7e53cdc26099a87a019cfdfa1434fcb0ce3082d7` generated_sha256=`48bd59681f87c7342303b567bdef916ffac6f5394c3d28ccb33c1409ddfce96b` (3601B)。已执行效果: 径武① 召唤时特召墓地电子界4星 (code=17946349,desc=17946349,idx=0,routes=heatsoul_draw); 径武②赋予拉普拉斯的效果无效 (code=88021907,desc=17946349,idx=1,routes=opp_negate)。未覆盖: ②赋予效果仅覆盖无效并结算，未覆盖「特殊召唤的回合1次」跨回合失效边界；①只覆盖墓地4星电子界对象，未覆盖无对象/非4星/效果无效目标
- **斩机 超阶乘** (87804365): V2 `2.0` status=`complete` unexplained=[] functions=9 source_sha256=`6bb6db8f7be94714c6a1aac11dd442470ab69d31bcbbccf72593469eb083bfde` generated_sha256=`4f43f2092e63dcf05771d2a45451e6fc9ebfe6cf9cef0e31b18da0706cf8e1cc` (4427B)。已执行效果: 超阶乘① 陷阱发动（超量模式） (code=87804365,desc=0,idx=0,routes=primary,keep_normal_summon,heatsoul_draw,ringribo,opp_send,opp_negate)。未覆盖: 同调展开模式未覆盖（额外无斩机同调怪兽）；少于3只对象、无效效果细节、同名卡1回合1张限制未单独施压
- **块斩机 达朗贝尔** (85692042): V2 `2.0` status=`complete` unexplained=[] functions=11 source_sha256=`d20bd756e5c530fd38517aa0c81708e64a6dd23f5a08e02c5ee208782f2d1602` generated_sha256=`86583a90a3d866175b9d05ed0b30da06199a2b265cbccd612977ef9423a12c55` (3457B)。已执行效果: 达朗贝尔① 取除2素材检索斩机卡 (code=85692042,desc=85692042,idx=0,routes=primary,keep_normal_summon,heatsoul_draw,ringribo,opp_send,opp_negate); 达朗贝尔② 解放自身特召4星斩机 (code=85692042,desc=85692042,idx=3,routes=primary,keep_normal_summon,heatsoul_draw,ringribo,opp_send,opp_negate)。未覆盖: ①只覆盖取除2素材检索斩机卡；取除3/4素材的检索分支未覆盖；②只覆盖从手牌特召径武；从墓地特召未覆盖；未覆盖3素材以上超量素材数量边界
- **飞溅闪屏法师** (59859086): V2 `2.0` status=`complete` unexplained=[] functions=5 source_sha256=`f169eaa312b229a48ced05d759401d48f98d15e58ed5913463b8227ab68432c2` generated_sha256=`baeb8ed1e037bc582db610460bc8dc27432d98f49ddd81314c7ba084eeaac80e` (2138B)。已执行效果: 飞溅① 墓地电子界特召 (code=59859086,desc=59859086,idx=0,routes=heatsoul_draw)。未覆盖: ①复活的怪兽效果无效化仅观察状态，未尝试发动其效果确认被禁；电子界族额外召唤限制未用非电子界额外怪兽反证
- **解码语者·炽魂** (61245672): V2 `2.0` status=`complete` unexplained=[] functions=7 source_sha256=`6e1907e9ab0d18694041b626867d2bb64c17409f1bd54f9309b5946cad44aafa` generated_sha256=`b25418dc2705c40672af16bcddc9422542285fb2c1c66efe5e3b530f13d606b3` (2334B)。已执行效果: 炽魂② 支付1000抽1 (code=61245672,desc=61245672,idx=0,routes=heatsoul_draw)。未覆盖: ②基本分2000以下的追加效果未覆盖（实验中LP保持6000以上）；①攻击力上升与连接区数量未进入战斗/伤害计算验证；连接素材仅覆盖不同属性电子界组合
- **连环栗仔球** (24842059): V2 `2.0` status=`complete` unexplained=[] functions=10 source_sha256=`a33b0d08af51031a123ea03de448c729792a3379ba13b437960f19c6ca842e58` generated_sha256=`5c575b1ad4703d422dda21d5f9ce2eb5e6b8ddd995e33b15259b80e481ab7754` (2727B)。已执行效果: 未观察到连锁发动。未覆盖: ①对方陷阱发动时解放自身无效并除外未覆盖（对手场景只发动魔法/怪兽效果）；②墓地自身特召需要@火灵天星额外怪兽，本额外卡组不存在该对象；主要作为Link-1把径武送墓并留场，未覆盖其主动效果
- **块斩机 拉普拉斯** (88021907): V2 `2.0` status=`complete` unexplained=[] functions=10 source_sha256=`fb3c592bdf7dde3cb3e559d496316bfbd3bfb65a973bc11477c926039a6b99bd` generated_sha256=`6ef41711af9746827a980b6365953f27252dbe95958f40fadf7228719e03cef8` (4402B)。已执行效果: 径武②赋予拉普拉斯的效果无效 (code=88021907,desc=17946349,idx=1,routes=opp_negate); 拉普拉斯① 超量召唤成功取除素材送墓 (code=88021907,desc=88021907,idx=4,routes=opp_send,opp_negate)。未覆盖: ②效果破坏代替取除素材未覆盖（无破坏效果场景）；①只覆盖取除3素材并选择全部三类送墓；少取除/部分类别未覆盖；对方空场时①不提供发动窗口（主路线未见发动）

V2 语义充分性结论（限于本实验范围）：九卡 V2 文档均为 `format_version=2.0`、`status=complete`、`unexplained_ids=[]`，可生成并在本机 ocgcore 执行；六条已找到路线在原 Lua 与 V2 脚本上的固定响应逐步对比全部 `equal=true`，首处差异为空。因此对这些已覆盖效果与场景，V2 回译脚本足以支撑真实执行与自动搜索；未覆盖的规则分支见逐卡清单，不能由本实验外推为全卡池等价。

## 7. 搜索覆盖、未支持规则与状态识别
状态类别：`found` 已找到；`exhausted_no_solution` 在当前剪枝/范围穷尽无解；`budget_exhausted` 预算耗尽；`blocked` 引擎消息或 prompt 不受支持（保存原始证据）。本轮所有已运行求解的 `blocked_states` 与 `unsupported_examples` 均为 0。
搜索按响应前缀重放：每个分叉从同一初态重放完整响应前缀并校验 prompt 名称与哈希；首个分支复用活会话，其余分支新开会话重放。每条路线同时保留每步紧凑差值、激活事件、干扰前后状态与最终剩余提示。

机制处理：`SELECT_CHAIN` 的连锁发动由引擎提示生成选择并用 `chain_activate`/`chain_end` 跟踪；一回合一次通过状态签名中的当前回合/全局发动计数与引擎提示共同约束，且路线实测炽魂跨回合各 1 次、径武赋予无效 1 次；发动代价由引擎结算的 `pay_lp`、解放/取除素材等事件与快照差反映；诱发效果、超量素材叠加与取除、连接召唤素材选择、自肃及跨回合效果都直接走引擎合法分支，未手写卡名逻辑。未进入战斗阶段，因此攻击/战斗相关自肃只作为未覆盖项记录。

### 当前限制与无法支持的规则
- 动作来源是 ocgcore 的提示包（MSG_* prompt），不是手写动作表；九卡脚本与场景脚本由 Corpus 加载，九卡脚本禁止回退原 Lua。
- 尚未实现的提示响应：`SELECT_SUM(23)`、`SORT_CARD(25)`、`SELECT_COUNTER(22)`、`ANNOUNCE_CARD(142)`、`ANNOUNCE_CARD_FILTER(144)` 会抛 `UnsupportedPrompt`；长度表未登记的消息会抛 `UnsupportedMessage` 并保存原始字节。静态分支见 `native_choices.py` / `native_lengths.py`。
- 本地 `SELECT_CHAIN(16)` 负载为 11 字节头 + 每项 14 字节记录（对象码在 +2、info 在 +6、desc 在 +10）；头中未确认 forced 位，所有实测提示均接受 `no_chain`，因此当前一律保留 `no_chain` 响应分支。
- 战斗与洗牌限制：搜索过滤 `to_bp` / `to_m2` / `attack:*` 与 `shuffle_hand`，只保留 `to_ep` 推进回合；没有完整对战 AI。
- 搜索预算：`turn_limit=2`，节点/深度/超时上限见结果 JSON；`budget_exhausted` 不代表无解，只是未在预算内找到。
- 对称剪枝：`SELECT_UNSELECT_CARD` 按对象顺序规范化子集选择；`SELECT_POSITION` 只保留首个合法表示；`SELECT_PLACE`/`SELECT_DISFIELD` 合并主怪兽区/主魔陷区内部位置（额外怪兽区保留）。`exhausted_no_solution` 是在这些剪枝与预算内的穷尽结论。
- 状态去重：签名包含完整区域顺序、卡组顺序、LP/回合/阶段、活动计数、prompt 原始哈希、连锁栈以及当前回合/全局的效果发动/召唤/盖放计数；仅当当前深度不浅于已访问深度才剪枝。未暴露的引擎内部标志与随机数状态未进入签名，仍存在理论碰撞风险。
- 对手策略固定为 `passive`（不响应）、`send`（场上有怪兽/魔陷/手牌，MST 响应）、`negate`（手牌 D.D. 乌鸦响应），不是对抗 AI；场景脚本 MST/D.D. 乌鸦本次同样在 V2 库中加载成功，回退列表为空（若缺记录的非九卡脚本才会回退 zip Lua 并记录在 fallback 字段）。
- 内存用 `tracemalloc` 测 Python 堆峰值，不含 ocgcore DLL 内部内存；结果只记录未加权资源差与可达动作，不调用旧评分器、不恢复 GA。

### 实测反例与边界
- 西格马①自跳后作为超量素材，取除时实际进入墓地而非除外；主路线 `MOVE` 事件显示其从超量素材位置转入 `LOCATION_GRAVE`，随后可被超阶乘再次作为墓地对象特召并叠在拉普拉斯下。
- 超阶乘在自己回合盖放，盖放当回合的待机提示未提供发动选项；实际发动作发生在对方回合（主路线事件含 `new_turn player=1` 后才出现超阶乘连锁发动），符合陷阱卡当回合不能发动的限制。
- 主路线不使用通常召唤（`normal_summon_activity=0`）：达朗贝尔②解放自身从手牌特召径武，再用连环栗仔球把径武送墓，从而凑齐超阶乘的三只墓地对象。
- 主路线对方空场时未出现拉普拉斯①发动；受控 `send` / `negate` 场景中①可发动并选择类别取除，`negate` 场景确认径武②赋予的无效效果在对方 D.D. 乌鸦连锁后实际无效其效果，超阶乘留在墓地未被除外。
- 炽魂②在本次路线中按回合各发动 1 次（共支付 1000×2 LP 并抽 2 张，分别位于第 1 回合与第 2 回合），未观察到同一回合重复发动。

## 8. 后续无人工赋分牌效计算建议
- 以引擎合法转移作为语义真值：从 V2 脚本生成的可执行脚本在受控场景中枚举合法动作，记录状态转移与未加权资源向量（手牌、场上、墓地、除外、素材、LP、通召/活动计数、干扰结果），不人工给单卡或效果赋分。
- 把 V2 文档里的函数/调用结构当作规则特征，而不是只把回译 Lua 当黑盒：先用小场景差分验证每个效果子句（发动条件、代价、对象、素材、次数限制）；补全 `SELECT_SUM`/`SORT_CARD`/`COUNTER`/`ANNOUNCE_CARD(_FILTER)` 等通用提示编码。
- 区分已兑现与潜在能力：已兑现用快照差与事件计算；潜在用当前合法动作集合、场上/墓地可用效果与素材状态表示，避免把尚未使用的效果当成已赚资源。
- 单卡贡献用反事实移除/替换多场景统计（结合无解、预算耗尽、替代路线三类结果），输出分布与置信状态，而不是单一分数；这套数据可训练价值/启发式模型，目标仍由引擎规则给定。
- 规模增长应对：当前每节点重放开销约 13–20ms 且分支组合增长快；优先做可回滚/克隆的引擎状态、按目标相关性剪枝、缓存重复子状态（签名需纳入次数限制与待处理效果）、并行多起点搜索。40 卡组建议先在 V2 语义层抽象卡牌角色，再用小规模引擎搜索发现模板，最后在卡组层用模板+有限预算搜索，避免整副卡组直接全展开。

