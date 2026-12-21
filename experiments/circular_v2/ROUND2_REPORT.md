# 第二轮实验报告：无目标自动展开搜索与牌效数学建模

## 1. 实验条件与约束落实

- 输入：`initial_hand=[圆武]`（另4张惰性填充卡），可用卡池为九张实验卡，`turn_limit=2`，`goal=None`；沿用第一轮卡池、引擎版本、种子。
- 引擎输入哈希：{'dll_sha256': '8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29', 'cards_cdb_sha256': '38084ff65a34891bd7f791c3b2ca9edc8f406d68b036bbb7f4ecf8a4af6364a3', 'script_zip_sha256': 'daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef'}。
- 搜索器/评价器/剪枝器中没有针对这九张卡的特判，没有指定拉普拉斯/超阶乘/炽魂等目标，没有指定展开顺序/终场/素材选择，也没有读取上一轮成功路线做搜索指导。
- 没有使用人为卡差换算、没有给不同对手场景规定出现概率、没有恢复旧评分器/GA/全卡池/界面。
- 复现命令：`python experiments/circular_v2/run_goaless_experiment.py`；测试命令：`python -m unittest discover -s experiments/circular_v2/tests -t .`。

## 2. 无目标搜索发现了什么

主实验（无目标、无人工权重、无旧评分器/GA）：预算 1500 节点，实际探索 1500 节点，唯一状态 2850，记录终局 2221，去重后的可见终局板 73，Pareto 前沿 66（被支配 7），预算状态：预算耗尽 ['nodes']。

终局类型计数：{'voluntary_stop': 1591, 'turn_limit': 630}；死路 0，阻塞 0，错误 0。

可达终局资源范围（仅来自实际引擎快照/事件，无权重）：

| feature | min | max | values(前12) |
|---|---|---|---|
| hand_count | 4 | 6 | [4, 5, 6] |
| field_monsters | 0 | 2 | [0, 1, 2] |
| field_links | 0 | 1 | [0, 1] |
| szone_count | 0 | 1 | [0, 1] |
| overlay_material_count | 0 | 3 | [0, 3] |
| normal_summon_available | 1 | 1 | [1] |
| lp | 8000 | 8000 | [8000] |
| distinct_cards_accessed | 0 | 6 | [0, 1, 2, 3, 4, 5, 6] |
| opponent_hand_lost | 0 | 0 | [0] |
| opponent_field_lost | 0 | 0 | [0] |
| negated_effects | 0 | 0 | [0] |
| restriction_count | 0 | 1 | [0, 1] |
| grave_count | 0 | 4 | [0, 1, 2, 3, 4] |
| removed_count | 0 | 0 | [0] |
| extra_count | 2 | 5 | [2, 3, 4, 5] |
| deck_count | 32 | 35 | [32, 33, 34, 35] |
| lp_cost | 0 | 0 | [0] |
| hand_net | -1 | 1 | [-1, 0, 1] |
| activation_count | 0 | 6 | [0, 1, 3, 4, 5, 6] |
| draw_count | 0 | 0 | [0] |
| search_count | 0 | 2 | [0, 1, 2] |
| mill_count | 0 | 1 | [0, 1] |
| revive_count | 0 | 4 | [0, 1, 4] |
| extra_summon_count | 0 | 3 | [0, 1, 2, 3] |
| hand_summon_count | 0 | 2 | [0, 1, 2] |
| cost_move_count | 0 | 1 | [0, 1] |
| effect_move_count | 0 | 0 | [0] |
| material_move_count | 0 | 1 | [0, 1] |
| overlay_attach_count | 0 | 5 | [0, 2, 5] |
| overlay_detach_count | 0 | 2 | [0, 2] |
| opponent_activation_count | 0 | 0 | [0] |
| opponent_loss_events | 0 | 0 | [0] |
| opponent_grave_gained | 0 | 0 | [0] |
| dynamic_effects_current_turn | 0 | 1 | [0, 1] |
| dynamic_effects_total | 0 | 8 | [0, 1, 7, 8] |

后验选出的代表性板（来自 Pareto 前沿，只用于展示，不参与搜索）：

| rep | depth | prefix_len | termination | prompt |
|---|---|---|---|---|
| 0 | 34 | 75 | voluntary_stop | SELECT_CHAIN |
| 1 | 13 | 30 | voluntary_stop | SELECT_CHAIN |
| 2 | 23 | 55 | voluntary_stop | SELECT_CHAIN |
| 3 | 0 | 0 | voluntary_stop | SELECT_IDLECMD |

- rep 0: hand_count=4, field_monsters=2, field_links=1, szone_count=0, overlay_material_count=3, normal_summon_available=1, lp=8000, grave_count=2, removed_count=0, extra_count=2, distinct_cards_accessed=6, restriction_count=0, activation_count=6；场上的卡=[24842059, 88021907]，墓地=[85692042, 87804365]，素材=[36521307, 27182739, 17946349]，已发动=[(27182739, 0, 0), (36521307, 36521307, 0), (36521307, 36521307, 1), (85692042, 85692042, 0), (85692042, 85692042, 3), (87804365, 0, 0)]
- rep 1: hand_count=6, field_monsters=1, field_links=0, szone_count=0, overlay_material_count=0, normal_summon_available=1, lp=8000, grave_count=2, removed_count=0, extra_count=4, distinct_cards_accessed=4, restriction_count=1, activation_count=4；场上的卡=[85692042]，墓地=[27182739, 36521307]，素材=[]，已发动=[(27182739, 0, 0), (36521307, 36521307, 0), (36521307, 36521307, 1), (85692042, 85692042, 0)]
- rep 2: hand_count=4, field_monsters=1, field_links=1, szone_count=1, overlay_material_count=0, normal_summon_available=1, lp=8000, grave_count=4, removed_count=0, extra_count=3, distinct_cards_accessed=5, restriction_count=0, activation_count=5；场上的卡=[24842059]，墓地=[17946349, 27182739, 36521307, 85692042]，素材=[]，已发动=[(27182739, 0, 0), (36521307, 36521307, 0), (36521307, 36521307, 1), (85692042, 85692042, 0), (85692042, 85692042, 3)]
- rep 3: hand_count=5, field_monsters=0, field_links=0, szone_count=0, overlay_material_count=0, normal_summon_available=1, lp=8000, grave_count=0, removed_count=0, extra_count=5, distinct_cards_accessed=0, restriction_count=0, activation_count=0；场上的卡=[]，墓地=[]，素材=[]，已发动=[]

程序在没有任何指定目标时自动到达并保留了多种不同终局：有把资源压成素材/场面的一路线（例如 rep0 的 3 素材 Xyz + 连接怪兽），有换手牌/墓地的另一路线（rep1 手牌 6），有把后场盖放/保留的路线（rep2），也有主动停在起手的选择（rep3）；不同动作顺序（见 §8 的主场景顺序对比）还发现支付 LP 抽卡线（draw_count>0、LP 6000/7000）。这些结果没有人为权重参与；它们只是同一合法动作空间里资源组合不同的可达状态。

## 3. 牌效数学模型：从引擎状态变化定义资源

模型不使用“墓地=0.5手牌”等人为换算。每个终局的资源由 `resource_model.py` 从扩展快照（区域、位置、素材、LP、通常召唤权、活动计数、限制、动态效果、手牌/墓地/除外/额外）和事件流（抽卡、支付LP、发动、无效、移动原因位、检索、堆墓、复活、素材附着/剥离、对手损失）计算。

定义的比较方向（仅用于 Pareto，不做加权求和）：
- 正向：手牌数、场上怪兽数、连接怪兽数、魔陷数、Xyz 素材数、通常召唤权可用、LP、被访问过的卡组/额外卡（实际离区）、对手手牌损失、对手场面损失、无效次数；
- 负向：自限制数量。

避免重复计数的做法：
- 手牌→场上特殊召唤只是区域转移：手牌数下降与场上怪兽数上升分别记录，不把“特召”另算一张卡；
- 卡组→墓地只是资源换位：用 `distinct_cards_accessed/moved` 记录实际被访问的卡，同一次移动不会同时算作抽卡与检索（事件类型区分 `reason`）；
- Xyz：场上怪兽数减少、素材进入 `overlay_material_count`，素材仍单独列出身份；素材被剥离后从素材计数移出；
- 支付代价 + 效果被无效：LP/代价事件与 `chain_negated/chain_disabled` 分开记录，不把被无效的效果记成已实现收益。

边界与反例：同一“手牌+场上”数量可能有不同未来合法动作（例如保留通常召唤权、剩余可发动次数、连接箭头/怪兽区占用、墓地资源能否特召、自限制是否封死后续），因此资源计数只是必要条件而不是卡组强度的标量评分；同一张墓地卡在条件不满足时只是潜在资源而不是已实现收益。

## 4. 潜在资源与实际收益

潜在资源不靠人工估值，而是从代表终局出发继续做合法状态转移搜索（`potential.py`），只把真的能到达的未来板中的区域变化/发动记为潜在可兑现收益；条件无法满足或预算内不可达的卡不记为已获得。

| rep | future_terms | future_classes | cont_nodes | reachable_card_transitions | newly_activated | budget_hit |
|---|---|---|---|---|---|---|
| 0 | 3 | 1 | 1 | - | - | False |
| 1 | 142 | 6 | 100 | 17946349(斩机 径武):hand->grave/mzone/overlay; 87804365(斩机超阶乘):hand->grave/szone; 85692042(块斩机 算子达朗贝尔):mzone->grave; 36521307(斩机 圆武):grave->overlay; 27182739(斩机 西格玛):grave->overlay; 24842059(连环栗仔球):extra->mzone; 88021907(块斩机 算子拉普拉斯):extra->mzone | 85692042(块斩机 算子达朗贝尔), 87804365(斩机超阶乘) | True |
| 2 | 148 | 2 | 100 | 87804365(斩机超阶乘):szone->grave; 36521307(斩机 圆武):grave->overlay; 27182739(斩机 西格玛):grave->overlay; 17946349(斩机 径武):grave->overlay; 88021907(块斩机 算子拉普拉斯):extra->mzone | 87804365(斩机超阶乘) | True |
| 3 | 120 | 8 | 100 | 36521307(斩机 圆武):hand->grave/mzone/overlay; 85692042(块斩机 算子达朗贝尔):extra->grave/mzone; 24842059(连环栗仔球):extra->mzone; 88021907(块斩机 算子拉普拉斯):extra->mzone; 27182739(斩机 西格玛):deck->grave/mzone/overlay; 17946349(斩机 径武):deck->grave/hand/mzone/overlay; 87804365(斩机超阶乘):deck->grave/hand/szone | 27182739(斩机 西格玛), 36521307(斩机 圆武), 36521307(斩机 圆武), 85692042(块斩机 算子达朗贝尔), 85692042(块斩机 算子达朗贝尔), 87804365(斩机超阶乘) | True |

- rep 0：继续搜索 1 节点，到达 3 个后续终局板、1 类；可实际到达的区域转移：[]；新发动效果：[]；预算命中：nodes=False, time=False。
- rep 1：继续搜索 100 节点，到达 142 个后续终局板、6 类；可实际到达的区域转移：[{'code': 17946349, 'from': 'hand', 'reachable_zones': ['grave', 'mzone', 'overlay']}, {'code': 87804365, 'from': 'hand', 'reachable_zones': ['grave', 'szone']}, {'code': 85692042, 'from': 'mzone', 'reachable_zones': ['grave']}, {'code': 36521307, 'from': 'grave', 'reachable_zones': ['overlay']}, {'code': 27182739, 'from': 'grave', 'reachable_zones': ['overlay']}, {'code': 24842059, 'from': 'extra', 'reachable_zones': ['mzone']}, {'code': 88021907, 'from': 'extra', 'reachable_zones': ['mzone']}]；新发动效果：[[85692042, 85692042, 3], [87804365, 0, 0]]；预算命中：nodes=True, time=False。
- rep 2：继续搜索 100 节点，到达 148 个后续终局板、2 类；可实际到达的区域转移：[{'code': 87804365, 'from': 'szone', 'reachable_zones': ['grave']}, {'code': 36521307, 'from': 'grave', 'reachable_zones': ['overlay']}, {'code': 27182739, 'from': 'grave', 'reachable_zones': ['overlay']}, {'code': 17946349, 'from': 'grave', 'reachable_zones': ['overlay']}, {'code': 88021907, 'from': 'extra', 'reachable_zones': ['mzone']}]；新发动效果：[[87804365, 0, 0]]；预算命中：nodes=True, time=False。
- rep 3：继续搜索 100 节点，到达 120 个后续终局板、8 类；可实际到达的区域转移：[{'code': 36521307, 'from': 'hand', 'reachable_zones': ['grave', 'mzone', 'overlay']}, {'code': 85692042, 'from': 'extra', 'reachable_zones': ['grave', 'mzone']}, {'code': 24842059, 'from': 'extra', 'reachable_zones': ['mzone']}, {'code': 88021907, 'from': 'extra', 'reachable_zones': ['mzone']}, {'code': 27182739, 'from': 'deck', 'reachable_zones': ['grave', 'mzone', 'overlay']}, {'code': 17946349, 'from': 'deck', 'reachable_zones': ['grave', 'hand', 'mzone', 'overlay']}, {'code': 87804365, 'from': 'deck', 'reachable_zones': ['grave', 'hand', 'szone']}]；新发动效果：[[27182739, 0, 0], [36521307, 36521307, 0], [36521307, 36521307, 1], [85692042, 85692042, 0], [85692042, 85692042, 3], [87804365, 0, 0]]；预算命中：nodes=True, time=False。

## 5. 验证：剪枝正确性、顺序稳定性与预算语义

小场景 T1/T3 的全展开（conservative，不剪枝）作为地面真值。optimized 只启用已修正的 SELECT_UNSELECT_CARD 规范剪枝与规范状态去重；同时给出开启位置/格子对称剪枝（optimized_position_place）的反例。

| scenario | mode | nodes | boards | missing_vs_cons | extra_vs_cons | sec | dup_pruned | sym_pruned |
|---|---|---|---|---|---|---|---|---|
| T1 | conservative | 170 | 203 | 0 | 0 | 1.4899 | 0 | 0 |
| T1 | conservative_dedup | 170 | 203 | 0 | 0 | 1.4668 | 0 | 0 |
| T1 | optimized | 170 | 203 | 0 | 0 | 1.4244 | 0 | 0 |
| T1 | optimized_position_place | 7 | 11 | 192 | 0 | 0.0823 | 0 | 0 |
| T3 | conservative | 210 | 53 | 0 | 0 | 1.658 | 0 | 0 |
| T3 | conservative_dedup | 170 | 53 | 0 | 0 | 1.2624 | 20 | 0 |
| T3 | optimized | 170 | 53 | 0 | 0 | 1.2 | 20 | 0 |
| T3 | optimized_position_place | 25 | 19 | 34 | 0 | 0.2035 | 2 | 0 |

动作枚举顺序稳定性（T3，optimized，全穷尽）：

| order | nodes | boards | missing_vs_default | extra_vs_default |
|---|---|---|---|---|
| default | 170 | 53 | 0 | 0 |
| natural | 170 | 53 | 0 | 0 |
| reverse | 190 | 53 | 0 | 0 |
| label | 190 | 53 | 0 | 0 |

结论：conservative 去重、optimized（仅 unselect 剪枝）与地面真值的可达终局板集合完全一致；位置/格子对称剪枝会漏掉大量可达终局板（见表中 missing_vs_cons），因此不作为默认 optimized 模式。注意早期版本把 `SELECT_PLACE` 之后的隐藏落点上下文排除在状态键外，导致不同落点分支被错误合并；现在状态键包含最近回应尾上下文，并且不依赖会随区域移动而变化的引擎 field id。

## 6. 干扰效果的受控条件化结果

不规定对手场景概率；下表是三个固定对手装置下的条件化可达结果：

| setup | nodes | boards | 有对手手牌损失 | 有对手场面损失 | 有无效 | max手牌损失 | max场面损失 | max无效 | 对手装置 |
|---|---|---|---|---|---|---|---|---|---|
| passive | 250 | 41 | 0 | 0 | 0 | 0 | 0 | 0 | 手牌[] 怪兽[] 魔陷[] policy=passive |
| send | 250 | 233 | 117 | 180 | 0 | 1 | 2 | 0 | 手牌[4035199, 4179849] 怪兽[{'code': 4035199, 'position': 1, 'sequence': 0}] 魔陷[{'code': 5318639, 'position': 10, 'sequence': 0}] policy=send |
| negate | 250 | 149 | 129 | 75 | 66 | 2 | 2 | 1 | 手牌[24508238, 4179849] 怪兽[{'code': 4035199, 'position': 1, 'sequence': 0}] 魔陷[{'code': 5318639, 'position': 10, 'sequence': 0}] policy=negate |

这些结果只说明在相应装置下哪些干扰能力实际出现、最多损失多少，不把不同装置混成一个期望值。

## 7. Pareto 前沿与单卡移除实验

主实验可见终局板 73 个，Pareto 前沿 66 个，被支配 7 个。前沿仍然偏大，因为资源维度多且存在互不支配的取舍（例如手牌数 vs 场面/素材、通常召唤权 vs 展开件、自限制数量）；终局板支配不能直接剪掉中间搜索状态，除非能证明中间状态的所有未来可达终局都被支配。

移除实验基线（预算 300）：boards=41, frontier=35, interference={'boards_with_opponent_hand_loss': 0, 'boards_with_opponent_field_loss': 0, 'boards_with_negated_effects': 0, 'max_opponent_hand_lost': 0, 'max_opponent_field_lost': 0, 'max_negated_effects': 0}。

| removed | from | nodes | boards | frontier | tactics_lost | tactics_new | max_field | max_overlay | max_links | max_hand | max_opp_hand_lost | max_opp_field_lost | max_negated | budget_hit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 36521307(斩机 圆武) | initial_hand | 1 | 3 | 3 | 12 | 1 | 0 | 0 | 0 | 5 | 0 | 0 | 0 | exhausted |
| 27182739(斩机 西格玛) | main_deck | 170 | 78 | 9 | 11 | 9 | 1 | 0 | 1 | 5 | 0 | 0 | 0 | exhausted |
| 17946349(斩机 径武) | main_deck | 300 | 374 | 259 | 8 | 18 | 2 | 2 | 1 | 7 | 0 | 0 | 0 | nodes |
| 87804365(斩机超阶乘) | main_deck | 300 | 150 | 19 | 10 | 35 | 3 | 0 | 2 | 6 | 0 | 0 | 0 | nodes |
| 85692042(块斩机 算子达朗贝尔) | extra_deck | 300 | 218 | 169 | 9 | 14 | 2 | 0 | 1 | 7 | 0 | 0 | 0 | nodes |
| 59859086(飞溅闪屏法师) | extra_deck | 300 | 41 | 35 | 0 | 0 | 2 | 3 | 1 | 6 | 0 | 0 | 0 | nodes |
| 61245672(解码语者·炽热之魂) | extra_deck | 300 | 41 | 35 | 0 | 0 | 2 | 3 | 1 | 6 | 0 | 0 | 0 | nodes |
| 24842059(连环栗仔球) | extra_deck | 300 | 272 | 86 | 6 | 23 | 3 | 0 | 1 | 6 | 0 | 0 | 0 | nodes |
| 88021907(块斩机 算子拉普拉斯) | extra_deck | 300 | 88 | 26 | 2 | 5 | 2 | 0 | 1 | 6 | 0 | 0 | 0 | nodes |

解释：
- 圆武（CIRC）位于初始手牌，移除它相当于起手不再是“圆武+4填充”，初始手牌全是填充卡，主卡组仍保留其余实验卡；这是起手条件改变，不是普通主卡组替换；
- 西格玛/径武/超阶乘原本在主卡组，移除后用填充卡补齐到40张；达朗贝尔/飞溅/炽魂/栗仔球/拉普拉斯在额外卡组，移除后额外卡组少一张；
- 贡献不压缩成单一标量，而是多维：可达终局板数、Pareto 前沿、各资源方向的最大值、对手损失/无效的上界、以及相对基线丢失/新增的战术签名数。
- 注意这是等预算 DFS 对照：基线在 300 节点内未到达使用飞溅/炽魂的路线，所以这两张卡的“丢失战术=0”只表示该预算下可观测贡献为零，不代表整个卡组中无贡献；例如圆武移除后终局板暴跌到 3 且场面为 0，西格玛移除后丢失 11 个战术签名，超阶乘移除丢失 10 个战术签名并改变可达组合，而径武/达朗贝尔/栗仔球移除后虽然节点预算耗尽但仍有大量新的分支形状。

## 8. 性能与扩展性

| budget | nodes | unique_states | terminals | boards | pareto_frontier | dominated | sec | py_peak_kb | dup_pruned | cycle_pruned | sym_pruned | budget_hit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100 | 100 | 172 | 120 | 41 | 35 | 6 | 2.3967 | 14159.3 | 9 | 0 | 1 | nodes |
| 300 | 300 | 568 | 435 | 41 | 35 | 6 | 8.5124 | 28691.7 | 38 | 0 | 1 | nodes |
| 800 | 800 | 1531 | 1191 | 41 | 35 | 6 | 23.461 | 57249.7 | 115 | 0 | 1 | nodes |
| 1500 | 1500 | 2850 | 2221 | 73 | 66 | 7 | 43.4263 | 93515.9 | 229 | 0 | 2 | nodes |

并行探针（600 节点预算，进程池按根决策分支划分）：串行 600 节点 / 8.998s，并行 911 节点 / 6.245s，workers=4，任务数 26，每任务上限=预算//workers；实际探索节点并行 911 vs 串行 600，各 worker 节点 [150, 150, 150, 150, 150, 21, 21, 21, 21, 21, 9, 1, 9, 1, 9, 1, 9, 1, 9, 1, 1, 1, 1, 1, 1, 1]；吞吐 {'serial_nodes_per_sec': 66.68, 'parallel_nodes_per_sec': 145.87}。

内存探针：RSS working 235568 -> 233408 KB，峰值 RSS 增量 0 KB（同一进程已有高水位时可能为0），Python tracemalloc peak 9526.1 KB；ocgcore 导出无状态保存/恢复/克隆 API（engine_state_save_restore_api=False）。

V2 静态语义信息：

| script | found | status | bytes | SetCountLimit出现 |
|---|---|---|---|---|
| script/c17946349.lua | True | complete | 30686 | 6 |
| script/c24842059.lua | True | complete | 22097 | 4 |
| script/c27182739.lua | True | complete | 17948 | 2 |
| script/c36521307.lua | True | complete | 31988 | 4 |
| script/c59859086.lua | True | complete | 18763 | 2 |
| script/c61245672.lua | True | complete | 18828 | 2 |
| script/c85692042.lua | True | complete | 28899 | 4 |
| script/c87804365.lua | True | complete | 35174 | 2 |
| script/c88021907.lua | True | complete | 35534 | 2 |

### 主场景动作枚举顺序对预算内覆盖的影响

| order | nodes | boards | frontier | draw_boards | draw_max | lp_values | negated_max | field_max | overlay_max | links_max | missing_vs_default | new_vs_default |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| default | 800 | 41 | 35 | 0 | 0 | [8000] | 0 | 2 | 3 | 1 | 0 | 0 |
| label | 800 | 106 | 43 | 24 | 2 | [6000, 7000, 8000] | 0 | 2 | 0 | 1 | 39 | 104 |
| reverse | 800 | 150 | 41 | 24 | 2 | [6000, 7000, 8000] | 0 | 2 | 0 | 1 | 40 | 149 |
## 9. 验收：与上一轮六个目标的独立对照

验收阶段才调用上一轮的 goal solver 生成参考路线；搜索模块本身不读取 goals.py 或 results.json。

| case | goal | round1_status | prefix_len | goal_less_source | goal_less_nodes | goal_less_boards | found_in_goal_less |
|---|---|---|---|---|---|---|---|
| primary | primary | found | 73 | main_search | 1500 | 73 | True |
| keep_normal_summon | keep_normal_summon | found | 73 | main_search | 1500 | 73 | True |
| heatsoul_draw | heatsoul_draw | found | 114 | main_search | 1500 | 73 | False |
| ringribo | ringribo | found | 73 | main_search | 1500 | 73 | True |
| opp_send | opp_send | found | 84 | goal_less_search_400 | 400 | 392 | True |
| opp_negate | opp_negate | found | 87 | goal_less_search_400 | 400 | 242 | True |

主实验找到了前三个被动场景目标中的 primary、keep_normal_summon、ringribo 对应板，并在两个对手装置中找到了 opp_send/opp_negate；heatsoul_draw 未在同一主预算内出现完整组合，但单独的顺序探针在 label/reverse 下已找到支付 LP 抽卡板（draw_count>0, LP 6000/7000），说明它是预算/遍历顺序问题而不是搜索规则禁止该操作。

代表性路线的 Lua vs V2 差分回放全部相等：True（[True, True, True, True]）。每步资源变化与独立回放记录在结果 JSON 和附录；代表路线前缀已保存，可由 diff_test 用原 Lua 与 V2 脚本独立重放。

## 10. 当前数学模型的缺口与自动评估40张卡组的障碍

- 单卡/九卡展开空间已很大：73 个可见终局板、前沿 66，搜索预算下仍在增长，尚不能穷尽；状态空间随起手和卡池放大，单进程 10-20ms/节点难以覆盖真实40张卡组。
- 当前状态键/特征用卡牌代码做跨快照身份（引擎 field id 会随区域移动改变）；同名卡复数时需要稳定 uid。
- 快照未覆盖所有隐藏状态（如引擎内部 count-limit 细节、效果重置计时器），目前用最近回应尾上下文和保守模式近似；安全的方法仍需更完整的引擎状态导出或可验证等价性检查。
- 资源维度本身没有唯一无偏标量：Pareto 只能给偏序，不能用终局支配直接做中间剪枝；需要研究可证明的“未来可达支配”或只做预算内的多目标搜索。
- 起手概率/卡手率需要把随机抽卡与起手分布纳入搜索/采样，而当前每次搜索固定起手、固定种子，没有概率模型；卡间协同需要跨起手/跨卡组的可比较表示，不能靠人工权重。
- 下一步建议（有数据支撑）：
  1) 先在当前框架上对起手做分层采样（圆武/非圆武起手），统计每类起手可达资源集合与前沿，  得到条件化起手质量分布；
  2) 用多进程/V2 静态信息（如 SetCountLimit 硬限制）做安全剪枝与增量回放，  减少每节点重建 DuelSession 的成本；
  3) 以“可达资源集合/Pareto 前沿”而非单一分数作为卡组评估输入，  研究跨起手的集合覆盖与卡间协同（同时出现时新增的可达终局）。
- 从单卡展开评估到整卡组评估的具体衔接：
  1) 起手概率：对40张卡组枚举/超几何采样起手，把每个起手作为搜索输入，  记录该起手条件下的可达终局板集合与 Pareto 前沿；
  2) 卡手率：把“起手在预算/合法动作内没有达到任何非空展开或只有被动终局”的比例  作为条件化统计量，不引入主观分数；
  3) 卡间协同：比较单卡起手与双卡起手的可达终局集合差（新增终局/资源维度），  用集合增量而不是人工权重衡量协同；
  4) 整卡组评估：输出每副卡组的可达资源分布、Pareto 前沿与干扰条件化结果，  再做多目标/分布比较；若必须给单一排序，应把权重显式放在卡组比较层并单独报告权重敏感性。

## 附录 A. 代表性路线逐步资源变化

### rep 0（depth=34, prefix_len=75, termination=voluntary_stop, Lua/V2 equal=True, steps_compared=76）
| step | prompt | player | choice | delta | zone_moves |
|---|---|---|---|---|---|
| 1 | SELECT_IDLECMD | 0 | activate:c36521307:2:0:d584340912 | activation_count:+1 | - |
| 2 | SELECT_CARD | 0 | select:c27182739@p0:1:0 | grave_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, mill_count:+1 | 27182739(斩机 西格玛):deck->grave |
| 3 | SELECT_CHAIN | 1 | no_chain | - | - |
| 4 | SELECT_CHAIN | 0 | no_chain | - | - |
| 5 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 6 | SELECT_POSITION | 0 | position:1 | hand_count:-1, field_monsters:+1, distinct_cards_moved:+1, hand_summon_count:+1 | 36521307(斩机 圆武):hand->mzone |
| 7 | SELECT_CHAIN | 0 | no_chain | - | - |
| 8 | SELECT_CHAIN | 1 | no_chain | - | - |
| 9 | SELECT_IDLECMD | 0 | activate:c27182739:16:0:d0 | activation_count:+1 | - |
| 10 | SELECT_CHAIN | 1 | no_chain | - | - |
| 11 | SELECT_CHAIN | 0 | no_chain | - | - |
| 12 | SELECT_PLACE | 0 | place:0/4/1 | - | - |
| 13 | SELECT_POSITION | 0 | position:1 | field_monsters:+1, grave_count:-1, restriction_count:+1, revive_count:+1 | 27182739(斩机 西格玛):grave->mzone |
| 14 | SELECT_EFFECTYN | 0 | yes:c36521307 | activation_count:+1 | - |
| 15 | SELECT_CHAIN | 1 | no_chain | - | - |
| 16 | SELECT_CHAIN | 0 | no_chain | - | - |
| 17 | SELECT_CARD | 0 | select:c87804365@p0:1:0 | hand_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, search_count:+1 | 87804365(斩机超阶乘):deck->hand |
| 18 | SELECT_CHAIN | 0 | no_chain | - | - |
| 19 | SELECT_CHAIN | 1 | no_chain | - | - |
| 20 | SELECT_IDLECMD | 0 | spsummon:c85692042:64:0 | - | - |
| 21 | SELECT_CARD | 0 | select:c36521307@p0:4:0,c27182739@p0:4:1 | field_monsters:-2, overlay_attach_count:+2 | - |
| 22 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 23 | SELECT_POSITION | 0 | position:1 | extra_count:-1, distinct_cards_accessed:+1, distinct_cards_moved:+1, extra_summon_count:+1 | - |
| 24 | SELECT_CHAIN | 0 | no_chain | - | - |
| 25 | SELECT_CHAIN | 1 | no_chain | field_monsters:+1, overlay_material_count:+2 | 85692042(块斩机 算子达朗贝尔):None->mzone, 36521307(斩机 圆武):None->overlay, 27182739(斩机 西格玛):None->overlay |
| 26 | SELECT_EFFECTYN | 0 | yes:c85692042 | activation_count:+1 | - |
| 27 | SELECT_CARD | 0 | select:c36521307@p0:132:0,c27182739@p0:132:0 | grave_count:+2, overlay_material_count:-2, overlay_detach_count:+2 | 36521307(斩机 圆武):overlay->grave, 27182739(斩机 西格玛):overlay->grave |
| 28 | SELECT_CHAIN | 1 | no_chain | - | - |
| 29 | SELECT_CHAIN | 0 | no_chain | - | - |
| 30 | SELECT_CARD | 0 | select:c17946349@p0:1:0 | hand_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, search_count:+1 | 17946349(斩机 径武):deck->hand |
| 31 | SELECT_CHAIN | 0 | no_chain | - | - |
| 32 | SELECT_CHAIN | 1 | no_chain | - | - |
| 33 | SELECT_IDLECMD | 0 | activate:c85692042:4:0:d1371072675 | activation_count:+1 | - |
| 34 | SELECT_CARD | 0 | select:c85692042@p0:4:0 | field_monsters:-1, grave_count:+1, cost_move_count:+1 | 85692042(块斩机 算子达朗贝尔):mzone->grave |
| 35 | SELECT_CHAIN | 1 | no_chain | - | - |
| 36 | SELECT_CHAIN | 0 | no_chain | - | - |
| 37 | SELECT_CARD | 0 | select:c17946349@p0:2:0 | - | - |
| 38 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 39 | SELECT_POSITION | 0 | position:1 | hand_count:-1, field_monsters:+1, hand_summon_count:+1 | 17946349(斩机 径武):hand->mzone |
| 40 | SELECT_CHAIN | 0 | no_chain | - | - |
| 41 | SELECT_CHAIN | 1 | no_chain | - | - |
| 42 | SELECT_IDLECMD | 0 | spsummon:c24842059:64:2 | - | - |
| 43 | SELECT_UNSELECT_CARD | 0 | unselect_pick:c17946349@p0:4:0:i0 | field_monsters:-1, grave_count:+1 | 17946349(斩机 径武):mzone->grave |
| 44 | SELECT_PLACE | 0 | place:0/4/5 | extra_count:-1, distinct_cards_accessed:+1, distinct_cards_moved:+1, extra_summon_count:+1 | - |
| 45 | SELECT_CHAIN | 0 | no_chain | - | - |
| 46 | SELECT_CHAIN | 1 | no_chain | field_monsters:+1, field_links:+1 | 24842059(连环栗仔球):None->mzone |
| 47 | SELECT_CHAIN | 0 | no_chain | - | - |
| 48 | SELECT_CHAIN | 1 | no_chain | - | - |
| 49 | SELECT_IDLECMD | 0 | sset:c87804365:2:4 | - | - |
| 50 | SELECT_PLACE | 0 | place:0/8/0 | hand_count:-1, szone_count:+1 | 87804365(斩机超阶乘):hand->szone |
| 51 | SELECT_CHAIN | 0 | no_chain | - | - |
| 52 | SELECT_CHAIN | 1 | no_chain | - | - |
| 53 | SELECT_IDLECMD | 0 | to_ep | - | - |
| 54 | SELECT_CHAIN | 1 | no_chain | restriction_count:-1 | - |
| 55 | SELECT_CHAIN | 0 | no_chain | - | - |
| 56 | SELECT_CHAIN | 0 | chain:0:c87804365:d0:8:0 | activation_count:+1 | - |
| 57 | SELECT_OPTION | 0 | option:1404869841 | - | - |
| 58 | SELECT_UNSELECT_CARD | 0 | unselect_pick:c36521307@p0:16:0:i2 | - | - |
| 59 | SELECT_UNSELECT_CARD | 0 | unselect_pick:c27182739@p0:16:1:i1 | - | - |
| 60 | SELECT_UNSELECT_CARD | 0 | unselect_pick:c17946349@p0:16:3:i0 | - | - |
| 61 | SELECT_CHAIN | 1 | no_chain | - | - |
| 62 | SELECT_CHAIN | 0 | no_chain | - | - |
| 63 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 64 | SELECT_POSITION | 0 | position:1 | grave_count:-1, revive_count:+1 | - |
| 65 | SELECT_PLACE | 0 | place:0/4/1 | - | - |
| 66 | SELECT_POSITION | 0 | position:1 | grave_count:-1, revive_count:+1 | - |
| 67 | SELECT_PLACE | 0 | place:0/4/2 | - | - |
| 68 | SELECT_POSITION | 0 | position:1 | field_monsters:+3, grave_count:-1, revive_count:+1 | 36521307(斩机 圆武):None->mzone, 27182739(斩机 西格玛):None->mzone, 17946349(斩机 径武):grave->mzone |
| 69 | SELECT_CARD | 0 | select:c88021907@p0:64:2 | szone_count:-1, grave_count:+1 | 87804365(斩机超阶乘):szone->grave |
| 70 | SELECT_CARD | 0 | select:c36521307@p0:4:0,c27182739@p0:4:1,c17946349@p0:4:2 | field_monsters:-3, overlay_attach_count:+3 | - |
| 71 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 72 | SELECT_POSITION | 0 | position:1 | extra_count:-1, distinct_cards_accessed:+1, distinct_cards_moved:+1, extra_summon_count:+1 | - |
| 73 | SELECT_CHAIN | 1 | no_chain | - | - |
| 74 | SELECT_CHAIN | 0 | no_chain | field_monsters:+1, overlay_material_count:+3 | 88021907(块斩机 算子拉普拉斯):None->mzone, 36521307(斩机 圆武):None->overlay, 27182739(斩机 西格玛):None->overlay, 17946349(斩机 径武):None->overlay |
| 75 | SELECT_CHAIN | 1 | no_chain | - | - |

### rep 1（depth=13, prefix_len=30, termination=voluntary_stop, Lua/V2 equal=True, steps_compared=31）
| step | prompt | player | choice | delta | zone_moves |
|---|---|---|---|---|---|
| 1 | SELECT_IDLECMD | 0 | activate:c36521307:2:0:d584340912 | activation_count:+1 | - |
| 2 | SELECT_CARD | 0 | select:c27182739@p0:1:0 | grave_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, mill_count:+1 | 27182739(斩机 西格玛):deck->grave |
| 3 | SELECT_CHAIN | 1 | no_chain | - | - |
| 4 | SELECT_CHAIN | 0 | no_chain | - | - |
| 5 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 6 | SELECT_POSITION | 0 | position:1 | hand_count:-1, field_monsters:+1, distinct_cards_moved:+1, hand_summon_count:+1 | 36521307(斩机 圆武):hand->mzone |
| 7 | SELECT_CHAIN | 0 | no_chain | - | - |
| 8 | SELECT_CHAIN | 1 | no_chain | - | - |
| 9 | SELECT_IDLECMD | 0 | activate:c27182739:16:0:d0 | activation_count:+1 | - |
| 10 | SELECT_CHAIN | 1 | no_chain | - | - |
| 11 | SELECT_CHAIN | 0 | no_chain | - | - |
| 12 | SELECT_PLACE | 0 | place:0/4/1 | - | - |
| 13 | SELECT_POSITION | 0 | position:1 | field_monsters:+1, grave_count:-1, restriction_count:+1, revive_count:+1 | 27182739(斩机 西格玛):grave->mzone |
| 14 | SELECT_EFFECTYN | 0 | yes:c36521307 | activation_count:+1 | - |
| 15 | SELECT_CHAIN | 1 | no_chain | - | - |
| 16 | SELECT_CHAIN | 0 | no_chain | - | - |
| 17 | SELECT_CARD | 0 | select:c87804365@p0:1:0 | hand_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, search_count:+1 | 87804365(斩机超阶乘):deck->hand |
| 18 | SELECT_CHAIN | 0 | no_chain | - | - |
| 19 | SELECT_CHAIN | 1 | no_chain | - | - |
| 20 | SELECT_IDLECMD | 0 | spsummon:c85692042:64:0 | - | - |
| 21 | SELECT_CARD | 0 | select:c36521307@p0:4:0,c27182739@p0:4:1 | field_monsters:-2, overlay_attach_count:+2 | - |
| 22 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 23 | SELECT_POSITION | 0 | position:1 | extra_count:-1, distinct_cards_accessed:+1, distinct_cards_moved:+1, extra_summon_count:+1 | - |
| 24 | SELECT_CHAIN | 0 | no_chain | - | - |
| 25 | SELECT_CHAIN | 1 | no_chain | field_monsters:+1, overlay_material_count:+2 | 85692042(块斩机 算子达朗贝尔):None->mzone, 36521307(斩机 圆武):None->overlay, 27182739(斩机 西格玛):None->overlay |
| 26 | SELECT_EFFECTYN | 0 | yes:c85692042 | activation_count:+1 | - |
| 27 | SELECT_CARD | 0 | select:c36521307@p0:132:0,c27182739@p0:132:0 | grave_count:+2, overlay_material_count:-2, overlay_detach_count:+2 | 36521307(斩机 圆武):overlay->grave, 27182739(斩机 西格玛):overlay->grave |
| 28 | SELECT_CHAIN | 1 | no_chain | - | - |
| 29 | SELECT_CHAIN | 0 | no_chain | - | - |
| 30 | SELECT_CARD | 0 | select:c17946349@p0:1:0 | hand_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, search_count:+1 | 17946349(斩机 径武):deck->hand |

### rep 2（depth=23, prefix_len=55, termination=voluntary_stop, Lua/V2 equal=True, steps_compared=56）
| step | prompt | player | choice | delta | zone_moves |
|---|---|---|---|---|---|
| 1 | SELECT_IDLECMD | 0 | activate:c36521307:2:0:d584340912 | activation_count:+1 | - |
| 2 | SELECT_CARD | 0 | select:c27182739@p0:1:0 | grave_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, mill_count:+1 | 27182739(斩机 西格玛):deck->grave |
| 3 | SELECT_CHAIN | 1 | no_chain | - | - |
| 4 | SELECT_CHAIN | 0 | no_chain | - | - |
| 5 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 6 | SELECT_POSITION | 0 | position:1 | hand_count:-1, field_monsters:+1, distinct_cards_moved:+1, hand_summon_count:+1 | 36521307(斩机 圆武):hand->mzone |
| 7 | SELECT_CHAIN | 0 | no_chain | - | - |
| 8 | SELECT_CHAIN | 1 | no_chain | - | - |
| 9 | SELECT_IDLECMD | 0 | activate:c27182739:16:0:d0 | activation_count:+1 | - |
| 10 | SELECT_CHAIN | 1 | no_chain | - | - |
| 11 | SELECT_CHAIN | 0 | no_chain | - | - |
| 12 | SELECT_PLACE | 0 | place:0/4/1 | - | - |
| 13 | SELECT_POSITION | 0 | position:1 | field_monsters:+1, grave_count:-1, restriction_count:+1, revive_count:+1 | 27182739(斩机 西格玛):grave->mzone |
| 14 | SELECT_EFFECTYN | 0 | yes:c36521307 | activation_count:+1 | - |
| 15 | SELECT_CHAIN | 1 | no_chain | - | - |
| 16 | SELECT_CHAIN | 0 | no_chain | - | - |
| 17 | SELECT_CARD | 0 | select:c87804365@p0:1:0 | hand_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, search_count:+1 | 87804365(斩机超阶乘):deck->hand |
| 18 | SELECT_CHAIN | 0 | no_chain | - | - |
| 19 | SELECT_CHAIN | 1 | no_chain | - | - |
| 20 | SELECT_IDLECMD | 0 | spsummon:c85692042:64:0 | - | - |
| 21 | SELECT_CARD | 0 | select:c36521307@p0:4:0,c27182739@p0:4:1 | field_monsters:-2, overlay_attach_count:+2 | - |
| 22 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 23 | SELECT_POSITION | 0 | position:1 | extra_count:-1, distinct_cards_accessed:+1, distinct_cards_moved:+1, extra_summon_count:+1 | - |
| 24 | SELECT_CHAIN | 0 | no_chain | - | - |
| 25 | SELECT_CHAIN | 1 | no_chain | field_monsters:+1, overlay_material_count:+2 | 85692042(块斩机 算子达朗贝尔):None->mzone, 36521307(斩机 圆武):None->overlay, 27182739(斩机 西格玛):None->overlay |
| 26 | SELECT_EFFECTYN | 0 | yes:c85692042 | activation_count:+1 | - |
| 27 | SELECT_CARD | 0 | select:c36521307@p0:132:0,c27182739@p0:132:0 | grave_count:+2, overlay_material_count:-2, overlay_detach_count:+2 | 36521307(斩机 圆武):overlay->grave, 27182739(斩机 西格玛):overlay->grave |
| 28 | SELECT_CHAIN | 1 | no_chain | - | - |
| 29 | SELECT_CHAIN | 0 | no_chain | - | - |
| 30 | SELECT_CARD | 0 | select:c17946349@p0:1:0 | hand_count:+1, distinct_cards_accessed:+1, distinct_cards_moved:+1, search_count:+1 | 17946349(斩机 径武):deck->hand |
| 31 | SELECT_CHAIN | 0 | no_chain | - | - |
| 32 | SELECT_CHAIN | 1 | no_chain | - | - |
| 33 | SELECT_IDLECMD | 0 | activate:c85692042:4:0:d1371072675 | activation_count:+1 | - |
| 34 | SELECT_CARD | 0 | select:c85692042@p0:4:0 | field_monsters:-1, grave_count:+1, cost_move_count:+1 | 85692042(块斩机 算子达朗贝尔):mzone->grave |
| 35 | SELECT_CHAIN | 1 | no_chain | - | - |
| 36 | SELECT_CHAIN | 0 | no_chain | - | - |
| 37 | SELECT_CARD | 0 | select:c17946349@p0:2:0 | - | - |
| 38 | SELECT_PLACE | 0 | place:0/4/0 | - | - |
| 39 | SELECT_POSITION | 0 | position:1 | hand_count:-1, field_monsters:+1, hand_summon_count:+1 | 17946349(斩机 径武):hand->mzone |
| 40 | SELECT_CHAIN | 0 | no_chain | - | - |
| 41 | SELECT_CHAIN | 1 | no_chain | - | - |
| 42 | SELECT_IDLECMD | 0 | spsummon:c24842059:64:2 | - | - |
| 43 | SELECT_UNSELECT_CARD | 0 | unselect_pick:c17946349@p0:4:0:i0 | field_monsters:-1, grave_count:+1 | 17946349(斩机 径武):mzone->grave |
| 44 | SELECT_PLACE | 0 | place:0/4/5 | extra_count:-1, distinct_cards_accessed:+1, distinct_cards_moved:+1, extra_summon_count:+1 | - |
| 45 | SELECT_CHAIN | 0 | no_chain | - | - |
| 46 | SELECT_CHAIN | 1 | no_chain | field_monsters:+1, field_links:+1 | 24842059(连环栗仔球):None->mzone |
| 47 | SELECT_CHAIN | 0 | no_chain | - | - |
| 48 | SELECT_CHAIN | 1 | no_chain | - | - |
| 49 | SELECT_IDLECMD | 0 | sset:c87804365:2:4 | - | - |
| 50 | SELECT_PLACE | 0 | place:0/8/0 | hand_count:-1, szone_count:+1 | 87804365(斩机超阶乘):hand->szone |
| 51 | SELECT_CHAIN | 0 | no_chain | - | - |
| 52 | SELECT_CHAIN | 1 | no_chain | - | - |
| 53 | SELECT_IDLECMD | 0 | to_ep | - | - |
| 54 | SELECT_CHAIN | 1 | no_chain | restriction_count:-1 | - |
| 55 | SELECT_CHAIN | 0 | no_chain | - | - |

### rep 3（depth=0, prefix_len=0, termination=voluntary_stop, Lua/V2 equal=True, steps_compared=1）
| step | prompt | player | choice | delta | zone_moves |
|---|---|---|---|---|---|
